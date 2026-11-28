from django.db import migrations

from apps.subscriptions.plans_data import PLANS


def seed(apps, schema_editor):
    Plan = apps.get_model("subscriptions", "Plan")
    for p in PLANS:
        Plan.objects.update_or_create(code=p["code"], defaults=p)


class Migration(migrations.Migration):
    dependencies = [("subscriptions", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
