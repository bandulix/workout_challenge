from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("competition", "0014_ski_photo_cards"),
    ]

    operations = [
        migrations.AddField(
            model_name="skiphotocard",
            name="edit_state",
            field=models.CharField(default="kept", max_length=8),
        ),
    ]
