from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from family_bot.config import BotConfig

SECRETS = {"TELEGRAM_BOT_TOKEN": "t", "ANTHROPIC_API_KEY": "k", "FAMILY_CHAT_ID": "-1001"}


class BotConfigTests(SimpleTestCase):
    @override_settings(**{**SECRETS, "TELEGRAM_BOT_TOKEN": "", "FAMILY_CHAT_ID": "abc"})
    def test_a_bad_deploy_names_every_problem(self) -> None:
        with self.assertRaisesMessage(ImproperlyConfigured, "TELEGRAM_BOT_TOKEN is not set") as context:
            BotConfig.from_settings()
        self.assertIn("FAMILY_CHAT_ID must be a number", str(context.exception))
