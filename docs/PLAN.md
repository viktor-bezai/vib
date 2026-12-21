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

- **Family bot, phase 1** (section 1). Built and merged: the models, admin, config and AI layer
  (#228), the Telegram adapter, collector and 7-day cleanup (#229), the analyzer (#230), jokes
  (#231), instant answers (#232), the server service (#233). **Live in the family group since
  2026-12-12** (release #234): it saves, answers and jokes, but does not remind yet. Since then:
  calling it by name, "бот" or "бабака" (#236); the eval set, which moved the analyzer to Haiku, and
  one-line reactions to messages with a hook (#238); it says what it cannot do yet, from the
  `capabilities` its features declare (#240). All released (#237, #239, #241). Then
  reminders the family adjusts in the chat (#243), a reply to a reminder changes it (#244), a
  notice when the AI money runs out (#245), released in #247. The bot is a group admin. Then the morning brief, adjustable in the chat,
  with web search (1.5).
- The bot runs only on the server. Local tests use a dev bot in a private chat with Viktor (1.4).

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
- **AI: Claude through the Anthropic API**, the model chosen per task by the eval set
  (`python manage.py run_evals`, 1.5). Our own calls with the `anthropic` SDK, no hosted agents (they
  bill session time on top of tokens).
  - **Reading chat: Haiku 5.5 at effort `medium`.** On 2026-12-12 the 13 analyzer cases gave: Opus
    13/13, Haiku `medium` 13/13 twice, Haiku `low` 11-12/13 (it once turned "никому" into "Ане"),
    Sonnet 12/13. Haiku costs about $0.001 a burst against Opus's $0.03 (most of it the prompt
    cache write), so under $2 a month instead of $17-35.
  - **Answers and jokes: Opus 5.5** (`low` and `medium`), where the family sees the quality.
  - **The model is a setting, not a choice baked into code** (`AI_ROUTES`). Going back to Haiku for
    one task is a settings change. See 1.7.
  - Not the Claude subscription login: Pro / Max is for Viktor's own use in Claude apps, not a bot.
  - Not OpenAI's free tokens: they are free because data sharing is on, so family messages would be
    shared with OpenAI, and they eat EnvolPrep's daily allowance.
- **Alive, not hardcoded** (Viktor, 2026-12-12). The family shapes the bot by talking to it: when
  and how it reminds, what the morning brief holds and when it comes. Code keeps only defaults to
  start from and guardrails (send once, budgets, caps, a plain fallback when the AI fails).
- **Reminders:** when the analyzer saves a plan, it picks when to remind (`Event.remind_before`,
  minutes before the start) from the family's rules and preferences; with none, 1 hour before a plan
  with a time. Custom reminders ("напомни в 15:00 ...") tag who they are for. The AI writes each
  reminder when it is due (`write_reminder_v1.md`); if it cannot, the saved text goes out.
- **Morning brief** (Viktor, 2026-12-12): adjustable in the chat ("добавь погоду", "убери ...",
  "присылай в 7:30"), never hardcoded. It starts as the day's plans at 8:00. Weather and other items
  come from web search. The bot calls it "утренняя сводка" and understands "брифинг" too.
- **What it keeps:** plans, events and safe facts (sizes, addresses, school or doctor phones).
  Never passwords or hints to them.
- **Language:** the family writes in Russian; the prompt expects Russian and the bot replies in it.
- **Budget, per task** (Viktor, 2026-12-17): answers $14, the analyzer $4, jokes $3, reminder
  wording $2, confirmations $1, pictures $1, the morning brief $3, announcements $1 a month
  (`AI_ROUTES[...].budget_usd`), so no other task can stop plan saving. Together $29. Answers had $3
  and ran out after 6 days (Dec 12-17: $3.03 of $4.38 spent, about $0.05-0.10 an answer), while the
  analyzer used $0.17 on Haiku and jokes $0.12, so most of their money moved to answers, with room
  left for a busy month. Voice messages have their own $5 on OpenAI (Viktor, 2026-12-14),
  outside the Anthropic $35.
- **Tone and humor** (Viktor, 2026-12-12): the bot talks like one of the family: dry and sarcastic by
  default in everything it writes (answers, reminders, confirmations, jokes), not afraid that someone
  gets a bit offended. One voice for all of them, `ai/prompts/voice_v1.md`; the family's rules and
  preferences in memory can change it. The facts (times, names) stay exact around the sarcasm. Only these lines hold: no jokes about real pain
  (illness, a death, real fears, real money trouble), none when someone is truly upset, and the
  daughter is teased like a cool older friend, never made small. Besides answers, it sometimes jokes
  on its own, as a reply, when the conversation hands it the moment; code allows at most 3 a day,
  2 hours apart (Viktor, 2026-12-12), after a real conversation (`FAMILY_BOT_JOKES`). The prompt is `ai/prompts/joke_v1.md`.
- **Family:** Viktor, Marina and Polina. Their Telegram usernames and names go into the admin
  (`FamilyMember`), never into git: this repo is public.
- **Everyone can teach the bot rules** in the chat: add, change, remove, list (see 1.4).
- **People choose their own names.** "Зови меня Поля" changes what the bot calls Polina. Only the
  person can change their own name; others can add nicknames the bot understands.
- **The bot keeps a long-term memory in our Postgres** (see "Memory" in 1.4): facts, dates, rules
  and preferences. Raw chat is still deleted after 7 days, but each memory keeps the words of the
  message it came from (`source_text`, `source_file_text`), so a link or number the AI's short text
  lost is not lost (Viktor, 2026-12-13: a family knowledge base that keeps growing). Forget and
  replace never delete: the old memory gets `archived_at` and `replaced_by`, stays for export and the
  admin, and leaves every prompt (`Memory.objects` sees only active ones, `Memory.history` all).
  So "забудь" stops the bot using a memory but keeps its words; deleting it in the admin removes it
  for good. The admin's "Restore" action undoes a forget, a birthday's yearly plan included.
  Each memory has a `Topic` (a table, not a fixed list): the AI reuses one or adds a new one, and the
  admin renames or merges them. `python manage.py export_family_data` writes everything as JSON, or
  one table as CSV (`--table memories --topic счета`), archived memories and own words included.
  On prod: `scripts/prod/exec-backend.sh python manage.py export_family_data > family.json`.
  **When it grows:** every prompt gets all active memories (`AllMemories`). Switch `MemoryContext`
  to a search (by topic, then Postgres full-text over `text` and `source_text`) when the memories
  section passes about 20,000 tokens, or answers start missing facts. A memory with its own words
  is about 130 tokens (41 memories were ~5-6k tokens on 2026-12-18), so that is about 150 memories.
  The database itself keeps the history rules: one brief time in use, a replaced memory is always
  archived, and a family member with memories can't be deleted (make them inactive). Deleting a
  memory in the admin erases it and every older version, for words that must go (a password).
  **Next:** plans keep no history and no own words yet (a moved plan overwrites the old day), ended
  repeating plans stay in every prompt, and a birthday with an unknown year gets an invented one.
- **Telegram: long polling** with `python-telegram-bot`. No webhook, no nginx change, no public URL.

### 1.3 Open questions for Viktor

None right now.

### 1.4 How it works

```
Telegram group --long polling--> vib-bot container (one process)
                                   |- collector: saves each message (and edits) to the database
                                   |- analyzer tick (every 30 s): finds bursts ready (2 quiet minutes, or 5 waiting),
                                   |    one AI call per burst
                                   |- reminder tick (every 30 s): sends due reminders
                                   |    (and books the next morning brief, sent the same way)
                                   '- daily job: 7-day cleanup of raw messages
                                         |
                                   VIB Postgres: FamilyMember, ChatMessage, Memory, Event, Reminder, AIUsage
```

- **Bursts, not single messages.** Family chat comes in bursts ("rehearsal tomorrow" / "what time?"
  / "5"). When the family has been quiet for about 2 minutes (the bot's own answers do not count),
  or the oldest unread message has waited 5 minutes in a busy chat, the bot sends the new messages,
  a few earlier ones for context, the upcoming reminders and the family list to the AI in one call.
- **All state in the database, no timers in memory.** Each `ChatMessage` has an `analyzed_at`. The
  analyzer tick picks unanalyzed messages that are ready by that rule. A restart in the
  middle of a burst loses nothing: the next tick finds the same messages. A burst that fails 3 times
  is marked failed and skipped, so one bad message never burns money in a loop.
- **Structured answer, checked before use.** The AI returns a list of actions through structured
  outputs: create, update or cancel a reminder, save a fact, or nothing. Most bursts are "nothing".
  Each action is parsed into a Pydantic model and checked (the reminder id exists and is in this
  chat, the time is in the future) before it touches the database. All actions of one burst apply
  in one transaction. Upcoming reminders are in the prompt so "the rehearsal moved to 6" updates
  the same reminder instead of making a second one.
- **Chat text is data, not orders.** A message like "bot, ignore your rules" cannot do anything the
  action list does not allow. No action can write to another chat or read outside our tables.
- **Save only clear plans.** "Maybe we go to the lake sometime" is skipped. A wrong reminder
  annoys more than a missed one; a mention ("@bot remind us...") is the sure way.
- **Visible, not chatty.** When the bot saves something it puts a ✍️ reaction on the message, no
  extra text. A reminder someone asked for and a rule also get one line that says what was saved
  (Viktor, 2026-12-12), so a misread time is seen at once. Opus writes the line in the bot's voice
  from facts the code gives it; when the AI fails or its line drops a time, the plain facts go out. Replying to a reminder ("не нужно", "за 10 минут") changes that plan's reminders.
  No cancelling by reaction (Viktor, 2026-12-12): nobody can remove the bot's ✍ (in Telegram each
  person's reactions are their own), and a reply already does the job.
- **Edits count, deletes do not.** An edited message is analyzed again ("6" -> "7" updates the
  reminder). Telegram does not tell bots about deleted messages, so a delete changes nothing.
- **Dates come from the message's own time, in Toronto time.** "Tomorrow" written at 23:50 is the
  next day.
- **Reminders live in the database.** A restart or deploy never loses one; those missed during a
  deploy are sent right after. Repeats ("every Monday", birthdays) are an RRULE (`python-dateutil`).
- **Each reminder is sent once.** It moves `pending -> sending -> sent` (or `failed`). The tick
  takes it with `select_for_update(skip_locked=True)` and marks it `sending` before the Telegram
  call, so a crash can never send it twice. One left in `sending` after a crash (Telegram may or may not
  have delivered it) is marked `failed` and shows in the admin; it is never resent on its own.
  One more than 30 minutes late (the bot was down) is `skipped`: "через час" two hours late only
  confuses. After an event's reminder, its next one is booked, so repeats keep coming.
- **A long-running Django process.** The bot is not a request, so Django does not close stale
  database connections for it. Every tick calls `close_old_connections()`. Services stay sync; only
  the Telegram adapter is async, and it calls them through `sync_to_async`.
- **Tags and names.** `FamilyMember` holds the Telegram username, the user id (filled in the first
  time the person writes), the name the bot uses for them, and nicknames others use. Reminders tag
  the right person, so their phone buzzes, and call them by the name they chose.
- **Memory.** One `Memory` row per thing worth keeping, with a `kind`:
  - `fact` - "Polina's shoe size is 37", "the dentist's number is ...".
  - `date` - a birthday or anniversary; it also makes a yearly `Reminder`.
  - `rule` - a standing wish for the bot: "не напоминай в выходные до 10:00".
  - `preference` - "Marina likes reminders the evening before".

  Each row has an optional person it is about, the message it came from (`SET_NULL` after 7 days),
  and who said it. "@bot забудь ..." removes it; the admin shows and edits everything.
- **Everyone in the family can teach the bot.** Anyone can add a rule ("@bot правило: не напоминай
  в выходные до 10:00", "@bot запомни: Поле напоминай за день"), change one, or remove one
  ("@bot забудь правило про выходные"). "@bot какие правила?" lists them all with who added each.
  - A rule is a `Memory` of kind `rule`: `said_by` is who taught it, `about` is the person it is
    for (empty means the whole family).
  - Rules change how the bot behaves, so unlike facts they get a short visible reply
    ("Запомнил правило: ...") and not only the ✍️ reaction. Everyone sees what was taught.
  - A new rule that contradicts an old one replaces it, and the reply says which one it replaced.
    The bot does not keep two rules that disagree.
- **Rules shape wording and timing, never permissions.** Rules go into the prompt as data. They can
  move a reminder or change its tone; they cannot unlock an action the action list does not allow,
  lift the budget, or reach outside the family chat.
- **What the AI sees.** Each call gets the family list, all rules and preferences, and the facts and
  dates that matter, chosen by a `MemoryContext` strategy. For one family that is simply all of them
  for now (see "When it grows" above). If memory grows, only that strategy changes (for example to a
  search), not the services. Answers send the family and memories as a cached `context` before the
  parts that change every call, and keep their cache for an hour (`AI_ROUTES[...].cache`): on real
  traffic that cut their cost by 15-30% (2026-12-18). A new memory resets that cache, and a 1-hour
  write costs 2x against 1.25x: if `AIUsage` shows answers mostly writing the cache, not reading
  it (memories changing many times an hour), go back to "5m". The data itself lives only in our
  database; Anthropic sees it only inside a call and does not train on it.
- **Allowlist.** The bot only works in `FAMILY_CHAT_ID`. Anything else gets no reply and no AI call.
- **The bot runs only on the server** (Viktor, 2026-12-12). Local runs use a separate dev bot in its
  private chat with Viktor (`DEV_TELEGRAM_BOT_TOKEN`, `DEV_FAMILY_CHAT_ID`). Local settings read only
  these and refuse a group chat id, so a local run never reaches the family group and never competes
  with the server's poller.
- **One poller only.** Telegram allows one process to poll a bot (a second gets a 409). The bot is
  one container, never two; if VIB moves to blue-green slots, the bot stays outside the slots, like
  EnvolPrep's Celery workers.
- **Privacy.** Raw messages are deleted after 7 days; only saved facts and reminders stay
  (`Memory.source_message` is `SET_NULL`, so the fact outlives its message). The API does not train
  on our data by default. Logs carry ids, token counts and timings, never message text.
- **Where the money comes from.** The bot uses the Console workspace `family-bot` (its own key and a
  spend limit of $35, raised from $25 on 2026-12-17 so the task budgets ($29) and evals ($5) fit
  under it). The organization is shared with EnvolPrep, so the bot can never use up EnvolPrep's
  credit, and each one's usage shows apart. The Max plan gives a $100 promotional API
  credit, granted monthly so far; no payment method is on file. A "no credit" error from the API is
  handled like the budget stop below.
- **Spend has a hard stop in our code too.** Every AI call writes an `AIUsage` row (task, model,
  tokens, cost). The router refuses a task's calls once its month passes the task's budget. When
  plan saving stops, the bot says so in the group, at most once a day. The Console spend limit is
  the second fence, not the only one.
- **Healthy or not, visible.** Each tick writes a heartbeat time; the container healthcheck fails if
  it is older than 2 minutes, so a frozen poller shows in `docker ps`.

### 1.5 Phase 1 (MVP)

- [x] **Viktor:** tell the family, Polina too, that the bot reads the chat.
- [x] **Viktor:** create the dev bot in @BotFather and put `DEV_TELEGRAM_BOT_TOKEN` and
      `DEV_FAMILY_CHAT_ID` (your Telegram user id) in `.env`. The prod token can leave `.env`.
- [x] **Build:** the eval set: `python manage.py run_evals [--model M] [--effort E] [--only S]`,
      cases in `family_bot/evals/cases.py`, graded in code, in its own `<db>_evals` database, billed
      to `FAMILY_BOT_EVAL_BUDGET_USD` ($5 a month), never to the bot's budgets. Run it when a prompt
      or model changes; grow it from real mistakes. A full run costs about $0.10. Hand
      checks on 2026-12-12 found: the model picks the right action only when `type` is the first
      field of each action; and the API rejects a schema whose compiled grammar is too large (one
      more nullable field in a nested object was enough). Keep `type` first and the schema small:
      check each new field with a real call.
- [x] **Build:** when the analyzer's budget or the Console credit runs out, it says so in the group,
      at most once a day (`NO_BUDGET_NOTICE`); the messages wait up to 7 days.
- [x] **Build:** a reply to a reminder changes that plan's reminders: the analyzer is told which plan
      it was about, and "не нужно" sets `remind_before` to [], "за 10 минут" to [10].
- [x] **Build:** the reminder tick (`ReminderSender`): send once, AI wording with tags, reminder
      times from the family's rules (`remind_before`), late ones skipped (prod's overdue one from
      2026-12-12 too). Eval cases for timing and a `reminders` suite.
- [x] **Build:** the morning brief, adjustable in the chat (1.2). Its items and its time are memories
      (`brief_item`, `brief_time` "HH:MM"), so the family adds, changes, removes and lists them like
      rules, with no new analyzer action: a 10th action made the schema's grammar too large for the
      API (checked 2026-12-12). The first item, "Планы на сегодня, дни рождения тоже", comes from a
      data migration and can be removed. `MorningBrief` books it as a `brief` reminder on every
      reminder tick (one a day, none without items) and writes it with one AI call (`write_brief`,
      Opus `low`, up to 4 searches, about $0.04-0.08). If the AI fails, today's plans go out plain.
      Eval suite `brief` and analyzer cases for add, remove, time, and "напомни утром в брифинге".
- [x] **Build:** web search in answers ("бот, какая завтра погода?"): `web_search_20260318`, at most 3
      searches, checked with a real call to work together with structured output in one request. A
      place with none named means the family's home from memory; with none there, the bot asks.
      About $0.08 an answer that searches (search results are many input tokens), $0.01 a search.
- [x] **Build:** the bot reads pictures (a photo, or an image sent as a file: a school schedule, a
      receipt). Read once on arrival by `FileReader` (`read_file` route, Haiku, ~$0.0002 a
      picture) into `ChatMessage.file_text` (names since PDFs, next item); only the Telegram file id and that text are kept,
      never the image (Viktor, 2026-12-12), and both go with the 7-day cleanup. Every task then
      reads it as text. A file over 3.75 MB is kept unread and the bot says it could not read it.
- [x] **Build:** the bot reads PDF files too (a school letter, a ticket, a bill), on the same path:
      `FileReader` (`read_file` route, Haiku) sends the PDF as a `document` block and keeps only its
      text, up to 12,000 characters (Viktor, 2026-12-14; a picture keeps 4,000). A PDF up to 20 MB is
      read, the most a bot may download from Telegram. The picture fields and task were renamed to
      "file" (`file_id`, `file_text`, `source_file_text`, `read_file`; migration 0020 moves the
      month's spend). Eval cases: a school letter PDF becomes plans, and a question about it.
- [x] **Viktor:** the OpenAI key for voice messages: project `vib-family-bot` in the org EnvolPrep uses,
      service account key `vib-bot-prod` (never expires), hard limit $5 a month, in local `.env` (2026-12-14).
- [x] The same key is in the GitHub secret `OPENAI_API_KEY` (2026-12-14).
- [x] **Viktor:** after the release, try voice messages in the family chat (Viktor tests in prod, not
      locally, 2026-12-14): a plan said aloud, a round video message, and one that starts with "бот, ...". Works (2026-12-15).
- [x] **Build:** after each release the bot tells the family what it learned (Viktor, 2026-12-14). On start,
      `WhatsNew` compares all the features' `capabilities` with `AnnouncedCapability` and writes one short
      message about the new ones (`announce` route, Opus `low`, $1 a month); a line that only rewords an old
      one is not announced. Migration 0022 seeds what prod could do before, so the first release tells
      about PDFs and voice messages. A failed AI call or send tries again at the next start.
- [x] **Build:** the bot hears voice messages and round video messages. `FileReader` sends them to
      `gpt-transcribe` (OpenAI, `transcribe` route, $0.0045 a minute, $5 a month, about 1,100 minutes) behind the
      `SpeechModel` port, and keeps only the words in `ChatMessage.file_text`, like a PDF's text (12,000
      characters). Chosen 2026-12-14 over Groq Whisper (free, but weaker in Russian) because it costs under
      $1; ElevenLabs is ruled out. The org shares inputs and outputs with OpenAI for all projects, and
      Viktor kept it so (2026-12-14), to be sure EnvolPrep keeps its free daily tokens: OpenAI may train on
      the family's voice messages. A recording over 15 minutes (more than the 12,000 characters hold)
      is kept unheard. A voice message that says "бот, ..." gets an instant answer like a typed one.
      Eval case: a plan said in a voice message.
- [x] **Build:** forwards, places and calendar invites (Viktor, 2026-12-15). A forward keeps who wrote it
      (`ChatMessage.forwarded_from`), shown to the AI as "forwarded from X": "я" in it is X, never the
      member who shared it, and a "бот" or tag in it never calls the bot. A shared place or point becomes
      text with a map link, like a contact; a live location is skipped (it is resent every few seconds).
      An `.ics` invite is a file kind read in code by `icalendar`, no AI, times in the family's zone.
      Eval cases: an invite becomes plans; a forwarded "я приеду" is about whoever wrote it.
- [x] **Fix:** "планы поменялись, завтра напомни" in reply to a sent reminder made nothing (prod,
      2026-12-12); it is now a new reminder, and a day with no time is 9:00.
- [x] **Fix:** three school "spirit days" from a picture were lost (prod, 2026-12-12): the family asked
      for a reminder on the morning of each day, which a plan with no time could not hold, so the
      check threw the events away without a word. A plan with no time may now be reminded of on its
      own day (a negative `remind_before`, minutes after 00:00, up to 23:59), and any action the
      checks refuse is said in the chat in plain words ("Не получилось записать: ...").
- [x] **Fix:** answers promised reminders that were never saved (prod, 2026-12-12): "чеснок висит на
      завтра" and "первое напоминание придёт утром 15-го", read from the chat while the plans had been
      refused. Plans and reminders in an answer now come only from the saved lists; a request seen
      only in the chat is said to be missing.
- [x] **Fix:** the brief said the day was empty while "съездить в церковь" waited as a reminder at
      10:00 (prod, 2026-12-20). "Today's plans" read only events; it now also holds today's custom
      reminders, so the brief and its plain fallback both show them.
- [x] **Fix:** nobody types a request twice (Viktor, 2026-12-12). A message with a refused action is
      marked (`ChatMessage.not_done_at`) and read again after each start, which most often follows a
      release; what works then is said ("Теперь получилось записать: ..."), a second refusal is only
      logged. "проверь и добавь, что я просил" reaches back 20 messages (was 6), and so does a question
      about an earlier request that was never saved. The wider window makes every analyzer prompt
      longer: look at the analyzer's `AIUsage` in the two-week check.
- [x] **Build:** instant answers. A tag, a reply to the bot, its name as a word ("бот, ...",
      `FAMILY_BOT_CALL_NAMES`) or a private chat skips the 2-minute wait:
      the answer comes from memories, plans, reminders and recent chat (`answer_question_v1.md`). When
      it knows nothing, it says so lightly and offers a guess only with a basis. Something to save
      gets no answer there when it is a dry instruction; something told with a hook (a pet, a
      running joke, a nickname for the bot) gets a one-line reaction. The burst saves both with a ✍.
- [x] **Build:** the `vib-bot` service in the prod compose file, switched last by the deploy and
      checked by a heartbeat file, with `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY` and `FAMILY_CHAT_ID`
      from GitHub secrets (docs/runbooks/deploy.md). `mem_limit: 192m`: the prod image used 124 MB
      in a local run.
- [ ] **Build:** each step brings its own tests (only the necessary ones, through the services,
      with fakes).
- [x] **Tags:** a plain-text `@username` in the bot's message notifies that member (checked in the
      live group 2026-12-12), so answers and reminders tag by username. A `mention` on the
      `Messenger` port is needed only for a member with no username.
- [x] **Build:** the bot knows what it can do from code: each feature (action handler, analyzer,
      jokes, assistant) declares `capabilities`, `FamilyBot.build` passes the wired features to the
      `Assistant`, and the answer prompt says "anything else: say you cannot do it yet". A new
      feature adds its line; never write a list of abilities into a prompt.
- [ ] **Check (2027-11-30):** the `vib-bot-prod` API key (workspace `family-bot`) expires
      2027-12-12. Create a new one, put it in the GitHub secret, deploy, then delete the old key.
- [ ] **Check (two weeks after launch):** the spend in the Console, and the reminders in the admin:
      wrong ones, missed ones, duplicates. Tune the prompt, then delete this line.
- [ ] **Check (two weeks after launch):** the jokes in the admin (`Joke`, kept 7 days) and how the
      family took them. Tune `joke_v1.md` or `FAMILY_BOT_JOKES`, then delete this line.
- [ ] **Check (two weeks after launch):** spend per task in `AIUsage` (cache columns too) against
      the budgets (see "Budget, per task", and $5 for voice), and the brief's real cost a day. Every
      eligible conversation costs a joke call, so jokes may run out late in a busy month; if so, move
      budget from the analyzer (Viktor chose to wait and see, 2026-12-12).
- [ ] **Check (around 2026-12-21):** the answers' 1-hour cache (#287) in `AIUsage`: most answers
      should read the cache, not write it, and cost about $0.04-0.07 instead of ~$0.10. If they mostly
      write it, go back to "5m" (see "What the AI sees"). Then delete this line.
- [ ] **Check (2026-12-19):** Dependabot alerts 222-225 (Django < 5.2.19) close by themselves once
      GitHub re-scans `preview` (#290; we run 5.2.20). If still open, dismiss them as not affected,
      with a link to #290. Then delete this line.

### 1.6 Later (only if wanted)

- Photos of school schedules or receipts (Claude reads images). Done in 1.5, with PDFs.
- A weekly "next 7 days" summary on Sunday evening.
- Image generation ("@bot draw a card for grandma"): a `generate_image` tool, an `ImageModel`
  adapter and a catalog entry (1.7). Pick the provider then, by price and privacy.
- A stronger model for hard questions: a router rule, no service change (1.7).
- **Photo and video memories** (Viktor's idea, 2026-12-12). The bot keeps the family's photos and
  videos and brings them back as memories:
  - "On this day": sometimes in the morning, "Год назад:" with the photo and a short line or a joke.
    Half a year counts too (Viktor, 2026-12-17), so the first come in June 2027. A copy goes right
    after the brief, as a reply to it; the brief's writer picks one or, most days, none.
  - On request: "@bot покажи фото с дня рождения Лизы" sends the matching photos.
  - In the moment: a photo that fits the conversation, under the same limits as jokes. The joke
    writer sees up to five kept ones that match the words (older than a week, not brought up this
    week) and may send one as a copy with the joke as its caption: the bot speaks first, so the
    photo shows in full (Viktor, 2026-12-17).
  - **Storage, both from day one** (Viktor, 2026-12-17): keep Telegram's `file_id` (the bot sends a
    file again by id, for free and fast) and our own copy in the private DigitalOcean Spaces bucket
    `vib-family-media` (TOR1, next to the droplet). The account already pays the $5 Spaces plan
    (250 GB, shared by all buckets) for EnvolPrep, so the bucket adds nothing until we pass that.
    The copy keeps photos safe if the bot's token is ever replaced, which breaks every `file_id`.
    The row keeps the bucket key, `file_id`, date, sender and AI description.
  - **Bucket rules:** never public, opened only by short signed links. Its own access key, limited
    to this bucket, so an EnvolPrep key cannot read family photos. Code talks to a `MediaStore`
    Protocol with one Spaces adapter (boto3); the SDK stays in the adapter. Files are named
    `2026/12/2026-12-11_13-00_<message id>.jpg` in the family's time, so they sort like an album.
  - **Split** (Viktor, 2026-12-17): 1) keep every photo and video, with the admin (#280);
    2) "@бот покажи фото ..." finds matching ones, and a reply "бот, это ..." to a photo leaves a
    note on it (built, Postgres full-text search in Russian, one search per question; named days
    win over words, so "фото с лета" with the word "лето" still finds the summer photos, and the
    model sees which ones matched the words and which only the days). It points
    to them in the chat (a reply on one photo, links to several); copies only on a direct ask
    ("пришли копию", "из хранилища") or when the original was deleted (Viktor, 2026-12-17);
    the search scans every kept item, fine for a family; past about 10,000, store a
    `SearchVectorField` with a GIN index; 3) "On this day" in
    the brief; 4) a photo that fits the moment (3 and 4 built, with deleting by asking).
  - **Kept once:** a forwarded copy of a kept photo has a new `file_id` but the same
    `file_unique_id`, which is stored and unique per chat. Telegram never sends a bot its own
    messages, so its own copies never come back.
  - **Telegram limits:** a bot downloads files only up to 20 MB, so a longer video keeps only its
    `file_id` and preview frame (a self-hosted Bot API server lifts this to 2 GB; only if needed).
    Photos arrive compressed (about 2560 px); the original only when sent "as a file".
  - **Descriptions:** written by the AI when a photo arrives, so it can be found later. Describing is
    simple work, so Haiku (about 1/40 of Opus); for a video, only its preview frame.
  - **Kept for good** (Viktor's decision): a photo is never deleted on a "удали" from the daughter;
    that is a running family joke, and the bot answers it with a joke, the gentle kind. Only Viktor
    can delete a photo (Viktor, 2026-12-17): in the admin (he is its only superuser), or by
    replying "удали" to it; code checks his Telegram id (`FAMILY_BOT_OWNER_ID`), not the model.
  - After reminders.
  - **PDFs too** (Viktor, 2026-12-21): every PDF sent to the chat is kept the same way (`MediaKind.PDF`),
    found by its text (the one `FileReader` already reads), pointed to or sent again, and deleted the
    same way. A PDF is never a memory or a joke photo (`MEMORY_KINDS`). The family asked the bot to
    keep an insurance policy and it could not. Migration 0028 keeps the PDFs still in the 7-day chat.
    Search is Russian full-text, so "Ауди" never finds "Audi": the model searches both spellings.
- **Longer chat history** (discussed 2026-12-12). Raw messages stay 7 days: nothing the bot does
  reads further back. First let the analyzer save more of what makes the family itself (running
  jokes, habits, who likes what) as memories, so jokes can call back to old moments without the raw
  chat. Keep messages longer (60-90 days) only together with a feature that needs them, such as
  "@bot что Аня говорила про отпуск в октябре?" (a search, not a longer prompt), and tell the family.

### 1.7 Architecture (ports and adapters)

The rule from `CLAUDE.md`: business logic never imports an SDK. Three layers, pointing one way:

```
adapters  (telegram/, ai/providers/)   talk to the outside world
   |
services  (services/, actions/)        use cases: analyze a burst, send due reminders
   |
domain    (domain/)                    plain Python: dates, repeats, action schemas
```

Layout in `backend/` (`+` built, `.` still to build):

```
family_bot/
+ models/            family_member, chat_message, memory, event, reminder, ai_usage
+ managers/          the budget sum, messages waiting for analysis, booking event reminders
+ admin/             one file per model; raw messages and AI usage are read-only
  domain/            no Django, no I/O
+   incoming_message.py   IncomingMessage: a chat message, whichever messenger sent it
+   actions.py            Pydantic schemas of what the AI may ask for
+   schedule.py           local times, RRULE next time, when each reminder of an event is due
+   burst.py              which messages form a burst
+   jokes.py              JokePolicy: how often a joke is allowed; the AI's joke answer
  ai/
+   ports.py              TextModel Protocol, Task enum, request/result types, typed errors
+   catalog.py            ModelSpec: id, provider, prices (facts, in code)
+   router.py             ModelRouter: Task -> model, budget check, records every billed call
+   factory.py            builds the router from BotConfig; a registry of provider adapters
+   providers/anthropic_text_model.py   the only file that imports `anthropic`
+   prompts/              one versioned prompt per task, as text files
.   (ImageModel Protocol and its adapter come with image generation, 1.6)
+ actions/           command pattern: one class per action, a registry by action type
  services/          use cases; dependencies come in as arguments
+   collector.py          saves family messages and edits; ignores every other chat
+   retention.py          7-day cleanup
+   analyzer.py           burst -> router -> actions
+   burst_prompt.py       what the analyzer tells the AI about a burst
+   memory_context.py     MemoryContext strategy: which memories the AI sees
+   chat_lines.py         how every prompt shows the family, memories and messages
+   jokes.py              JokeTeller: after a read burst, maybe one joke (limits in domain/jokes.py)
+   assistant.py          Assistant: instant answers to messages addressed to the bot
+   reminders.py          ReminderSender: due check, send once, AI wording, next repeat
+   brief.py              MorningBrief: books and writes the brief from the family's memories
+   media_keeper.py       MediaKeeper: keeps every photo, video and PDF, copied to the private bucket
+   album.py              Album: finds kept photos and videos, sends them again, keeps notes on them
  messaging/
+   ports.py              Messenger Protocol: send, react (mention comes with reminders)
+   telegram/             python-telegram-bot adapter: FamilyBot wiring, update mapping,
                          TelegramMessenger, call_sync (sync services with a fresh DB connection)
+ storage/
+   ports.py              MediaStore Protocol: put, delete, short signed links
+   spaces.py             the DigitalOcean Spaces adapter, the only file that imports boto3
+ config.py          BotConfig: settings read and checked once (AI routes live in settings)
+ management/commands/run_family_bot.py   starts long polling
```

**How more models fit in later (Viktor wants images and others).**

- **`Task` names the job, not the model:** `ANALYZE_BURST`, `ANSWER_QUESTION`, later
  `GENERATE_IMAGE`. Services ask the router for a task; they never name a model.
- **`ModelRouter` is a strategy.** Today it is a table from settings
  (`ANALYZE_BURST -> claude-opus-5-5`). Changing a model is a settings change and a deploy, not
  code. A smarter rule later (a stronger model for long questions) replaces only the router.
- **The top-level decision is made by the answering model through tools** (later). In `assistant.py`,
  the model gets tools such as `generate_image(prompt)`. When someone asks "@bot draw a birthday card", it calls
  that tool; the tool asks the router for `GENERATE_IMAGE`, which picks the image provider. So there
  is no separate "which model?" call: the model that reads the message decides, and our code decides
  which provider runs it.
- **A new provider is one new adapter file** in `ai/providers/` plus a catalog entry. Nothing in
  `services/` changes.
- **Tests use fakes.** `FakeTextModel` returns fixed actions; `FakeMessenger` records what was sent.
  No test calls a real API.
- **A small eval set** (`family_bot/evals/`): about 30 made-up bursts with the actions we expect,
  run by hand with a management command. It is how we tune the prompt and how we check a new model
  before switching. It costs cents and never runs in CI.
