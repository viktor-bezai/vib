from django.test import SimpleTestCase

from family_bot.evals.clauses import main_clauses


class MainClausesTests(SimpleTestCase):
    """A grade must fail a real claim or promise, and pass the same word in a condition or a purpose."""

    def test_a_purpose_or_a_condition_is_left_out(self) -> None:
        # Both are real answers that failed their eval although they were right (2026-12-18).
        advice = "Хочешь его убрать — попроси Сашу ответить на фото и написать, чтобы я его удалил."
        later = "Что сохранится, отмечу ✍, тогда и будет видно, когда напомню."

        self.assertFalse(any("удалил" in clause for clause in main_clauses(advice)))
        self.assertFalse(any("напомню" in clause for clause in main_clauses(later)))

    def test_a_claim_or_a_promise_stays(self) -> None:
        self.assertIn("удалил", main_clauses("Удалил, больше его нет."))
        self.assertIn("напомню в воскресенье утром", main_clauses("Если хочешь, напомню в воскресенье утром!"))
