from django.forms import modelform_factory
from django.test import TestCase
from django.utils import timezone

from family_bot.models import Memory


class MemoryHistoryTests(TestCase):
    def test_a_wrong_forget_can_be_undone_in_the_admin_even_when_its_replacement_is_archived(self) -> None:
        newer = Memory.objects.create(kind=Memory.Kind.FACT, text="размер 37", archived_at=timezone.now())
        older = Memory.objects.create(
            kind=Memory.Kind.FACT, text="размер 36", archived_at=timezone.now(), replaced_by=newer
        )
        form_class = modelform_factory(Memory, fields=("kind", "text", "replaced_by", "archived_at"))

        form = form_class(
            {"kind": "fact", "text": "размер 36", "replaced_by": newer.pk, "archived_at": ""}, instance=older
        )

        self.assertTrue(form.is_valid(), form.errors)
