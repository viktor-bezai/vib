from django.test import TestCase

from family_bot.evals.cases import ANALYZER_CASES
from family_bot.evals.runner import NotTheEvalDatabase, run_case
from family_bot.models import FamilyMember
from family_bot.tests.fakes import FakeTextModel


class EvalGuardTests(TestCase):
    """An eval case wipes the family tables, so outside the eval database it must refuse before deleting."""

    def test_a_case_never_wipes_another_database(self) -> None:
        FamilyMember.objects.create(telegram_username="dad", display_name="Папа")

        with self.assertRaises(NotTheEvalDatabase):
            run_case("analyzer", ANALYZER_CASES[0], router=FakeTextModel(None, None))

        self.assertTrue(FamilyMember.objects.filter(telegram_username="dad").exists())
