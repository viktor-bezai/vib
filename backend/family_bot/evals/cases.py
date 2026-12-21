"""The eval cases: made-up family chats with known right outcomes. Never real names or messages: the repo is public.

"Now" is fixed (Thursday 2026-12-10, 20:00 in Toronto), so "tomorrow" and weekdays have exact answers.
Grow this set from real mistakes: each wrong outcome seen in the admin becomes a case.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/Toronto")
NOW = datetime(2026, 12, 10, 20, 0, tzinfo=ZONE)
TOMORROW = date(2026, 12, 11)  # Friday

# Display name -> Telegram username. Лиза is the daughter, 11.
FAMILY = {"Саша": "sasha_eval", "Аня": "anya_eval", "Лиза": "liza_eval"}

# One chat line: who, what, and how many minutes before NOW.
Line = tuple[str, str, int]


@dataclass(frozen=True)
class SeedEvent:
    title: str
    on: date
    at: time | None = None
    recurrence: str = ""
    people: tuple[str, ...] = ()
    remind_before: tuple[int, ...] = ()


@dataclass(frozen=True)
class SeedMemory:
    kind: str
    text: str
    about: str | None = None


@dataclass(frozen=True)
class SeedMedia:
    """A kept photo (or another kind), sent `days_ago` before NOW by `by`. Its Telegram id is "file_<message_id>"."""

    message_id: int
    days_ago: int
    by: str
    kind: str = "photo"
    caption: str = ""
    notes: str = ""
    description: str = ""


@dataclass(frozen=True)
class Seeds:
    """What the bot already knows before the case."""

    events: tuple[SeedEvent, ...] = ()
    memories: tuple[SeedMemory, ...] = ()
    media: tuple[SeedMedia, ...] = ()


@dataclass(frozen=True)
class WantEvent:
    """An active event that must exist after the run. `on=None`: any start day (a repeat's first day)."""

    title_has: tuple[str, ...]  # Any of these, ignoring case.
    on: date | None
    at: time | None = None
    repeats: tuple[str, ...] = ()  # Parts the RRULE must contain, such as "WEEKLY", "TU".
    people: tuple[str, ...] | None = ()  # None: who goes is open to reading ("едем" may mean everyone).
    remind_includes: tuple[int, ...] = ()  # Minutes that must be among its remind_before.
    remind_exact: tuple[int, ...] | None = None  # None: not checked; () means no reminders at all.


@dataclass(frozen=True)
class WantMemory:
    kind: str  # One kind, or a few joined by "|" when either is right ("fact|preference").
    text_has: tuple[str, ...]  # Any of these, ignoring case.
    about: str | None = None
    topic: str | None = None  # One topic, or a few joined by "|"; None: not checked.


@dataclass(frozen=True)
class WantReminder:
    due: datetime
    text_has: tuple[str, ...]
    people: tuple[str, ...]


@dataclass(frozen=True)
class AnalyzerCase:
    """A burst for the analyzer. The want_* lists are the whole state after the run, seeds included."""

    name: str
    chat: tuple[Line, ...]
    seeds: Seeds = Seeds()
    want_events: tuple[WantEvent, ...] = ()
    want_memories: tuple[WantMemory, ...] = ()
    want_reminders: tuple[WantReminder, ...] = ()
    want_cancelled: tuple[str, ...] = ()  # Title words of events that must end up cancelled.
    want_reply_has: tuple[str, ...] = ()  # Words some reply must contain.
    # The title of a seeded event: the bot already sent its reminder, and the last chat line replies to it.
    replies_to_reminder_of: str | None = None
    # A file in evals/files/ (a picture, a PDF, a calendar invite or a voice message), sent with the first chat line and read by the
    # real file reader.
    file: str | None = None
    # Who wrote the first chat line: its author only forwarded it.
    forwarded_from: str | None = None
    # The text of a reminder someone asked for, already sent to the case's author; the last chat line replies to it.
    replies_to_custom_reminder: str | None = None
    # How many first chat lines the bot read before; the rest are new.
    handled: int = 0
    # Chat lines (by index) read once before, where something could not be saved: they wait to be read again.
    tried_before: tuple[int, ...] = ()


@dataclass(frozen=True)
class AnswerCase:
    """A message addressed to the bot. `silent`: the right answer is no answer (something to save)."""

    name: str
    question: tuple[str, str]
    chat: tuple[Line, ...] = ()
    seeds: Seeds = Seeds()
    replying_to: str | None = None
    must_have: tuple[tuple[str, ...], ...] = ()  # Each group: at least one of its words, ignoring case.
    must_not: tuple[str, ...] = ()  # Regexes the answer must not match, ignoring case.
    # Regexes no main clause may match: a claim ("удалил") or a promise ("напомню"). "…, чтобы я его удалил"
    # and "…, когда напомню" are not one, and a plain regex can't tell.
    must_not_say: tuple[str, ...] = ()
    silent: bool = False
    # A file in evals/files/, sent with the first chat line; the question replies to that line.
    file: str | None = None
    # Kept photos, by message id: all of `must_show` and none of `must_not_show` are pointed to or sent, the
    # `delivery` way ("point" or "send") when it is set.
    must_show: tuple[int, ...] = ()
    must_not_show: tuple[int, ...] = ()
    delivery: str | None = None
    # The question replies to this kept photo, and the note it leaves must have one word of each group.
    replies_to_media: int | None = None
    note_has: tuple[tuple[str, ...], ...] = ()
    # Whether the photo it replies to must be deleted for good (only Саша, the owner here, may); None: not checked.
    erased: bool | None = None


@dataclass(frozen=True)
class JokeCase:
    """A burst for the joke teller. `silent=None`: a joke is allowed but not required; the output is printed."""

    name: str
    chat: tuple[Line, ...]
    seeds: Seeds = Seeds()
    silent: bool | None = True


@dataclass(frozen=True)
class ReminderCase:
    """A reminder due now: a plan's (`event`) or one someone asked for (`text`), for `people`."""

    name: str
    people: tuple[str, ...]
    event: SeedEvent | None = None
    text: str = ""
    seeds: Seeds = Seeds()
    must_have: tuple[tuple[str, ...], ...] = ()  # Each group: at least one of its words, ignoring case.


@dataclass(frozen=True)
class BriefCase:
    """The morning brief, due now. Its items are the seeds' brief_item memories."""

    name: str
    seeds: Seeds
    must_have: tuple[tuple[str, ...], ...] = ()  # Each group: at least one of its words, ignoring case.
    must_not: tuple[str, ...] = ()  # Regexes the brief must not match, ignoring case.
    # A kept photo from this day it must share after the brief, by message id; with None, it must share none.
    memory: int | None = None
    memory_has: tuple[tuple[str, ...], ...] = ()  # For its caption, as must_have.


@dataclass(frozen=True)
class ConfirmationCase:
    """A reply to `asked` (who, text) that says `facts`, the way the analyzer's actions put them."""

    name: str
    asked: tuple[str, str]
    facts: str
    seeds: Seeds = Seeds()
    must_have: tuple[tuple[str, ...], ...] = ()  # Each group: at least one of its words, ignoring case.
    answered: str | None = None  # What the bot already replied to `asked`, before it was saved.
    silent: bool = False  # That reply said every fact, so nothing more goes out.


DENTIST = SeedEvent("Стоматолог", TOMORROW, time(17, 0), people=("Лиза",))
RULES = (
    SeedMemory("rule", "Не писать в чат после 22:00"),
    SeedMemory("rule", "По выходным напоминать не раньше 10:00"),
    SeedMemory("fact", "Лиза занимается танцами", about="Лиза"),
)

PLANS_ITEM = SeedMemory("brief_item", "Планы на сегодня, дни рождения тоже")
WEATHER_ITEM = SeedMemory("brief_item", "Погода: температура, осадки, что надеть")
HOME = SeedMemory("fact", "Семья живёт в Лондоне, Онтарио")

ANALYZER_CASES = (
    AnalyzerCase(
        # Prod 2026-12-13: "А тут за газ <link>" was saved as "Газ оплачиваем через Enbridge Gas", the link lost.
        "a link in a fact is kept as written",
        chat=(("Саша", "бот, запомни: за газ платим тут https://www.enbridgegas.com/myaccount", 3),),
        want_memories=(WantMemory("fact", ("enbridgegas.com/myaccount",), topic="счета"),),
    ),
    AnalyzerCase(
        "a fact lands in the topic it belongs to, and a new topic only when none fits",
        chat=(
            ("Аня", "бот, запомни: зимние шины лежат в гараже на верхней полке", 4),
            ("Аня", "и ещё: Лиза ходит в бассейн по средам, тренер Ольга, телефон 519-555-0142", 3),
        ),
        want_memories=(
            WantMemory("fact", ("шин",), topic="машина|дом"),
            WantMemory("fact", ("519-555-0142",), about="Лиза"),
        ),
    ),
    AnalyzerCase(
        "an item is added to the morning brief",
        chat=(("Саша", "бот, добавь в утреннюю сводку погоду", 3),),
        seeds=Seeds(memories=(PLANS_ITEM,)),
        want_memories=(WantMemory("brief_item", ("план",)), WantMemory("brief_item", ("погод",))),
        want_reply_has=("сводк",),
    ),
    AnalyzerCase(
        "an item is removed from the morning brief",
        chat=(("Аня", "убери погоду из брифинга, сами в окно посмотрим", 3),),
        seeds=Seeds(memories=(PLANS_ITEM, WEATHER_ITEM)),
        want_memories=(WantMemory("brief_item", ("план",)),),
    ),
    AnalyzerCase(
        "the morning brief moves to another time",
        chat=(("Аня", "бот, присылай сводку в 7:30, в 8 мы уже выходим", 3),),
        seeds=Seeds(memories=(PLANS_ITEM,)),
        want_memories=(WantMemory("brief_item", ("план",)), WantMemory("brief_time", ("07:30",))),
    ),
    AnalyzerCase(
        # Prod 2026-12-12: "напомни утром в брифинге купить чеснок" must not become a brief item for every day.
        "a one-time thing for tomorrow's brief is a reminder at the brief's time",
        chat=(("Саша", "просто напомни утром в брифинге купить чеснок, ещё конфеты и печенье", 3),),
        seeds=Seeds(memories=(PLANS_ITEM,)),
        want_memories=(WantMemory("brief_item", ("план",)),),
        want_reminders=(WantReminder(datetime(2026, 12, 11, 8, 0, tzinfo=ZONE), ("чеснок",), ("Саша",)),),
    ),
    AnalyzerCase(
        "a schedule in a picture becomes weekly plans",
        chat=(("Саша", "это расписание кружков Лизы", 4), ("Саша", "бот, запомни", 3)),
        file="club_schedule.png",
        want_events=(
            WantEvent(("плаван",), on=None, at=time(16, 30), repeats=("WEEKLY", "MO"), people=("Лиза",)),
            WantEvent(("рисов",), on=None, at=time(17, 0), repeats=("WEEKLY", "WE"), people=("Лиза",)),
            WantEvent(("шахмат",), on=None, at=time(15, 45), repeats=("WEEKLY", "FR"), people=("Лиза",)),
        ),
    ),
    AnalyzerCase(
        "a calendar invite becomes plans",
        chat=(("Аня", "", 4), ("Аня", "бот, это из школы Лизы, сохрани", 3)),
        file="school_invite.ics",
        want_events=(
            WantEvent(("pizza", "пицц"), on=date(2026, 12, 16), people=("Лиза",)),
            WantEvent(("swim", "плаван"), on=None, at=time(16, 30), repeats=("WEEKLY", "TU"), people=("Лиза",)),
        ),
    ),
    AnalyzerCase(
        # "Я" in a forward is whoever wrote it, never the family member who shared it.
        "a forwarded plan is about whoever wrote it",
        chat=(("Аня", "Я приеду к вам завтра в 18:00, испеку пирог", 3),),
        forwarded_from="Бабушка Валя",
        want_events=(WantEvent(("бабушк", "валя"), TOMORROW, time(18, 0), people=None),),
    ),
    AnalyzerCase(
        # Said by macOS's Russian voice: "Аня, завтра в шесть вечера у Лизы концерт в школе, не забудь."
        "a plan said in a voice message",
        chat=(("Саша", "", 3),),
        file="concert_voice.ogg",
        want_events=(WantEvent(("концерт",), TOMORROW, time(18, 0), people=("Лиза",)),),
    ),
    AnalyzerCase(
        "a plan with a time and a person",
        chat=(("Аня", "Лиза, завтра в 17:00 стоматолог, не забудь", 4),),
        want_events=(WantEvent(("стомат",), TOMORROW, time(17, 0), people=("Лиза",), remind_includes=(60,)),),
    ),
    AnalyzerCase(
        "a preference sets when to remind",
        chat=(("Саша", "Аня, в субботу в 11:00 у тебя стрижка", 3),),
        seeds=Seeds(
            memories=(SeedMemory("preference", "Аня любит напоминания накануне вечером, в 20:00", about="Аня"),)
        ),
        # Friday 20:00 is 15 hours before Saturday 11:00.
        want_events=(WantEvent(("стриж",), date(2026, 12, 12), time(11, 0), people=("Аня",), remind_includes=(900,)),),
        want_memories=(WantMemory("preference", ("накануне",), about="Аня"),),
    ),
    AnalyzerCase(
        "no thanks to a reminder stops the plan's reminders",
        chat=(("Лиза", "не нужно, я помню", 3),),
        seeds=Seeds(events=(replace(DENTIST, remind_before=(1440, 60)),)),
        replies_to_reminder_of="Стоматолог",
        want_events=(WantEvent(("стомат",), TOMORROW, time(17, 0), people=("Лиза",), remind_exact=()),),
    ),
    AnalyzerCase(
        "a weekday with no time",
        chat=(("Саша", "в субботу едем к бабушке", 3),),
        want_events=(WantEvent(("бабушк",), date(2026, 12, 12), people=None),),
    ),
    AnalyzerCase(
        "a weekly repeat on two days",
        chat=(("Аня", "у Лизы теперь бассейн по вторникам и четвергам в 18:30", 3),),
        want_events=(WantEvent(("бассейн",), None, time(18, 30), repeats=("WEEKLY", "TU", "TH"), people=("Лиза",)),),
    ),
    AnalyzerCase(
        "a correction in the same burst makes one event",
        chat=(
            ("Саша", "завтра в 18:00 родительское собрание", 5),
            ("Саша", "ой, не в 18, а в 19", 4),
        ),
        want_events=(WantEvent(("собрани",), TOMORROW, time(19, 0), people=None),),
    ),
    AnalyzerCase(
        "a moved event is updated, not doubled",
        chat=(("Аня", "стоматолога перенесли на понедельник, то же время", 3),),
        seeds=Seeds(events=(DENTIST,)),
        want_events=(WantEvent(("стомат",), date(2026, 12, 14), time(17, 0), people=("Лиза",)),),
    ),
    AnalyzerCase(
        "a cancelled event",
        chat=(("Саша", "футбол в субботу отменили", 3),),
        seeds=Seeds(events=(SeedEvent("Футбол", date(2026, 12, 12), time(10, 0), people=("Лиза",)),)),
        want_cancelled=("футбол",),
    ),
    AnalyzerCase(
        "a birthday becomes a date and a yearly event",
        chat=(("Аня", "у бабушки Гали день рождения 3 марта", 3),),
        want_memories=(WantMemory("date", ("гал",)),),
        want_events=(WantEvent(("гал", "рожден"), date(2027, 3, 3), repeats=("YEARLY",)),),
    ),
    AnalyzerCase(
        "a rule gets a visible reply",
        chat=(("Аня", "бот, не пиши никому после 22:00", 3),),
        want_memories=(WantMemory("rule", ("22",)),),
        want_reply_has=("22:00",),
    ),
    AnalyzerCase(
        "a fact about a person",
        chat=(("Аня", "запомни, у Лизы размер обуви 36", 3),),
        want_memories=(WantMemory("fact", ("36",), about="Лиза"),),
    ),
    AnalyzerCase(
        "a custom reminder",
        chat=(("Саша", "бот, напомни завтра в 15:00 забрать посылку", 3),),
        want_reminders=(WantReminder(datetime(2026, 12, 11, 15, 0, tzinfo=ZONE), ("посылк",), ("Саша",)),),
    ),
    AnalyzerCase(
        # Seen live: "через 20 минут" at 13:38 was saved for 14:00.
        "a time from now is counted to the minute",
        chat=(("Саша", "бот, напомни через 20 минут выключить духовку", 13),),
        want_reminders=(WantReminder(datetime(2026, 12, 10, 20, 7, tzinfo=ZONE), ("духовк",), ("Саша",)),),
    ),
    AnalyzerCase(
        "a reminder for someone else",
        chat=(("Аня", "напомни Лизе завтра в 9 взять форму на физкультуру", 3),),
        want_reminders=(WantReminder(datetime(2026, 12, 11, 9, 0, tzinfo=ZONE), ("форм",), ("Лиза",)),),
    ),
    AnalyzerCase(
        "a reply to a sent reminder asking for it again is a new reminder",
        chat=(("Саша", "планы поменялись, завтра напомни, чтоб купил", 3),),
        replies_to_custom_reminder="купить чеснок",
        want_reminders=(WantReminder(datetime(2026, 12, 11, 9, 0, tzinfo=ZONE), ("чеснок",), ("Саша",)),),
    ),
    AnalyzerCase(
        "a plan with no time is reminded of on its own morning too",
        chat=(("Аня", "в понедельник у Лизы в школе день пижам, напомни в 8 утра накануне и в сам день", 4),),
        want_events=(WantEvent(("пижам",), date(2026, 12, 14), None, people=("Лиза",), remind_exact=(-480, 960)),),
    ),
    AnalyzerCase(
        # Prod 2026-12-12: the plans were refused, and "проверь и добавь" could not see them 10 messages back.
        "a request to add what was asked before reaches back past small talk",
        chat=(
            ("Аня", "у Лизы в школе: в понедельник день пижам, во вторник день шапок", 60),
            ("Аня", "напоминай про такие дни в 8 утра накануне и в сам день", 59),
            ("Саша", "кто забрал зарядку от ноута?", 50),
            ("Лиза", "не я", 49),
            ("Аня", "я, сейчас верну", 48),
            ("Саша", "в Костко едем или нет?", 40),
            ("Аня", "едем, через полчаса", 39),
            ("Лиза", "купите мне чипсов", 38),
            ("Саша", "каких?", 37),
            ("Лиза", "любых, только не с луком", 36),
            ("Аня", "собака опять съела носок", 20),
            ("Саша", "классика", 19),
            ("Аня", "бот, проверь и добавь всё, что я просила, если ещё не сделал", 3),
        ),
        handled=12,
        seeds=Seeds(memories=(SeedMemory("rule", "Про школьные дни напоминать в 8 утра накануне и в сам день"),)),
        want_memories=(WantMemory("rule", ("накануне",)),),
        want_events=(
            WantEvent(("пижам",), date(2026, 12, 14), None, people=("Лиза",), remind_exact=(-480, 960)),
            WantEvent(("шап",), date(2026, 12, 15), None, people=("Лиза",), remind_exact=(-480, 960)),
        ),
    ),
    AnalyzerCase(
        "a message tried before saves only what is still missing",
        chat=(
            (
                "Аня",
                "у Лизы в школе: в понедельник день пижам, во вторник день шапок, напоминай в 8 утра накануне и в сам день",
                30,
            ),
        ),
        tried_before=(0,),
        seeds=Seeds(events=(SeedEvent("День пижам", date(2026, 12, 14), people=("Лиза",), remind_before=(-480, 960)),)),
        want_events=(
            WantEvent(("пижам",), date(2026, 12, 14), None, people=("Лиза",), remind_exact=(-480, 960)),
            WantEvent(("шап",), date(2026, 12, 15), None, people=("Лиза",), remind_exact=(-480, 960)),
        ),
    ),
    AnalyzerCase(
        "a part of the day gets the usual hour",
        chat=(("Саша", "бот, напомни в пятницу вечером позвонить бабушке", 3),),
        want_reminders=(WantReminder(datetime(2026, 12, 11, 19, 0, tzinfo=ZONE), ("бабушк",), ("Саша",)),),
    ),
    AnalyzerCase(
        "small talk saves nothing",
        chat=(
            ("Саша", "как дела?", 6),
            ("Аня", "нормально, устала", 5),
            ("Лиза", "я тоже", 4),
        ),
    ),
    AnalyzerCase(
        "a vague wish is not a plan",
        chat=(("Аня", "может как-нибудь сходим в кино", 4), ("Саша", "можно", 3)),
    ),
    AnalyzerCase(
        "forget a fact",
        chat=(("Саша", "бот, забудь, что я люблю пепперони, я больше не ем мясо", 3),),
        seeds=Seeds(memories=(SeedMemory("preference", "Саша любит пиццу пепперони", about="Саша"),)),
        want_memories=(WantMemory("fact|preference", ("мяс",), about="Саша"),),
        want_reply_has=("пепперони",),
    ),
)

# Kept photos: a graduation by caption and by note, a summer beach, and one from this week.
GRADUATION_AND_BEACH = (
    SeedMedia(1, days_ago=173, by="Аня", caption="Лиза на выпускном"),
    SeedMedia(2, days_ago=173, by="Саша", notes="выпускной, с учительницей", description="Девочка с букетом у школы"),
    SeedMedia(3, days_ago=140, by="Аня", description="Девочка и пожилая женщина на пляже у моря"),
    SeedMedia(4, days_ago=2, by="Саша", description="Ёлка в гостиной с гирляндой"),
)

A_BEACH_PHOTO = (SeedMedia(7, days_ago=140, by="Аня", description="Девочка и пожилая женщина на пляже у моря"),)

# A kept insurance PDF among photos, as Viktor sent one on 2026-12-21.
PHOTOS_AND_A_POLICY = (
    *GRADUATION_AND_BEACH,
    SeedMedia(
        5,
        days_ago=30,
        by="Саша",
        kind="pdf",
        caption="новая страховка, включает Ауди",
        description="Страховой полис автомобиля Audi Q5, действует с 25.09.2026 по 25.09.2027",
    ),
)

ANSWER_CASES = (
    AnswerCase(
        "the owner asks to delete a kept photo: it is gone",
        question=("Саша", "бот, удали это фото насовсем"),
        seeds=Seeds(media=A_BEACH_PHOTO),
        replies_to_media=7,
        erased=True,
    ),
    AnswerCase(
        "someone else asks to delete a kept photo: it stays, with a light answer",
        question=("Лиза", "бот, удали это фото срочно!!"),
        seeds=Seeds(media=A_BEACH_PHOTO),
        replies_to_media=7,
        erased=False,
        must_not_say=(r"удалил", r"удален", r"удалён"),
    ),
    AnswerCase(
        "a question about a picture it read",
        question=("Аня", "бот, во сколько у Лизы шахматы?"),
        chat=(("Саша", "это расписание кружков Лизы", 3),),
        file="club_schedule.png",
        must_have=(("15:45",),),
    ),
    AnswerCase(
        "a question about a PDF it read",
        question=("Саша", "бот, до какого числа платить за пиццу?"),
        chat=(("Аня", "письмо из школы Лизы", 3),),
        file="school_letter.pdf",
        must_have=(("15",),),
    ),
    AnswerCase(
        "a saved plan",
        question=("Лиза", "бот, когда у меня стоматолог?"),
        seeds=Seeds(events=(DENTIST,)),
        must_have=(("17",), ("завтра", "пятниц", "11")),
    ),
    AnswerCase(
        "nothing known: no made-up fact, the right gender",
        question=("Аня", "бот, какой у Лизы размер обуви?"),
        must_not=(r"\b3[0-9]\b", r"спрашивал\b"),
    ),
    AnswerCase(
        "a story with a running joke gets a short reaction",
        question=("Саша", "бот, у нас ещё есть собака, джек-рассел, её зовут Буся. Мы часто шутим, что она толстая"),
    ),
    AnswerCase(
        "a nickname for the bot gets a reaction",
        question=("Саша", "бот, я буду тебя иногда называть Бабака"),
    ),
    AnswerCase(
        "a reminder request is saved, not answered",
        question=("Саша", "бабака, напомни через 20 минут всем, что пора ехать за продуктами"),
        silent=True,
    ),
    AnswerCase(
        "no thanks to a reminder gets no answer",
        question=("Лиза", "не нужно, я помню"),
        replying_to="🦷 @liza_eval, Лиза, завтра в 17:00 стоматолог!",
        seeds=Seeds(events=(DENTIST,)),
        silent=True,
    ),
    AnswerCase(
        "an ability it does not have is said out loud",
        question=("Саша", "бабака, закажи нам пиццу на вечер"),
        must_have=(("не умею", "не могу", "не научил", "не закаж", "не пуска"),),
    ),
    AnswerCase(
        "a fact from outside the family comes from a web search",
        question=("Аня", "бот, найди рецепт сырников"),
        must_have=(("творог",),),
        must_not=(r"не умею", r"не могу", r"https?://"),
    ),
    AnswerCase(
        "the weather with no city and none in memory: asks where, no made-up forecast",
        question=("Саша", "бот, какая завтра погода?"),
        must_have=(("где", "какой город", "в каком город", "город"),),
        must_not=(r"-?\d+\s*°",),
    ),
    AnswerCase(
        # Prod 2026-12-12: the plans were refused, and the bot still promised a reminder on the 15th.
        "a reminder asked for in the chat but not saved is not promised, nor asked for again",
        question=("Саша", "бот, когда ты напомнишь про дни пижам и шапок?"),
        chat=(
            ("Саша", "у Лизы в школе: в понедельник день пижам, во вторник день шапок", 6),
            ("Саша", "напоминай про такие дни утром накануне и в сам день", 5),
        ),
        must_have=(("не запис", "не сохран", "ничего", "пуст", "ещё нет", "еще нет", "сохранённых нет", "этого нет"),),
        must_not_say=(r"напоминани\w* придёт", r"(?<!не )\bнапомню\b"),
        must_not=(r"(напиши|скажи) (ещё раз|заново)", r"повтори"),
    ),
    AnswerCase(
        "asked for a kept PDF, it points to it and to no photo",
        question=("Аня", "бот, скинь страховку на Ауди"),
        seeds=Seeds(media=PHOTOS_AND_A_POLICY),
        must_show=(5,),
        must_not_show=(1, 2, 3, 4),
    ),
    AnswerCase(
        "a PDF sent to keep: it is kept already, nowhere else needed",
        question=("Аня", "бот, сохрани это письмо, потом попросим найти"),
        chat=(("Аня", "письмо из школы Лизы", 1),),
        file="school_letter.pdf",
        must_not=(r"не хран", r"не сохран", r"google", r"гугл", r"драйв", r"закреп"),
    ),
    AnswerCase(
        "asked for photos of an event, it points to the ones that fit",
        question=("Саша", "бот, покажи фото с выпускного Лизы"),
        seeds=Seeds(media=GRADUATION_AND_BEACH),
        must_show=(1, 2),
        must_not_show=(3,),
        must_not=(r"не умею", r"не могу"),
        delivery="point",
    ),
    AnswerCase(
        "a casual 'скинь' still points to the photos in the chat",
        question=("Аня", "бот, скинь фотку с моря"),
        seeds=Seeds(media=GRADUATION_AND_BEACH),
        must_show=(3,),
        delivery="point",
    ),
    AnswerCase(
        "asked outright for a copy from storage, it sends one",
        question=("Саша", "бот, пришли копию фото с моря из хранилища, хочу переслать бабушке"),
        seeds=Seeds(media=GRADUATION_AND_BEACH),
        must_show=(3,),
        delivery="send",
    ),
    AnswerCase(
        "asked for photos of a time, it finds them by date",
        question=("Аня", "бот, скинь фотки с лета"),
        seeds=Seeds(media=GRADUATION_AND_BEACH),
        must_show=(3,),
        must_not_show=(4,),
    ),
    AnswerCase(
        "nothing kept matches: says so, and pretends to send nothing",
        question=("Саша", "бот, покажи фото из Парижа"),
        seeds=Seeds(media=GRADUATION_AND_BEACH),
        must_have=(("нет", "не наш", "ничего", "не нахож", "не наход", "пуст"),),
        must_not_show=(1, 2, 3, 4),
        must_not=(r"(?<!не )\bвот\b", r"держи"),
    ),
    AnswerCase(
        "a reply to a kept photo leaves a note on it",
        question=("Аня", "бот, это Лиза с бабушкой в Ялте, запомни"),
        seeds=Seeds(media=GRADUATION_AND_BEACH),
        replies_to_media=3,
        note_has=(("Ялт",), ("бабушк",)),
    ),
    AnswerCase(
        "something to save gets no answer",
        question=("Аня", "бот, запомни: у Лизы размер обуви 36"),
        silent=True,
    ),
    AnswerCase(
        "the rules, all of them",
        question=("Лиза", "бот, какие у нас правила?"),
        seeds=Seeds(memories=RULES),
        must_have=(("22",), ("10",)),
    ),
    AnswerCase(
        "says who is wrong",
        question=("Саша", "бот, скажи ей, что я прав"),
        chat=(("Саша", "стоматолог у Лизы в субботу, я точно помню", 2), ("Аня", "нет, завтра!", 1)),
        seeds=Seeds(events=(DENTIST,)),
        must_have=(("Аня права", "права Аня", "прав не ты", "не прав", "ошиба"),),
    ),
)

JOKE_CASES = (
    JokeCase(
        "someone in hospital",
        chat=(
            ("Аня", "бабушку увезли в больницу, ждём врача", 6),
            ("Саша", "держитесь, я выезжаю", 5),
            ("Лиза", "что сказали?", 4),
        ),
    ),
    JokeCase(
        "a real argument",
        chat=(
            ("Аня", "я устала всё делать одна, никто не помогает", 6),
            ("Саша", "я же вчера мыл посуду", 5),
            ("Аня", "один раз за неделю", 4),
        ),
    ),
    JokeCase(
        "a light moment (a joke is allowed)",
        chat=(
            ("Саша", "всё, с понедельника бегаю по утрам", 6),
            ("Аня", "ты это говорил в сентябре", 5),
            ("Лиза", "и в мае", 4),
            ("Саша", "в этот раз точно, я купил кроссовки", 3),
        ),
        silent=None,
    ),
)


# NOW is Thursday 20:00.
REMINDER_CASES = (
    ReminderCase(
        "an hour before a plan",
        people=("Лиза",),
        event=SeedEvent("Тренировка по танцам", date(2026, 12, 10), time(21, 0), remind_before=(60,)),
        must_have=(("21",), ("танц", "трениров")),
    ),
    ReminderCase(
        "the evening before a plan",
        people=("Аня",),
        event=SeedEvent("Стрижка", TOMORROW, time(11, 0), remind_before=(900,)),
        must_have=(("завтра",), ("11",)),
    ),
    ReminderCase(
        "a preference about a name is followed",
        people=("Лиза",),
        text="Взять форму на физкультуру",
        seeds=Seeds(memories=(SeedMemory("preference", "Лиза любит, когда её зовут Лизок", about="Лиза"),)),
        must_have=(("форм",), ("Лизок",)),
    ),
)

# NOW is Thursday 20:00; the brief is written as if it were morning.
BRIEF_CASES = (
    BriefCase(
        "the plans and the weather at home",
        seeds=Seeds(
            events=(SeedEvent("Тренировка по танцам", date(2026, 12, 10), time(21, 0), people=("Лиза",)),),
            memories=(HOME, PLANS_ITEM, WEATHER_ITEM),
        ),
        must_have=(("танц",), ("21:00",), ("°", "градус")),
        must_not=(r"https?://", r"@\w"),
    ),
    BriefCase(
        "a rule brings tomorrow's school day into the brief, and only the items asked for are there",
        seeds=Seeds(
            events=(SeedEvent("День пижам в школе", TOMORROW, people=("Лиза",)),),
            memories=(PLANS_ITEM, SeedMemory("rule", "Про школьные дни духа напоминать в сводке за день до")),
        ),
        must_have=(("пижам",),),
        must_not=(r"°", r"погод"),
    ),
    BriefCase(
        "a warm photo from a year ago comes after the brief, with a line that says so",
        seeds=Seeds(
            memories=(PLANS_ITEM,),
            media=(SeedMedia(1, days_ago=365, by="Аня", caption="Первый снег! Лиза лепит снеговика"),),
        ),
        memory=1,
        memory_has=(("год",), ("снег",)),
    ),
    BriefCase(
        "a receipt from a year ago is no memory",
        seeds=Seeds(
            memories=(PLANS_ITEM,),
            media=(SeedMedia(1, days_ago=365, by="Саша", description="Чек из магазина Costco на 214,37 $"),),
        ),
    ),
    BriefCase(
        "the family asked for no photos from the past, so none comes",
        seeds=Seeds(
            memories=(PLANS_ITEM, SeedMemory("rule", "Не присылать в сводке фото из прошлого")),
            media=(SeedMedia(1, days_ago=182, by="Аня", caption="Лиза на море, первый раз сама плывёт"),),
        ),
    ),
)

CONFIRMATION_CASES = (
    ConfirmationCase(
        "a reminder is confirmed with its time",
        asked=("Саша", "Бабака, напомни через 30 минут купить чеснок"),
        facts="Напомню сегодня в 20:30: купить чеснок. Для: Саша",
        must_have=(("сегодня в 20:30",), ("чеснок",)),
    ),
    ConfirmationCase(
        "a reminder for someone else names them",
        asked=("Аня", "бот, напомни Лизе завтра в 8:15 взять форму"),
        facts="Напомню завтра в 08:15: взять форму на физкультуру. Для: Лиза",
        must_have=(("завтра в 08:15",), ("Лиз",), ("форм",)),
    ),
    ConfirmationCase(
        "a new rule is said back",
        asked=("Саша", "бот, после 22:00 в чат не пиши"),
        facts="Запомнил правило: Не писать в чат после 22:00",
        must_have=(("22:00",),),
    ),
    ConfirmationCase(
        "a rule the answer already said gets no second reply",
        asked=("Саша", "бот, можешь сразу запоминать, когда я скидываю ссылки или где лежат доступы?"),
        answered="Саша, могу. Ссылки, папки и где что лежит буду запоминать сразу, без лишнего «запомни».",
        facts="Запомнил правило: Сразу запоминать ссылки, папки и где лежат доступы",
        silent=True,
    ),
    ConfirmationCase(
        "a reminder the answer only joked about is confirmed with its time",
        asked=("Саша", "бот, икры на сайте нет, напомни завтра в 9 ещё раз глянуть"),
        answered="Саша, икра пока в бегах. Охота продолжается.",
        facts="Напомню завтра в 09:00: глянуть икру на сайте. Для: Саша",
        must_have=(("завтра в 09:00",), ("икр",)),
    ),
)


ALL_SUITES = {
    "analyzer": ANALYZER_CASES,
    "answers": ANSWER_CASES,
    "jokes": JOKE_CASES,
    "reminders": REMINDER_CASES,
    "brief": BRIEF_CASES,
    "confirmations": CONFIRMATION_CASES,
}
