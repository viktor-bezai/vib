from datetime import date
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.forms import modelform_factory
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from family_bot.actions.memory_history import archive_memory, erase_memory, restore_memory
from family_bot.domain.schedule import yearly_recurrence
from family_bot.models import Event, Memory


class MemoryHistoryTests(TestCase):
    def test_an_archived_memory_can_point_to_an_archived_replacement(self) -> None:
        # Django's own forms see archived memories, so a replace chain can be edited in the admin.
        newer = Memory.objects.create(kind=Memory.Kind.FACT, text="размер 37", archived_at=timezone.now())
        older = Memory.objects.create(
            kind=Memory.Kind.FACT, text="размер 36", archived_at=timezone.now(), replaced_by=newer
        )
        form_class = modelform_factory(Memory, fields=("kind", "text", "replaced_by", "archived_at"))

        form = form_class(
            {"kind": "fact", "text": "размер ровно 36", "replaced_by": newer.pk, "archived_at": older.archived_at},
            instance=older,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_restoring_a_forgotten_birthday_in_the_admin_brings_back_its_yearly_plan(self) -> None:
        birthday = Memory.objects.create(kind=Memory.Kind.DATE, text="День рождения Лизы", date=date(2015, 3, 3))
        event = Event.objects.create(
            chat_id=-1,
            title=birthday.text,
            starts_on=birthday.date,
            recurrence=yearly_recurrence(birthday.date),
            memory=birthday,
        )
        archive_memory(birthday, timezone.now())
        admin = get_user_model().objects.create_superuser(email="admin@example.com", password="x")
        self.client.force_login(admin)

        self.client.post(
            reverse("admin:family_bot_memory_changelist"),
            {"action": "restore", "_selected_action": [birthday.pk]},
        )

        birthday.refresh_from_db()
        event.refresh_from_db()
        self.assertIsNone(birthday.archived_at)
        self.assertEqual(event.status, Event.Status.ACTIVE)

    def test_restoring_a_replaced_rule_takes_its_replacement_out_of_use(self) -> None:
        old = Memory.objects.create(kind=Memory.Kind.RULE, text="Напоминай за час")
        new = Memory.objects.create(kind=Memory.Kind.RULE, text="Напоминай за 30 минут")
        archive_memory(old, timezone.now(), replaced_by=new)

        restore_memory(old, timezone.now(), ZoneInfo("America/Toronto"))

        self.assertEqual(list(Memory.objects.filter(kind=Memory.Kind.RULE)), [old])
        new.refresh_from_db()
        self.assertEqual(new.replaced_by, old)

    def test_restoring_the_first_of_a_replace_chain_takes_the_last_one_out_of_use(self) -> None:
        first = Memory.objects.create(kind=Memory.Kind.RULE, text="Напоминай за час")
        second = Memory.objects.create(kind=Memory.Kind.RULE, text="Напоминай за 30 минут")
        third = Memory.objects.create(kind=Memory.Kind.RULE, text="Напоминай за 10 минут")
        archive_memory(first, timezone.now(), replaced_by=second)
        archive_memory(second, timezone.now(), replaced_by=third)

        restore_memory(first, timezone.now(), ZoneInfo("America/Toronto"))

        self.assertEqual(list(Memory.objects.filter(kind=Memory.Kind.RULE)), [first])

    def test_erasing_a_memory_removes_every_older_version_with_its_words(self) -> None:
        first = Memory.objects.create(kind=Memory.Kind.FACT, text="Wi-Fi", source_text="wifi пароль 1234")
        second = Memory.objects.create(kind=Memory.Kind.FACT, text="Wi-Fi роутер в кладовке")
        archive_memory(first, timezone.now(), replaced_by=second)

        erase_memory(second)

        self.assertFalse(Memory.history.filter(source_text__contains="1234").exists())

    def test_the_database_keeps_one_brief_time_in_use(self) -> None:
        Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="07:30")

        with self.assertRaises(IntegrityError):
            Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="08:00")
