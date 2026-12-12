from datetime import UTC, datetime
from decimal import Decimal

from django.test import TestCase

from pydantic import BaseModel

from family_bot.ai.ports import BudgetExceeded, InvalidOutput, StructuredRequest, Task, TokenUsage
from family_bot.ai.router import ModelRouter
from family_bot.models import AIUsage
from family_bot.tests.fakes import FakeTextModel

NOW = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)


class Answer(BaseModel):
    text: str


REQUEST = StructuredRequest(system="s", user="u", schema=Answer, max_tokens=100)


def _record(cost: str, created_at: datetime, task: Task = Task.ANALYZE_BURST) -> None:
    usage = AIUsage.objects.create(
        task=task, model_id="claude-haiku-5-5", input_tokens=1, output_tokens=1, cost_usd=Decimal(cost)
    )
    AIUsage.objects.filter(pk=usage.pk).update(created_at=created_at)


class ModelRouterTests(TestCase):
    def setUp(self) -> None:
        self.model = FakeTextModel(Answer(text="ok"), TokenUsage(input_tokens=2_000_000, output_tokens=1_000_000))
        self.router = ModelRouter(
            {Task.ANALYZE_BURST: self.model}, {Task.ANALYZE_BURST: Decimal("3")}, clock=lambda: NOW
        )

    def test_records_the_cost_of_each_call(self) -> None:
        result = self.router.generate_structured(Task.ANALYZE_BURST, REQUEST)

        self.assertEqual(result.value, Answer(text="ok"))
        # 2M input x $0.10 + 1M output x $0.50, the Haiku 5.5 prices.
        self.assertEqual(AIUsage.objects.get().cost_usd, Decimal("0.70"))

    def test_over_budget_makes_no_call(self) -> None:
        _record("3.00", NOW)

        with self.assertRaises(BudgetExceeded):
            self.router.generate_structured(Task.ANALYZE_BURST, REQUEST)
        self.assertEqual(self.model.calls, 0)

    def test_last_months_spend_does_not_count(self) -> None:
        _record("3.00", datetime(2026, 11, 30, 23, 59, tzinfo=UTC))

        self.router.generate_structured(Task.ANALYZE_BURST, REQUEST)

        self.assertEqual(self.model.calls, 1)

    def test_jokes_spending_their_budget_never_stop_plan_saving(self) -> None:
        _record("7.00", NOW, task=Task.JOKE)

        self.router.generate_structured(Task.ANALYZE_BURST, REQUEST)

        self.assertEqual(self.model.calls, 1)

    def test_eval_runs_spend_their_own_budget_never_the_bots(self) -> None:
        evals = ModelRouter(
            {Task.ANALYZE_BURST: self.model}, {Task.EVAL: Decimal("5")}, clock=lambda: NOW, bill_as=Task.EVAL
        )
        _record("3.00", NOW)  # The analyzer's own budget is used up.

        evals.generate_structured(Task.ANALYZE_BURST, REQUEST)
        _record("5.00", NOW, task=Task.EVAL)

        self.assertEqual(AIUsage.objects.filter(task=Task.EVAL).count(), 2)
        with self.assertRaises(BudgetExceeded):
            evals.generate_structured(Task.ANALYZE_BURST, REQUEST)
        self.assertEqual(AIUsage.objects.filter(task=Task.ANALYZE_BURST).count(), 1)

    def test_a_billed_failure_counts_toward_the_budget(self) -> None:
        refused = InvalidOutput("refusal", TokenUsage(input_tokens=1_000_000, output_tokens=0), "claude-haiku-5-5")
        self.model.fail_with = refused

        with self.assertRaises(InvalidOutput):
            self.router.generate_structured(Task.ANALYZE_BURST, REQUEST)
        self.assertEqual(AIUsage.objects.get().cost_usd, Decimal("0.10"))
