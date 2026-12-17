from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from family_bot.config import BotConfig

SECRETS = {"TELEGRAM_BOT_TOKEN": "t", "ANTHROPIC_API_KEY": "k", "OPENAI_API_KEY": "o", "FAMILY_CHAT_ID": "-1001"}


class BotConfigTests(SimpleTestCase):
    @override_settings(
        **{**SECRETS, "TELEGRAM_BOT_TOKEN": "", "OPENAI_API_KEY": "", "FAMILY_CHAT_ID": "abc"},
        FAMILY_TIMEZONE="Mars/Base",
        AI_ROUTES={
            "analyze_burst": {"model": "claude-haiku-5-5"},
            "joke": {"model": "claude-opus-5-5", "effort": "medium", "budget_usd": "NaN"},
            "transcribe": {"model": "claude-haiku-5-5", "budget_usd": "1"},
        },
        FAMILY_BOT_JOKES={"max_per_day": 1},
        FAMILY_BOT_CALL_NAMES=["эй бот"],
        SPACES_SECRET_ACCESS_KEY="",
    )
    def test_a_bad_deploy_names_every_problem(self) -> None:
        with self.assertRaises(ImproperlyConfigured) as context:
            BotConfig.from_settings()
        for problem in (
            "TELEGRAM_BOT_TOKEN is not set",
            "OPENAI_API_KEY is not set",
            "FAMILY_CHAT_ID must be a number",
            "FAMILY_TIMEZONE 'Mars/Base'",
            "AI_ROUTES[joke].budget_usd must be a number",
            "AI_ROUTES[analyze_burst] needs a model, an effort and a budget_usd",
            "FAMILY_BOT_JOKES needs exactly",
            "no route for answer_question",
            "FAMILY_BOT_CALL_NAMES must be a list of single words",
            "AI_ROUTES[transcribe] needs a speech model, and claude-haiku-5-5 is not one",
            "SPACES_SECRET_ACCESS_KEY is not set",
        ):
            self.assertIn(problem, str(context.exception))

    @override_settings(**SECRETS, FAMILY_BOT_PRIVATE_CHAT_ONLY=True)
    def test_a_local_run_never_talks_in_a_group(self) -> None:
        with self.assertRaisesMessage(ImproperlyConfigured, "FAMILY_CHAT_ID is a group"):
            BotConfig.from_settings()
