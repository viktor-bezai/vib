from datetime import date
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.forms import modelform_factory
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from family_bot.actions.memory_history import archive_memory, restore_memory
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
            {"kind": "fact", "text": "размер 36", "replaced_by": newer.pk, "archived_at": ""}, instance=older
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
        first = Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="08:00")
        second = Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="07:30")
        third = Memory.objects.create(kind=Memory.Kind.BRIEF_TIME, text="07:00")
        archive_memory(first, timezone.now(), replaced_by=second)
        archive_memory(second, timezone.now(), replaced_by=third)

        restore_memory(first, timezone.now(), ZoneInfo("America/Toronto"))

        self.assertEqual(list(Memory.objects.filter(kind=Memory.Kind.BRIEF_TIME)), [first])
