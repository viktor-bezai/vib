import csv
import io
import json

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from family_bot.models import Memory, Topic


class ExportTests(TestCase):
    def setUp(self) -> None:
        self.bills = Topic.objects.get(name="счета")
        old = Memory.objects.create(
            kind=Memory.Kind.FACT,
            topic=self.bills,
            text="Газ через Enbridge",
            source_text="А тут за газ https://enbridgegas.com/login/",
            archived_at=timezone.now(),
        )
        self.new = Memory.objects.create(kind=Memory.Kind.FACT, topic=self.bills, text="Газ: enbridgegas.com/login")
        old.replaced_by = self.new
        old.save()
        Memory.objects.create(kind=Memory.Kind.FACT, topic=Topic.objects.get(name="машина"), text="Шины зимние")

    def _run(self, *args: str) -> str:
        out = io.StringIO()
        call_command("export_family_data", *args, stdout=out)
        return out.getvalue()

    def test_the_export_keeps_history_and_the_familys_own_words(self) -> None:
        memories = json.loads(self._run("--topic", "счета"))["memories"]

        self.assertEqual([m["text"] for m in memories], ["Газ через Enbridge", "Газ: enbridgegas.com/login"])
        self.assertEqual(memories[0]["own_words"], "А тут за газ https://enbridgegas.com/login/")
        self.assertEqual(memories[0]["replaced_by_id"], self.new.pk)

    def test_one_table_as_csv_opens_in_a_spreadsheet(self) -> None:
        rows = list(csv.DictReader(io.StringIO(self._run("--format", "csv", "--table", "memories"))))

        self.assertEqual({row["topic"] for row in rows if row["kind"] == "fact"}, {"счета", "машина"})
