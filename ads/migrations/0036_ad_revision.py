from django.db import migrations, models
import cloudinary.models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("ads", "0035_ad_commercial_lifecycle")]
    operations = [
        migrations.CreateModel(name="AdRevision", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("data", models.JSONField(default=dict)),
            ("image", cloudinary.models.CloudinaryField("revision_image", null=True, blank=True)),
            ("gallery_order", models.JSONField(default=list)),
            ("gallery_delete", models.JSONField(default=list)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("status", models.CharField(max_length=10, choices=[("pending", "در انتظار بررسی"), ("approved", "تأیید"), ("rejected", "رد")], default="pending")),
            ("ad", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="revisions", to="ads.ad")),
        ]),
        migrations.CreateModel(name="AdRevisionImage", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("image", cloudinary.models.CloudinaryField("revision_gallery")),
            ("revision", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="uploads", to="ads.adrevision")),
        ]),
    ]
