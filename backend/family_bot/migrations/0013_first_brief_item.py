from django.db import migrations

# Only a start: the family adds, changes and removes items in the chat (docs/PLAN.md 1.2).
FIRST_ITEM = "Планы на сегодня, дни рождения тоже"


def add_first_item(apps, schema_editor) -> None:
    Memory = apps.get_model("family_bot", "Memory")
    if not Memory.objects.filter(kind="brief_item").exists():
        Memory.objects.create(kind="brief_item", text=FIRST_ITEM)


def rename_digests(apps, schema_editor) -> None:
    """The old name of the brief's reminder kind. None were ever booked; this keeps any stray row sendable."""
    apps.get_model("family_bot", "Reminder").objects.filter(kind="digest").update(kind="brief")


def remove_first_item(apps, schema_editor) -> None:
    apps.get_model("family_bot", "Memory").objects.filter(kind="brief_item", text=FIRST_ITEM).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("family_bot", "0012_morning_brief"),
    ]

    operations = [
        migrations.RunPython(add_first_item, remove_first_item),
        migrations.RunPython(rename_digests, migrations.RunPython.noop),
    ]
