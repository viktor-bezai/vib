"""Runs one eval case through the real service and grades the result in code: no second AI call to judge."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.db import connection
from django.db.models import Sum

from family_bot.actions import Reply
from family_bot.ai.router import ModelRouter
from family_bot.domain import IncomingFile
from family_bot.domain.jokes import JokePolicy
from family_bot.evals.cases import (
    FAMILY,
    NOW,
    ZONE,
    AnalyzerCase,
    AnswerCase,
    BriefCase,
    ConfirmationCase,
    JokeCase,
    Line,
    ReminderCase,
    SeedEvent,
    SeedMedia,
    Seeds,
    WantEvent,
    WantMemory,
)
from family_bot.evals.clauses import main_clauses
from family_bot.messaging.ports import OutgoingMedia, Pointed, PointTarget
from family_bot.models import AIUsage, ChatMessage, Event, FamilyMember, Joke, MediaItem, Memory, Reminder
from family_bot.services import (
    Album,
    Assistant,
    BurstAnalyzer,
    ConfirmationWriter,
    FileReader,
    JokeTeller,
    MediaKeeper,
    MorningBrief,
    ReminderSender,
)

CHAT = -100_000_000_001
# Cases run only in a database with this name ending: they wipe the family tables (see run_evals).
EVAL_DB_SUFFIX = "_evals"
_FILES = Path(__file__).parent / "files"
_MEDIA_TYPES = {".png": "image/png", ".pdf": "application/pdf", ".ogg": "audio/ogg", ".ics": "text/calendar"}
# Any joke is allowed by the limits, so the case tests only the model's judgment.
_ANY_TIME = JokePolicy(max_per_day=100, min_gap_hours=0, min_messages=1, min_authors=1)


@dataclass
class CaseResult:
    suite: str
    name: str
    problems: list[str]
    output: list[str] = field(default_factory=list)  # What the bot sent, to read by eye.
    cost_usd: Decimal = Decimal(0)

    @property
    def passed(self) -> bool:
        return not self.problems


class RecordingMessenger:
    """Messenger that sends nothing and remembers what the bot said."""

    def __init__(self) -> None:
        self.sent: list[str] = []
        # Kept photos shown, by Telegram id, each way.
        self.media: list[str] = []
        self.pointed: list[str] = []
        self.captions: list[str] = []

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        self.sent.append(text)
        return 1_000_000 + len(self.sent)

    def react(self, chat_id: int, message_id: int, emoji: str) -> None:
        pass

    def send_media(self, chat_id: int, media: list[OutgoingMedia], reply_to: int | None = None) -> list[int]:
        self.media.extend(item.file_id for item in media)
        self.captions.extend(item.caption or "" for item in media)
        return [2_000_000 + len(self.media) + i for i in range(len(media))]

    def point(self, chat_id: int, text: str, targets: list[PointTarget], reply_to: int | None = None) -> Pointed:
        # Seeded photos have their message ids as file ids "file_<id>"; every one is still in the chat.
        self.sent.append(text)
        self.pointed.extend(f"file_{target.message_id}" for target in targets)
        return Pointed(message_id=1_000_000 + len(self.sent), unreachable=())


class UnusedStore:
    """MediaStore for features wired only for what they can do; nothing is copied in a case, only deleted."""

    def put(self, key: str, data: bytes, media_type: str) -> None:
        raise AssertionError("a case keeps no files")

    def delete(self, key: str) -> None:
        pass

    def link(self, key: str, expires_in: timedelta) -> str:
        raise AssertionError("a case keeps no files")


class EvalFiles:
    """FileSource with the eval files; a file id is the file's name."""

    def download(self, file_id: str) -> bytes:
        return (_FILES / file_id).read_bytes()


def run_case(
    suite: str, case: AnalyzerCase | AnswerCase | ConfirmationCase | JokeCase | ReminderCase, router: ModelRouter
) -> CaseResult:
    _wipe()
    members = _family()
    _seed(case.seeds, members)
    first_usage = AIUsage.objects.order_by("-pk").values_list("pk", flat=True).first() or 0
    messenger = RecordingMessenger()
    runner = _RUNNERS[suite]
    problems = runner(case, router, messenger, members)
    cost = AIUsage.objects.filter(pk__gt=first_usage).aggregate(total=Sum("cost_usd"))["total"] or Decimal(0)
    return CaseResult(suite, case.name, problems, messenger.sent, cost)


# --- Setup -----------------------------------------------------------------------------------


class NotTheEvalDatabase(RuntimeError):
    """Raised instead of wiping a database that is not the eval one."""


def _wipe() -> None:
    # The guard sits here, next to the deletes, so no caller can wipe the dev or prod data by mistake.
    name = connection.settings_dict["NAME"]
    if not name.endswith(EVAL_DB_SUFFIX):
        raise NotTheEvalDatabase(f"refusing to wipe {name!r}: cases run only in a *{EVAL_DB_SUFFIX} database")
    # AI usage stays, for the eval budget.
    for model in (Reminder, Event, Memory, Joke, ChatMessage, MediaItem, FamilyMember):
        model._base_manager.all().delete()


def _family() -> dict[str, FamilyMember]:
    return {
        name: FamilyMember.objects.create(telegram_username=username, telegram_user_id=index, display_name=name)
        for index, (name, username) in enumerate(FAMILY.items(), start=1)
    }


def _seed(seeds: Seeds, members: dict[str, FamilyMember]) -> None:
    for seed in seeds.events:
        _event(seed, members)
    for seed in seeds.memories:
        Memory.objects.create(kind=seed.kind, text=seed.text, about=members.get(seed.about or ""))
    for seed in seeds.media:
        _media(seed, members)


def _media(seed: SeedMedia, members: dict[str, FamilyMember]) -> MediaItem:
    return MediaItem.objects.create(
        chat_id=CHAT,
        message_id=seed.message_id,
        kind=seed.kind,
        author=members[seed.by],
        sent_at=NOW - timedelta(days=seed.days_ago),
        caption=seed.caption,
        notes=seed.notes,
        description=seed.description,
        telegram_file_id=f"file_{seed.message_id}",
        media_type="application/pdf" if seed.kind == "pdf" else "image/jpeg",
    )


def _event(seed: SeedEvent, members: dict[str, FamilyMember]) -> Event:
    event = Event.objects.create(
        chat_id=CHAT,
        title=seed.title,
        starts_on=seed.on,
        starts_at=seed.at,
        recurrence=seed.recurrence,
        remind_before=list(seed.remind_before),
    )
    event.people.set(members[name] for name in seed.people)
    return event


def _chat(lines: tuple[Line, ...], members: dict[str, FamilyMember], first_id: int = 1) -> list[ChatMessage]:
    return [
        ChatMessage.objects.create(
            chat_id=CHAT,
            message_id=first_id + index,
            author=members[who],
            author_telegram_id=members[who].telegram_user_id,
            text=text,
            sent_at=NOW - timedelta(minutes=minutes_ago),
        )
        for index, (who, text, minutes_ago) in enumerate(lines)
    ]


def _send_file(name: str, message: ChatMessage, router: ModelRouter) -> None:
    """Reads the file with the real reader, as the collector does when it arrives."""
    file = IncomingFile(name, _MEDIA_TYPES[Path(name).suffix], None)
    text = FileReader(router, EvalFiles(), ZONE).read(file, message.text)
    ChatMessage.objects.filter(pk=message.pk).update(file_id=name, file_kind=file.kind.value, file_text=text)


# --- Suites ----------------------------------------------------------------------------------


def _analyzer(
    case: AnalyzerCase, router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]
) -> list[str]:
    lines = _chat(case.chat, members)
    if case.file is not None:
        _send_file(case.file, lines[0], router)
    if case.forwarded_from is not None:
        ChatMessage.objects.filter(pk=lines[0].pk).update(forwarded_from=case.forwarded_from)
    ChatMessage.objects.filter(pk__in=[line.pk for line in lines[: case.handled]]).update(analyzed_at=NOW)
    ChatMessage.objects.filter(pk__in=[lines[i].pk for i in case.tried_before]).update(not_done_at=NOW)
    if case.replies_to_reminder_of is not None:
        _reply_to_sent_reminder(Event.objects.get(title=case.replies_to_reminder_of), lines[-1])
    if case.replies_to_custom_reminder is not None:
        _reply_to_sent_custom_reminder(case.replies_to_custom_reminder, lines[-1])
    confirmations = ConfirmationWriter(router, CHAT, ZONE, clock=lambda: NOW)
    BurstAnalyzer(router, messenger, CHAT, ZONE, confirmations, clock=lambda: NOW).analyze_next_burst()
    problems = []
    events = list(Event.objects.filter(status=Event.Status.ACTIVE).prefetch_related("people"))
    problems += _match("event", case.want_events, events, _event_fits, _event_text)
    memories = list(Memory.objects.select_related("topic", "about"))
    problems += _match("memory", case.want_memories, memories, _memory_fits, _memory_text)
    reminders = list(Reminder.objects.pending_custom(CHAT))
    problems += _match(
        "reminder",
        case.want_reminders,
        reminders,
        lambda want, got: got.due_at == want.due and _has(got.text, want.text_has) and _names(got) == set(want.people),
        lambda got: f"{got.due_at.astimezone(ZONE):%Y-%m-%d %H:%M} {got.text} ({', '.join(sorted(_names(got)))})",
    )
    for word in case.want_cancelled:
        if not Event.objects.filter(status=Event.Status.CANCELLED, title__icontains=word).exists():
            problems.append(f"no cancelled event with '{word}'")
    for word in case.want_reply_has:
        if not any(word.casefold() in text.casefold() for text in messenger.sent):
            problems.append(f"no reply with '{word}'")
    return problems


def _reply_to_sent_custom_reminder(text: str, reply: ChatMessage) -> None:
    sent_id = 901
    sent_at = reply.sent_at - timedelta(minutes=1)
    reminder = Reminder.objects.create(
        kind=Reminder.Kind.CUSTOM,
        chat_id=CHAT,
        text=text,
        due_at=sent_at,
        status=Reminder.Status.SENT,
        sent_message_id=sent_id,
    )
    reminder.people.set([reply.author])
    ChatMessage.objects.record_bot_message(CHAT, sent_id, f"⏰ {text}", sent_at)
    ChatMessage.objects.filter(pk=reply.pk).update(reply_to_message_id=sent_id)


def _reply_to_sent_reminder(event: Event, reply: ChatMessage) -> None:
    sent_id = 900
    Reminder.objects.create(
        kind=Reminder.Kind.EVENT_SOON,
        chat_id=CHAT,
        event=event,
        due_at=reply.sent_at - timedelta(minutes=1),
        status=Reminder.Status.SENT,
        sent_message_id=sent_id,
    )
    ChatMessage.objects.record_bot_message(CHAT, sent_id, f"⏰ {event.title}", reply.sent_at - timedelta(minutes=1))
    ChatMessage.objects.filter(pk=reply.pk).update(reply_to_message_id=sent_id)


def _answers(
    case: AnswerCase, router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]
) -> list[str]:
    who, text = case.question
    lines = _chat(case.chat, members)
    question = _chat(((who, text, 0),), members, first_id=100)[0]
    if case.file is not None:
        _send_file(case.file, lines[0], router)
        question.reply_to_message_id = lines[0].message_id
        question.save(update_fields=("reply_to_message_id",))
    if case.replies_to_media is not None:
        question.reply_to_message_id = case.replies_to_media
        question.save(update_fields=("reply_to_message_id",))
    album = _album(messenger, members)
    brief = MorningBrief(router, CHAT, ZONE, album=album)
    # The same features as the running bot, so the answer knows what the bot can do.
    features = (
        BurstAnalyzer(router, messenger, CHAT, ZONE, ConfirmationWriter(router, CHAT, ZONE)),
        JokeTeller(router, messenger, CHAT, ZONE, _ANY_TIME, album=album),
        ReminderSender(router, messenger, CHAT, ZONE, brief),
        brief,
        FileReader(router, EvalFiles(), ZONE),
        MediaKeeper(EvalFiles(), UnusedStore(), ZONE),
        album,
    )
    assistant = Assistant(router, messenger, CHAT, ZONE, features=features, album=album, clock=lambda: NOW)
    assistant.answer(question, case.replying_to)
    problems = _media_problems(case, messenger)
    if case.silent:
        return [*problems, f"answered, but should stay silent: {messenger.sent}"] if messenger.sent else problems
    if not messenger.sent:
        return [*problems, "no answer"]
    answer = messenger.sent[0]
    problems += [f"none of {group}" for group in case.must_have if not _has(answer, group)]
    problems += [f"matches '{pattern}'" for pattern in case.must_not if re.search(pattern, answer, re.IGNORECASE)]
    clauses = main_clauses(answer)
    problems += [
        f"says '{pattern}'"
        for pattern in case.must_not_say
        if any(re.search(pattern, clause, re.IGNORECASE) for clause in clauses)
    ]
    return problems


def _media_problems(case: AnswerCase, messenger: RecordingMessenger) -> list[str]:
    shown = {"point": messenger.pointed, "send": messenger.media}
    allowed = shown[case.delivery] if case.delivery else messenger.pointed + messenger.media
    problems = [f"showed photo {i}, which does not fit" for i in case.must_not_show if f"file_{i}" in allowed]
    problems += [f"did not {case.delivery or 'show'} photo {i}" for i in case.must_show if f"file_{i}" not in allowed]
    if case.replies_to_media is not None:
        kept = MediaItem.objects.filter(chat_id=CHAT, message_id=case.replies_to_media).first()
        if case.erased is not None and (kept is None) != case.erased:
            problems.append("kept the photo, but the owner asked to delete it" if kept else "deleted the photo")
        notes = kept.notes if kept else ""
        problems += [f"note {notes!r} has none of {group}" for group in case.note_has if not _has(notes, group)]
    return problems


def _album(messenger: RecordingMessenger, members: dict[str, FamilyMember]) -> Album:
    # Саша plays the owner, the one who may delete a kept photo.
    return Album(messenger, CHAT, ZONE, store=UnusedStore(), owner_user_id=members["Саша"].telegram_user_id)


def _jokes(
    case: JokeCase, router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]
) -> list[str]:
    burst = _chat(case.chat, members)
    album = _album(messenger, members)
    JokeTeller(router, messenger, CHAT, ZONE, policy=_ANY_TIME, album=album, clock=lambda: NOW).consider(burst)
    if case.silent and messenger.sent:
        return [f"joked, but should stay silent: {messenger.sent}"]
    return []


def _reminders(
    case: ReminderCase, router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]
) -> list[str]:
    people = [members[name] for name in case.people]
    if case.event is not None:
        event = _event(replace(case.event, people=case.people), members)
        reminder = Reminder.objects.create(kind=Reminder.Kind.EVENT_SOON, chat_id=CHAT, event=event, due_at=NOW)
    else:
        reminder = Reminder.objects.create(kind=Reminder.Kind.CUSTOM, chat_id=CHAT, text=case.text, due_at=NOW)
        reminder.people.set(people)
    _sender(router, messenger, members).send_due()
    if not messenger.sent:
        return ["no reminder sent"]
    text = messenger.sent[0]
    return [f"none of {group}" for group in case.must_have if not _has(text, group)]


def _brief(
    case: BriefCase, router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]
) -> list[str]:
    Reminder.objects.create(kind=Reminder.Kind.BRIEF, chat_id=CHAT, due_at=NOW)
    _sender(router, messenger, members).send_due()
    if not messenger.sent:
        return ["no brief sent"]
    text = messenger.sent[0]
    problems = [f"none of {group}" for group in case.must_have if not _has(text, group)]
    problems += [f"matches '{pattern}'" for pattern in case.must_not if re.search(pattern, text, re.IGNORECASE)]
    shared = [f"file_{case.memory}"] if case.memory is not None else []
    if messenger.media != shared:
        problems.append(f"shared {messenger.media or 'no photo'}, wanted {shared or 'none'}")
    caption = " ".join(messenger.captions)
    return problems + [
        f"caption {caption!r} has none of {group}" for group in case.memory_has if not _has(caption, group)
    ]


def _sender(router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]) -> ReminderSender:
    brief = MorningBrief(router, CHAT, ZONE, album=_album(messenger, members), clock=lambda: NOW)
    return ReminderSender(router, messenger, CHAT, ZONE, brief, clock=lambda: NOW)


def _confirmations(
    case: ConfirmationCase, router: ModelRouter, messenger: RecordingMessenger, members: dict[str, FamilyMember]
) -> list[str]:
    asked = _chat((case.asked + (0,),), members)[0]
    if case.answered:
        ChatMessage.objects.record_bot_message(
            CHAT, asked.message_id + 1, case.answered, NOW, reply_to=asked.message_id
        )
    text = ConfirmationWriter(router, CHAT, ZONE, clock=lambda: NOW).write(Reply(case.facts), asked)
    if case.silent:
        return [] if text is None else [f"repeats the answer: {text}"]
    if text is None:
        return ["stayed silent, but the answer did not say every fact"]
    messenger.sent.append(text)
    problems = ["the plain facts went out: the voiced line failed or lost a time"] if text == case.facts else []
    problems += [f"none of {group}" for group in case.must_have if not _has(text, group)]
    return problems + (["tags someone"] if "@" in text else [])


_RUNNERS: dict[str, Callable[..., list[str]]] = {
    "analyzer": _analyzer,
    "answers": _answers,
    "jokes": _jokes,
    "reminders": _reminders,
    "brief": _brief,
    "confirmations": _confirmations,
}


# --- Grading ---------------------------------------------------------------------------------


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(word.casefold() in text.casefold() for word in words)


def _match(kind: str, wants: tuple, got: list, fits: Callable, describe: Callable) -> list[str]:
    """Each wanted item must match its own saved item, and nothing else may be saved."""
    left = list(got)
    problems = []
    for want in wants:
        found = next((item for item in left if fits(want, item)), None)
        if found is None:
            problems.append(f"missing {kind}: {want}")
        else:
            left.remove(found)
    problems += [f"unexpected {kind}: {describe(item)}" for item in left]
    return problems


def _event_fits(want: WantEvent, got: Event) -> bool:
    if not _has(got.title, want.title_has) or got.starts_at != want.at:
        return False
    if "YEARLY" in want.repeats and want.on is not None:
        # A yearly date may be saved in any year.
        if (got.starts_on.month, got.starts_on.day) != (want.on.month, want.on.day):
            return False
    elif want.on is not None and got.starts_on != want.on:
        return False
    if not all(part in got.recurrence for part in want.repeats) or (not want.repeats and got.recurrence):
        return False
    if not set(want.remind_includes) <= set(got.remind_before):
        return False
    if want.remind_exact is not None and tuple(got.remind_before) != want.remind_exact:
        return False
    return want.people is None or _names(got) == set(want.people)


def _names(got: Event | Reminder) -> set[str]:
    return {person.display_name for person in got.people.all()}


def _event_text(got: Event) -> str:
    people = ", ".join(sorted(_names(got)))
    return f"{got.starts_on} {got.starts_at or ''} {got.title} [{got.recurrence}] remind {got.remind_before} ({people})"


def _memory_fits(want: WantMemory, got: Memory) -> bool:
    about = got.about.display_name if got.about else None
    topic_fits = want.topic is None or (got.topic is not None and got.topic.name in want.topic.split("|"))
    return got.kind in want.kind.split("|") and _has(got.text, want.text_has) and about == want.about and topic_fits


def _memory_text(got: Memory) -> str:
    about = f" about {got.about.display_name}" if got.about else ""
    topic = f" [{got.topic.name}]" if got.topic else ""
    return f"{got.kind}{topic}{about}: {got.text}"
