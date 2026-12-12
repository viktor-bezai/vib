import logging
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from family_bot.ai.catalog import CATALOG
from family_bot.ai.factory import build_eval_router
from family_bot.ai.ports import BudgetExceeded
from family_bot.config import BotConfig
from family_bot.evals.cases import ALL_SUITES
from family_bot.evals.runner import CaseResult, run_case

_EVAL_DB_SUFFIX = "_evals"


class Command(BaseCommand):
    help = (
        "Runs the eval cases against the real AI, in a database of their own, and grades them. Costs money: "
        "billed to FAMILY_BOT_EVAL_BUDGET_USD, never to the bot's budgets. Run it when a prompt or model changes."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument("--model", choices=sorted(CATALOG), help="Run every task on this model instead.")
        parser.add_argument("--effort", choices=["low", "medium", "high"], help="Run every task at this effort.")
        parser.add_argument("--only", choices=list(ALL_SUITES), action="append", help="One suite; may repeat.")
        parser.add_argument("--case", help="Only cases whose name contains this text.")

    def handle(self, *args, **options) -> None:
        config = BotConfig.from_settings()
        self._use_eval_database()
        # The services log every call; the report below says what matters.
        logging.getLogger("family_bot").setLevel(logging.WARNING)
        router = build_eval_router(config, options["model"], options["effort"])
        model = options["model"] or "each task on its own route (AI_ROUTES)"
        self.stdout.write(f"Model: {model}, effort: {options['effort'] or 'as routed'}\n")

        results: list[CaseResult] = []
        for suite in options["only"] or ALL_SUITES:
            for case in ALL_SUITES[suite]:
                if options["case"] and options["case"] not in case.name:
                    continue
                try:
                    result = run_case(suite, case, router)
                except BudgetExceeded as error:
                    raise CommandError(f"Stopped: {error}. Raise FAMILY_BOT_EVAL_BUDGET_USD to run more.") from None
                results.append(result)
                self._show(result)
        self._summary(results)

    def _use_eval_database(self) -> None:
        # Its own database, kept between runs: each case wipes the family tables, and the month's eval spend
        # must survive for the budget. The dev and prod data are never touched.
        settings_dict = connection.settings_dict
        settings_dict.setdefault("TEST", {})["NAME"] = settings_dict["NAME"] + _EVAL_DB_SUFFIX
        connection.creation.create_test_db(verbosity=0, autoclobber=True, serialize=False, keepdb=True)
        if not connection.settings_dict["NAME"].endswith(_EVAL_DB_SUFFIX):
            raise CommandError("Not on the eval database; refusing to wipe anything.")

    def _show(self, result: CaseResult) -> None:
        mark = self.style.SUCCESS("PASS") if result.passed else self.style.ERROR("FAIL")
        self.stdout.write(f"{mark} {result.suite}: {result.name}  (${result.cost_usd:.4f})")
        for problem in result.problems:
            self.stdout.write(f"       - {problem}")
        if result.suite != "analyzer":
            for text in result.output:
                self.stdout.write(f"       > {text}")

    def _summary(self, results: list[CaseResult]) -> None:
        self.stdout.write("")
        for suite in dict.fromkeys(result.suite for result in results):
            mine = [result for result in results if result.suite == suite]
            passed = sum(result.passed for result in mine)
            cost = sum((result.cost_usd for result in mine), Decimal(0))
            self.stdout.write(f"{suite}: {passed}/{len(mine)} passed, ${cost:.4f}")
