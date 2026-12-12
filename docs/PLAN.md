# PLAN

What is broken, missing, or still to do. Nothing else: no history (git has it), no standing rules
(those go in `CLAUDE.md` or an ADR).

**How to read an item.** Each one starts with its kind:

- **Build** - code or admin work we can do now.
- **Check (date)** - look at something on that date, then decide or delete the line.
- **Viktor** - needs Viktor: a dashboard, a secret, money, or a decision.
- **Waiting** - nothing to do until the named thing happens.

**Keep it current.** When an item ships, delete it. When something is found, add one item in the
right section: what is wrong, where, the fix if known, in a few lines. Section numbers are stable;
add new sections at the end.

---

## At a glance (updated 2026-12-12)

### Now

- **Family bot, phase 1** (section 1). Answer the open questions in 1.3 first, then build 1.5.

---

## 1. Family bot (Telegram)

### 1.1 What it is

A bot in the family Telegram group. It reads the chat, notices plans and useful facts, and reminds
the family at the right time. Example: on Thursday Viktor writes "Polina, you have a rehearsal
tomorrow". On Friday at 8:00 the bot writes in the group: "@Polina, today you have a rehearsal
(Viktor said yesterday)." Family members can also ask it things: "@bot when is Polina's rehearsal?"

It must stay cheap (about $1 a month) and private (only our group, raw messages kept 7 days).

### 1.2 Decisions made (Viktor, 2026-12-12)

- **Home: a new Django app `family_bot` in this repo**, not a new repo. It reuses VIB's Postgres,
  admin, CI and deploy. It does not touch the site's code.
- **The bot reads every message** (Telegram privacy mode off), so nobody has to tag it to save
  something. Mentions still work for questions and for sure reminders.
- **AI: Claude Haiku 5.5 through the Anthropic API** (`claude-haiku-5-5`, $0.10 / $0.50 per million
  input / output tokens as of 2026-11). Our own short tool loop with the `anthropic` SDK, no hosted
  agents (they bill session time on top of tokens).
  - Not the Claude subscription login: Pro / Max is for Viktor's own use in Claude apps, not a bot.
  - Not OpenAI's free tokens: they are free because data sharing is on, so family messages would be
    shared with OpenAI, and they eat EnvolPrep's daily allowance.
- **Telegram: long polling** with `python-telegram-bot`. No webhook, no nginx change, no public URL.

### 1.3 Open questions for Viktor

- [ ] **Viktor:** when do morning reminders go out (8:00 proposed)? Should events with a time also
      get a reminder one hour before?
- [ ] **Viktor:** should the bot also keep facts it reads (a phone number, a size, a password hint),
      or only plans and events?
- [ ] **Viktor:** who is in the group, and the names and nicknames used for each person (for the
      family list).
- [ ] **Viktor:** which languages the family writes in (Ukrainian, Russian, English?), so the prompt
      and the reminder text match.

### 1.4 How it works

```
Telegram group --long polling--> vib-bot container (one process)
                                   |- collector: saves each message, starts a 2-minute quiet timer
                                   |- analyzer: after the quiet pause, one Claude call per burst
                                   |- reminder loop (every 30 s): sends due reminders
                                   '- daily jobs: morning digest, 7-day cleanup of raw messages
                                         |
                                   VIB Postgres: FamilyMember, ChatMessage, Memory, Reminder
```

- **Bursts, not single messages.** Family chat comes in bursts ("rehearsal tomorrow" / "what time?"
  / "5"). The bot waits until the chat is quiet for about 2 minutes, then sends the new messages,
  a few earlier ones for context, the upcoming reminders and the family list to Claude in one call.
- **Structured answer.** Claude returns a list of actions: create, update or cancel a reminder,
  save a fact, or nothing. Most bursts are "nothing". Upcoming reminders are in the prompt so
  "the rehearsal moved to 6" updates the same reminder instead of making a second one.
- **Save only clear plans.** "Maybe we go to the lake sometime" is skipped. A wrong reminder
  annoys more than a missed one; a mention ("@bot remind us...") is the sure way.
- **Visible, not chatty.** When the bot saves something it puts a ✍️ reaction on the message, no
  extra text. Replying "not needed" to a reminder, or removing the reaction, cancels it.
- **Dates come from the message's own time, in Toronto time.** "Tomorrow" written at 23:50 is the
  next day.
- **Reminders live in the database.** A restart or deploy never loses one; those missed during a
  deploy are sent right after. Repeats ("every Monday", birthdays) are an RRULE (`python-dateutil`).
- **Tags.** `FamilyMember` maps a name and its nicknames to a Telegram user id, so the reminder
  tags the right person and their phone buzzes.
- **Allowlist.** The bot only works in `FAMILY_CHAT_ID`. Anything else gets no reply and no AI call.
- **One poller only.** Telegram allows one process to poll a bot (a second gets a 409). The bot is
  one container, never two; if VIB moves to blue-green slots, the bot stays outside the slots, like
  EnvolPrep's Celery workers.
- **Privacy.** Raw messages are deleted after 7 days; only saved facts and reminders stay. The API
  does not train on our data by default. Nothing personal goes into logs.

Proposed layout in `backend/`:

```
family_bot/
├── models/        family_member.py, chat_message.py, memory.py, reminder.py
├── admin/         one file per model
├── services/
│   ├── analyzer.py     burst -> Claude -> actions
│   ├── assistant.py    answers to mentions (Claude with tools)
│   ├── actions.py      applies create / update / cancel / save
│   ├── reminders.py    due check, send, next repeat
│   └── digest.py       morning digest (no AI)
├── telegram/      bot setup, handlers, allowlist
└── management/commands/run_family_bot.py   the container's entry point
```

### 1.5 Phase 1 (MVP)

- [ ] **Viktor:** create the bot in BotFather, turn privacy mode off (`/setprivacy` -> Disable)
      **before** adding it to the group (if it is already there, remove and add it again).
- [ ] **Viktor:** an Anthropic API key from the Console (check whether the Max plan's API credit
      covers it), with a low monthly spend limit, for example $5.
- [ ] **Viktor:** tell the family, Polina too, that the bot reads the chat.
- [ ] **Build:** the `family_bot` app with the four models and their admin screens.
- [ ] **Build:** the collector, the allowlist and the 7-day cleanup.
- [ ] **Build:** the analyzer (bursts, structured output, the ✍️ reaction).
- [ ] **Build:** the reminder loop and the morning digest, with tags.
- [ ] **Build:** answers to mentions ("@bot when is...?") from memories and reminders.
- [ ] **Build:** the `vib-bot` service in both compose files, and the secrets `TELEGRAM_BOT_TOKEN`,
      `ANTHROPIC_API_KEY`, `FAMILY_CHAT_ID` through GitHub secrets and the deploy's env generation.
      Prod gets `mem_limit: 128m` (it needs about 60-90 MB; the AI runs at Anthropic). Add its row
      to the server budget table in EnvolPrep's `docs/runbooks/new-server.md`.
- [ ] **Build:** tests through the services: a burst with a plan creates one reminder; "moved to 6"
      updates it; a chat not on the allowlist gets no AI call; a repeating reminder schedules its
      next time; messages older than 7 days are deleted.
- [ ] **Check (two weeks after launch):** the spend in the Console, and the reminders in the admin:
      wrong ones, missed ones, duplicates. Tune the prompt, then delete this line.

### 1.6 Later (only if wanted)

- Voice messages: transcribe, then analyze like text.
- Photos of school schedules or receipts (Haiku reads images).
- A weekly "next 7 days" summary on Sunday evening.
