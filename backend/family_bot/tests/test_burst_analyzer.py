from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.test import TestCase

from family_bot.ai.ports import BudgetExceeded, InvalidOutput, ProviderUnavailable, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.domain.actions import (
    BurstAnalysis,
    CancelEvent,
    CreateReminder,
    Forget,
    ListRules,
    Remember,
    SaveEvent,
)
from family_bot.domain.confirmations import ConfirmationText
from family_bot.models import ChatMessage, Event, FamilyMember, Memory, Reminder, Topic
from family_bot.services import BurstAnalyzer, ConfirmationWriter
from family_bot.services.analyzer import NO_BUDGET_NOTICE
from family_bot.tests.fakes import FakeMessenger, FakeTextModel

CHAT = -1001
TORONTO = ZoneInfo("America/Toronto")
# Thursday evening; "tomorrow" is Friday 2026-12-11.
NOW = datetime(2026, 12, 10, 20, 0, tzinfo=TORONTO)
TOMORROW = date(2026, 12, 11)
USAGE = TokenUsage(input_tokens=3000, output_tokens=400)


class BurstAnalyzerTests(TestCase):
    def setUp(self) -> None:
        self.kid = FamilyMember.objects.create(telegram_username="kid", telegram_user_id=42, display_name="Саша")
        self.messenger = FakeMessenger()
        self.model = FakeTextModel(BurstAnalysis(actions=[]), USAGE)
        # Down unless a test gives it words, so a reply goes out as its plain facts.
        self.voice = FakeTextModel(ConfirmationText(text=""), USAGE, model_id="claude-opus-5-5")
        self.voice.fail_with = ProviderUnavailable("down")
        self.now = NOW

    def _analyzer(self) -> BurstAnalyzer:
        router = ModelRouter(
            {Task.ANALYZE_BURST: self.model, Task.CONFIRM: self.voice},
            {Task.ANALYZE_BURST: Decimal("3"), Task.CONFIRM: Decimal("1")},
            clock=lambda: self.now,
        )
        confirmations = ConfirmationWriter(router, CHAT, TORONTO, clock=lambda: self.now)
        return BurstAnalyzer(router, self.messenger, CHAT, TORONTO, confirmations, clock=lambda: self.now)

    def _message(
        self, message_id: int, text: str, age: timedelta = timedelta(minutes=3), reply_to: int | None = None
    ) -> ChatMessage:
        return ChatMessage.objects.create(
            chat_id=CHAT,
            message_id=message_id,
            author=self.kid,
            author_telegram_id=42,
            text=text,
            sent_at=NOW - age,
            reply_to_message_id=reply_to,
        )

    def _answer(self, *actions) -> None:
        self.model.answer = BurstAnalysis(actions=list(actions))

    def test_waits_for_a_quiet_chat_and_reads_the_burst_after_a_restart(self) -> None:
        message = self._message(1, "завтра репетиция", age=timedelta(minutes=1))

        self.assertFalse(self._analyzer().analyze_next_burst())
        self.assertEqual(self.model.calls, 0)

        self.now = NOW + timedelta(minutes=1)
        self.assertTrue(self._analyzer().analyze_next_burst())
        message.refresh_from_db()
        self.assertIsNotNone(message.analyzed_at)
        self.assertEqual(self.model.calls, 1)

    def test_the_bots_own_answer_does_not_hold_back_reading(self) -> None:
        self._message(1, "бот, добавь погоду в сводку", age=timedelta(minutes=3))
        ChatMessage.objects.record_bot_message(CHAT, 2, "Сейчас запишу", NOW - timedelta(seconds=10))

        self.assertTrue(self._analyzer().analyze_next_burst())

    def test_a_busy_chat_is_read_once_its_oldest_message_waited_five_minutes(self) -> None:
        self._message(1, "напомни через 10 минут выключить духовку", age=timedelta(minutes=4))
        self._message(2, "а ещё", age=timedelta(seconds=30))
        self.assertFalse(self._analyzer().analyze_next_burst())

        ChatMessage.objects.filter(message_id=1).update(sent_at=NOW - timedelta(minutes=5))

        self.assertEqual([m.message_id for m in self._analyzer().analyze_next_burst()], [1, 2])

    def test_a_plan_becomes_one_event_with_its_reminder_and_a_reaction(self) -> None:
        self._message(1, "Саша, завтра в 17:00 репетиция")
        self._answer(
            SaveEvent(
                type="save_event",
                message_id=1,
                event_id=None,
                title="Репетиция",
                day=TOMORROW,
                at=time(17, 0),
                repeat=None,
                people=[self.kid.pk],
                remind_before=[60],
            )
        )

        self._analyzer().analyze_next_burst()

        event = Event.objects.get()
        self.assertEqual(list(event.people.all()), [self.kid])
        reminder = Reminder.objects.get()
        self.assertEqual(reminder.event, event)
        self.assertEqual(reminder.due_at, datetime(2026, 12, 11, 16, 0, tzinfo=TORONTO))
        self.assertEqual(self.messenger.reactions, [(CHAT, 1, "✍")])

    def test_a_plan_with_no_time_can_be_reminded_of_on_its_own_morning(self) -> None:
        self._message(1, "в пятницу день пижам, напомни утром накануне и в тот день")
        self._answer(
            SaveEvent(
                type="save_event",
                message_id=1,
                event_id=None,
                title="День пижам",
                day=date(2026, 12, 12),
                at=None,
                repeat=None,
                people=[self.kid.pk],
                remind_before=[960, -480],
            )
        )

        self._analyzer().analyze_next_burst()

        dues = list(Reminder.objects.order_by("due_at").values_list("due_at", flat=True))
        self.assertEqual(
            dues, [datetime(2026, 12, 11, 8, 0, tzinfo=TORONTO), datetime(2026, 12, 12, 8, 0, tzinfo=TORONTO)]
        )

    def test_a_same_day_reminder_is_only_for_a_plan_with_no_time_and_only_up_to_its_end(self) -> None:
        self._message(1, "в понедельник в 9 линейка, а во вторник день пижам")
        plan = {"type": "save_event", "message_id": 1, "event_id": None, "repeat": None, "people": [self.kid.pk]}
        self._answer(
            SaveEvent(**plan, title="Линейка", day=date(2026, 12, 14), at=time(9, 0), remind_before=[-60]),
            SaveEvent(**plan, title="День пижам", day=date(2026, 12, 15), at=None, remind_before=[-1440]),
        )

        self._analyzer().analyze_next_burst()

        self.assertFalse(Event.objects.exists())
        notice = "Не получилось записать: план «Линейка» на 14.12; план «День пижам» на 15.12."
        self.assertTrue(self.messenger.sent[0][1].startswith(notice))

    def test_a_moved_event_is_updated_not_made_twice(self) -> None:
        event = Event.objects.create(
            chat_id=CHAT, title="Репетиция", starts_on=TOMORROW, starts_at=time(17, 0), remind_before=[60]
        )
        Reminder.objects.book_for_event(event, NOW, TORONTO)
        self._message(2, "репетицию перенесли на 18")
        self._answer(
            SaveEvent(
                type="save_event",
                message_id=2,
                event_id=event.pk,
                title="Репетиция",
                day=TOMORROW,
                at=time(18, 0),
                repeat=None,
                people=[self.kid.pk],
                remind_before=[60],
            )
        )

        self._analyzer().analyze_next_burst()

        event = Event.objects.get()
        self.assertEqual(event.starts_at, time(18, 0))
        pending = Reminder.objects.get(status=Reminder.Status.PENDING)
        self.assertEqual(pending.due_at, datetime(2026, 12, 11, 17, 0, tzinfo=TORONTO))

    def test_no_budget_is_said_once_a_day_and_the_messages_wait(self) -> None:
        message = self._message(10, "завтра в 17:00 репетиция")
        self.model.fail_with = BudgetExceeded("analyze_burst: $15 used")

        self._analyzer().analyze_next_burst()
        self.now = NOW + timedelta(minutes=1)
        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.sent, [(CHAT, NO_BUDGET_NOTICE, None)])
        message.refresh_from_db()
        self.assertIsNone(message.analyzed_at)

    def test_no_thanks_to_a_reminder_stops_the_plans_other_reminders(self) -> None:
        event = Event.objects.create(
            chat_id=CHAT, title="Репетиция", starts_on=TOMORROW, starts_at=time(17, 0), remind_before=[1440, 60]
        )
        Reminder.objects.create(
            kind=Reminder.Kind.EVENT_SOON,
            chat_id=CHAT,
            event=event,
            due_at=NOW - timedelta(hours=3),
            status=Reminder.Status.SENT,
            sent_message_id=50,
        )
        Reminder.objects.book_for_event(event, NOW, TORONTO)
        self._message(5, "не нужно", reply_to=50)
        self._answer(
            SaveEvent(
                type="save_event",
                message_id=5,
                event_id=event.pk,
                title="Репетиция",
                day=TOMORROW,
                at=time(17, 0),
                repeat=None,
                people=[self.kid.pk],
                remind_before=[],
            )
        )

        self._analyzer().analyze_next_burst()

        self.assertIn(
            f"message 5 replies to your reminder about the plan event id {event.pk}", self.model.requests[0].user
        )
        self.assertFalse(Reminder.objects.filter(status=Reminder.Status.PENDING).exists())

    def test_a_reply_to_the_morning_brief_is_read_like_any_message(self) -> None:
        Reminder.objects.create(
            kind=Reminder.Kind.BRIEF,
            chat_id=CHAT,
            due_at=NOW - timedelta(hours=12),
            status=Reminder.Status.SENT,
            sent_message_id=60,
        )
        message = self._message(6, "спасибо", reply_to=60)

        self._analyzer().analyze_next_burst()

        self.assertIn("message 6 replies to your reminder about the morning brief", self.model.requests[0].user)
        message.refresh_from_db()
        self.assertIsNotNone(message.analyzed_at)

    def test_an_action_on_an_unknown_event_is_skipped_and_the_rest_still_apply(self) -> None:
        message = self._message(3, "размер обуви у Саши 37, и отмени ту встречу")
        self._answer(
            CancelEvent(type="cancel_event", message_id=3, event_id=999),
            Remember(
                type="remember",
                topic="семья",
                message_id=3,
                kind="fact",
                text="Размер обуви у Саши 37",
                about=self.kid.pk,
                day=None,
                replaces_memory_id=None,
            ),
        )

        self._analyzer().analyze_next_burst()

        self.assertEqual(Memory.objects.get(kind=Memory.Kind.FACT).about, self.kid)
        message.refresh_from_db()
        self.assertIsNotNone(message.analyzed_at)
        # What was not done is said, so a plan is never lost without a word.
        self.assertIn(
            (CHAT, "Не получилось записать: отмена плана. Попробую ещё раз после обновления.", 3), self.messenger.sent
        )

    def test_a_refused_plan_is_read_again_after_each_start_until_it_is_saved(self) -> None:
        message = self._message(5, "в среду у Саши день шапок, напомни утром накануне")

        def hat_day(remind_before: list[int]) -> SaveEvent:
            return SaveEvent(
                type="save_event",
                message_id=5,
                event_id=None,
                title="День шапок",
                day=date(2026, 12, 16),
                at=None,
                repeat=None,
                people=[self.kid.pk],
                remind_before=remind_before,
            )

        refused = "Не получилось записать: план «День шапок» на 16.12. Попробую ещё раз после обновления."
        self._answer(hat_day([20000]))
        self._analyzer().analyze_next_burst()
        self.assertEqual(self.messenger.sent, [(CHAT, refused, 5)])

        # Refused again after a start: said once already, so the chat stays quiet.
        self.assertEqual(self._analyzer().queue_not_done(), 1)
        self._analyzer().analyze_next_burst()
        self.assertEqual(self.messenger.sent, [(CHAT, refused, 5)])
        self.assertIn("(tried before) [message 5,", self.model.requests[-1].user)

        self.assertEqual(self._analyzer().queue_not_done(), 1)
        self._answer(hat_day([960]))
        first_reads = self._analyzer().analyze_next_burst()

        self.assertEqual(first_reads, [])  # Old news: no joke about it.
        self.assertTrue(Event.objects.filter(title="День шапок").exists())
        self.assertEqual(self.messenger.sent[-1], (CHAT, "Теперь получилось записать: план «День шапок» на 16.12.", 5))
        message.refresh_from_db()
        self.assertIsNone(message.not_done_at)
        self.assertEqual(self._analyzer().queue_not_done(), 0)

    def test_a_message_read_again_is_not_mixed_with_new_ones(self) -> None:
        old = self._message(5, "в среду день шапок", age=timedelta(days=2))
        ChatMessage.objects.filter(pk=old.pk).update(not_done_at=NOW - timedelta(days=2))
        self._message(9, "в 5")

        self.assertEqual(self._analyzer().analyze_next_burst(), [])
        self.assertNotIn("в 5", self.model.requests[0].user)

        self.assertEqual([m.message_id for m in self._analyzer().analyze_next_burst()], [9])

    def test_messages_read_again_see_what_was_said_between_them(self) -> None:
        # Prod 2026-12-12: without the bot's question between them, "напоминай про такие" saved nothing.
        picture = self._message(23, "а теперь видишь?", age=timedelta(minutes=30))
        between = self._message(25, "Дни духа: 16, 17 и 18 декабря. За сколько напоминать?", age=timedelta(minutes=29))
        answer = self._message(26, "напоминай про такие вещи накануне и в сам день", age=timedelta(minutes=28))
        ChatMessage.objects.filter(pk=between.pk).update(analyzed_at=NOW)
        ChatMessage.objects.filter(pk__in=[picture.pk, answer.pk]).update(not_done_at=NOW)

        self._analyzer().analyze_next_burst()

        self.assertIn("За сколько напоминать?", self.model.requests[0].user)

    def test_a_new_rule_replaces_the_one_it_contradicts_and_says_so(self) -> None:
        old = Memory.objects.create(kind=Memory.Kind.RULE, text="Напоминай в 8:00")
        self._message(4, "бот, по выходным напоминай не раньше 10")
        self._answer(
            Remember(
                type="remember",
                topic="семья",
                message_id=4,
                kind="rule",
                text="По выходным напоминай не раньше 10:00",
                about=None,
                day=None,
                replaces_memory_id=old.pk,
            )
        )

        self._analyzer().analyze_next_burst()

        rule = Memory.objects.get(kind=Memory.Kind.RULE)
        self.assertEqual(rule.said_by, self.kid)
        # The old rule is history, not gone: kept for export, out of every prompt.
        old.refresh_from_db()
        self.assertEqual((old.archived_at, old.replaced_by), (NOW, rule))
        self.assertEqual(
            self.messenger.sent,
            [(CHAT, "Заменил правило «Напоминай в 8:00» на: По выходным напоминай не раньше 10:00", 4)],
        )

    def test_the_family_moves_the_morning_brief_and_is_told_the_new_time(self) -> None:
        self._message(4, "бот, присылай сводку в 7:30")
        Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="09:00")
        self._answer(
            Remember(
                type="remember",
                topic="семья",
                message_id=4,
                kind="brief_time",
                text="7:30",
                about=None,
                day=None,
                replaces_memory_id=None,
            )
        )

        self._analyzer().analyze_next_burst()

        self.assertEqual(Memory.objects.get(kind=Memory.Kind.BRIEF_TIME).text, "07:30")
        self.assertEqual(self.messenger.sent, [(CHAT, "Сводка теперь приходит каждый день в 07:30", 4)])

    def test_removing_the_last_brief_item_says_the_brief_is_off(self) -> None:
        Memory.objects.filter(kind=Memory.Kind.BRIEF_ITEM).delete()
        item = Memory.objects.create(kind=Memory.Kind.BRIEF_ITEM, text="Погода")
        self._message(4, "бот, не присылай сводку")
        self._answer(Forget(type="forget", message_id=4, memory_id=item.pk))

        self._analyzer().analyze_next_burst()

        self.assertEqual(
            self.messenger.sent,
            [(CHAT, "Убрал из утренней сводки: Погода. Больше сводок не будет, пока не добавите что-нибудь.", 4)],
        )

    def _garlic_reminder(self) -> CreateReminder:
        return CreateReminder(
            type="create_reminder", message_id=7, text="купить чеснок", people=[self.kid.pk], day=NOW.date(), at="20:30"
        )

    def test_a_reminder_is_confirmed_in_the_bots_voice_with_the_time_it_saved(self) -> None:
        self._message(7, "бот, напомни мне через 30 минут купить чеснок")
        self._answer(self._garlic_reminder())
        self.voice.fail_with = None
        self.voice.answer = ConfirmationText(text="Саша, сегодня в 20:30 напомню про чеснок. Вампиры, держитесь.")

        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.reactions, [(CHAT, 7, "✍")])
        self.assertEqual(
            self.messenger.sent, [(CHAT, "Саша, сегодня в 20:30 напомню про чеснок. Вампиры, держитесь.", 7)]
        )
        self.assertIn("Напомню сегодня в 20:30: купить чеснок. Для: Саша", self.voice.requests[0].user)

    def test_a_voiced_confirmation_that_lost_the_time_goes_out_as_the_plain_facts(self) -> None:
        self._message(7, "бот, напомни мне через 30 минут купить чеснок")
        self._answer(self._garlic_reminder())
        self.voice.fail_with = None
        self.voice.answer = ConfirmationText(text="Саша, через полчасика напомню про чеснок.")

        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.sent, [(CHAT, "Напомню сегодня в 20:30: купить чеснок. Для: Саша", 7)])

    def test_a_voiced_confirmation_with_the_wrong_day_goes_out_as_the_plain_facts(self) -> None:
        self._message(7, "бот, напомни мне через 30 минут купить чеснок")
        self._answer(self._garlic_reminder())
        self.voice.fail_with = None
        self.voice.answer = ConfirmationText(text="Саша, завтра в 20:30 напомню про чеснок.")

        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.sent, [(CHAT, "Напомню сегодня в 20:30: купить чеснок. Для: Саша", 7)])

    def test_no_second_reply_when_the_answer_already_said_the_rule(self) -> None:
        self._message(4, "бот, запоминай сразу ссылки и где лежат доступы")
        ChatMessage.objects.record_bot_message(
            CHAT, 5, "Могу. Ссылки и доступы буду запоминать сразу.", NOW, reply_to=4
        )
        self._answer(
            Remember(
                type="remember",
                topic="семья",
                message_id=4,
                kind="rule",
                text="Сразу запоминать ссылки и где лежат доступы",
                about=None,
                day=None,
                replaces_memory_id=None,
            )
        )
        self.voice.fail_with = None
        self.voice.answer = ConfirmationText(text=None)

        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.reactions, [(CHAT, 4, "✍")])
        self.assertEqual(self.messenger.sent, [])
        self.assertIn("Могу. Ссылки и доступы буду запоминать сразу.", self.voice.requests[0].user)

    def test_a_reminder_is_still_confirmed_when_the_answer_did_not_say_its_time(self) -> None:
        self._message(7, "бот, напомни мне через 30 минут купить чеснок")
        ChatMessage.objects.record_bot_message(CHAT, 8, "Напомню, не переживай.", NOW, reply_to=7)
        self._answer(self._garlic_reminder())
        self.voice.fail_with = None
        self.voice.answer = ConfirmationText(text=None)

        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.sent, [(CHAT, "Напомню сегодня в 20:30: купить чеснок. Для: Саша", 7)])

    def test_rules_are_listed_once_whether_or_not_the_assistant_answered(self) -> None:
        Memory.objects.create(kind=Memory.Kind.RULE, text="Не писать после 22:00")
        answered = self._message(5, "@bot какие у нас правила?", age=timedelta(minutes=4))
        answered.answered_at = NOW - timedelta(minutes=4)
        answered.save(update_fields=("answered_at",))
        # The assistant had no budget for this one, so the burst must still answer it.
        self._message(6, "@bot а правила?")
        self._answer(ListRules(type="list_rules", message_id=5), ListRules(type="list_rules", message_id=6))

        self._analyzer().analyze_next_burst()

        self.assertEqual(self.messenger.sent, [(CHAT, "Правила:\n1. Не писать после 22:00", 6)])

    def test_a_forgotten_memory_is_kept_as_history_and_leaves_every_prompt(self) -> None:
        fact = Memory.objects.create(kind=Memory.Kind.FACT, text="Размер обуви у Саши 37")
        self._message(4, "забудь размер обуви")
        self._answer(Forget(type="forget", message_id=4, memory_id=fact.pk))
        self._analyzer().analyze_next_burst()

        self._message(5, "что ты помнишь?")
        self._analyzer().analyze_next_burst()

        self.assertTrue(Memory.history.filter(pk=fact.pk, archived_at=NOW).exists())
        self.assertNotIn("обуви у Саши 37", self.model.requests[1].user)

    def test_a_topic_written_differently_is_the_same_topic(self) -> None:
        self._message(4, "бот, за интернет платим Rogers")
        self._answer(
            Remember(
                type="remember",
                topic=" Счета ",
                message_id=4,
                kind="fact",
                text="Интернет: Rogers",
                about=None,
                day=None,
                replaces_memory_id=None,
            )
        )
        topics_before = Topic.objects.count()

        self._analyzer().analyze_next_burst()

        self.assertEqual(Memory.objects.get(text="Интернет: Rogers").topic.name, "счета")
        self.assertEqual(Topic.objects.count(), topics_before)

    def test_a_memory_keeps_the_familys_own_words_and_shows_them_to_the_ai(self) -> None:
        self._message(4, "А тут за газ https://enbridgegas.com/login/")
        self._answer(
            Remember(
                type="remember",
                topic="семья",
                message_id=4,
                kind="fact",
                text="Газ оплачиваем через Enbridge Gas",
                about=None,
                day=None,
                replaces_memory_id=None,
            )
        )
        self._analyzer().analyze_next_burst()

        self._message(5, "а где платим за газ?")
        self._analyzer().analyze_next_burst()

        self.assertIn("https://enbridgegas.com/login/", self.model.requests[1].user)

    def test_forgetting_a_birthday_also_stops_its_yearly_event(self) -> None:
        self._message(6, "у Саши день рождения 3 марта")
        self._answer(
            Remember(
                type="remember",
                topic="семья",
                message_id=6,
                kind="date",
                text="День рождения Саши",
                about=self.kid.pk,
                day=date(2027, 3, 3),
                replaces_memory_id=None,
            )
        )
        self._analyzer().analyze_next_burst()
        self.assertEqual(Event.objects.get().recurrence, "FREQ=YEARLY")

        self._message(7, "забудь про день рождения")
        self._answer(Forget(type="forget", message_id=7, memory_id=Memory.objects.get(kind=Memory.Kind.DATE).pk))
        self._analyzer().analyze_next_burst()

        self.assertFalse(Event.objects.filter(status=Event.Status.ACTIVE).exists())
        self.assertFalse(Reminder.objects.filter(status=Reminder.Status.PENDING).exists())

    def test_a_burst_that_keeps_failing_is_given_up_after_three_tries(self) -> None:
        self._message(5, "...")
        self.model.fail_with = InvalidOutput("cut off", USAGE, "claude-haiku-5-5")

        for _ in range(ChatMessage.MAX_ANALYSIS_ATTEMPTS):
            self.assertEqual(self._analyzer().analyze_next_burst(), [])

        self._analyzer().analyze_next_burst()
        self.assertEqual(self.model.calls, ChatMessage.MAX_ANALYSIS_ATTEMPTS)
