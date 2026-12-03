import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("competition", "0017_disable_removed_schedules"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrownFeedPost",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("resort_day", models.DateField()),
                ("style", models.CharField(blank=True, default="", max_length=24)),
                ("message_id", models.PositiveIntegerField(blank=True, null=True)),
                ("campaign", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="crown_posts", to="competition.skiweekcampaign")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("campaign", "resort_day"), name="one_crown_post_per_day"),
                ],
            },
        ),
    ]
