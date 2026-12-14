from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps


def _rename_task(apps: StateApps, old: str, new: str) -> None:
    # The monthly budget sums spend by task, so the month's picture reads keep counting.
    apps.get_model("family_bot", "AIUsage").objects.filter(task=old).update(task=new)


def forwards(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    _rename_task(apps, "read_image", "read_file")


def backwards(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    _rename_task(apps, "read_file", "read_image")


class Migration(migrations.Migration):
    """The bot reads PDFs as well as pictures, so the picture fields and task become "file"."""

    dependencies = [
        ("family_bot", "0019_history_rules"),
    ]

    operations = [
        migrations.RenameField(model_name="chatmessage", old_name="image_file_id", new_name="file_id"),
        migrations.RenameField(model_name="chatmessage", old_name="image_text", new_name="file_text"),
        migrations.RenameField(model_name="memory", old_name="source_image_text", new_name="source_file_text"),
        migrations.AlterField(
            model_name="chatmessage",
            name="file_text",
            field=models.TextField(blank=True, help_text="Empty with a file id: the file could not be read."),
        ),
        migrations.AlterField(
            model_name="chatmessage",
            name="text",
            field=models.TextField(blank=True, help_text="Empty for a file with no caption."),
        ),
        migrations.AlterField(
            model_name="aiusage",
            name="task",
            field=models.CharField(
                choices=[
                    ("analyze_burst", "Analyze Burst"),
                    ("answer_question", "Answer Question"),
                    ("joke", "Joke"),
                    ("write_reminder", "Write Reminder"),
                    ("confirm", "Confirm"),
                    ("read_file", "Read File"),
                    ("write_brief", "Write Brief"),
                    ("eval", "Eval"),
                ],
                max_length=32,
            ),
        ),
        migrations.RunPython(forwards, backwards),
    ]
