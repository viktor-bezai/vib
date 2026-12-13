from django.db import migrations


def copy_own_words(apps, schema_editor) -> None:
    """Saves the words of memories whose message is still kept (7 days), before the cleanup deletes it."""
    Memory = apps.get_model("family_bot", "Memory")
    for memory in Memory.objects.filter(source_message__isnull=False).select_related("source_message"):
        memory.source_text = memory.source_message.text
        memory.source_image_text = memory.source_message.image_text
        memory.save(update_fields=("source_text", "source_image_text"))


class Migration(migrations.Migration):
    dependencies = [
        ("family_bot", "0014_memory_history"),
    ]

    operations = [
        migrations.RunPython(copy_own_words, migrations.RunPython.noop),
    ]
