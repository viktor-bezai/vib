from django.db import migrations

# Only a start: the AI adds a topic when none of these fits.
FIRST_TOPICS = (
    "бот",
    "дом",
    "счета",
    "деньги",
    "машина",
    "здоровье",
    "школа",
    "работа",
    "еда",
    "покупки",
    "поездки",
    "праздники",
    "животные",
    "люди",
)
# The bot's own settings; other saved memories wait for a topic in the admin.
BOT_KINDS = ("rule", "brief_item", "brief_time")


def add_first_topics(apps, schema_editor) -> None:
    Topic = apps.get_model("family_bot", "Topic")
    Memory = apps.get_model("family_bot", "Memory")
    for name in FIRST_TOPICS:
        Topic.objects.get_or_create(name=name)
    Memory.history.filter(kind__in=BOT_KINDS, topic__isnull=True).update(topic=Topic.objects.get(name="бот"))


class Migration(migrations.Migration):
    dependencies = [
        ("family_bot", "0017_topics"),
    ]

    operations = [
        migrations.RunPython(add_first_topics, migrations.RunPython.noop),
    ]
