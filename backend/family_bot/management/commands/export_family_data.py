import csv
import json

from django.core.management.base import BaseCommand, CommandError

from family_bot.services.export import export_tables


class Command(BaseCommand):
    help = (
        "Writes the family's knowledge to stdout: members, topics, memories (archived ones too, with the family's "
        "own words), plans and reminders. JSON with every table, or CSV for one table."
    )

    def add_arguments(self, parser) -> None:
        parser.add_argument("--format", choices=("json", "csv"), default="json")
        parser.add_argument("--table", help="For CSV: members, topics, memories, events or reminders.")
        parser.add_argument("--topic", help="Only the memories of this topic.")

    def handle(self, *args, **options) -> None:
        tables = export_tables(topic=options["topic"])
        if options["format"] == "json":
            self.stdout.write(json.dumps(tables, ensure_ascii=False, indent=2))
            return
        rows = tables.get(options["table"] or "")
        if rows is None:
            raise CommandError(f"--table must be one of: {', '.join(tables)}")
        if rows:
            writer = csv.DictWriter(self.stdout, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
