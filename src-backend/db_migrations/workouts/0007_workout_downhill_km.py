from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("workouts", "0006_workout_elevation_m_workout_runs"),
    ]

    operations = [
        migrations.AddField(
            model_name="workout",
            name="downhill_km",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                help_text="Downhill kilometres for a ski sport. Session total stays on distance.",
                max_digits=7,
                null=True,
            ),
        ),
    ]
