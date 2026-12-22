"""Carry the former switch over: trusting `amr` becomes the mode provider_amr."""

from django.db import migrations


def forwards(apps, schema_editor):
    OIDCConfig = apps.get_model("settings_manager", "OIDCConfig")
    OIDCConfig.objects.filter(trust_provider_mfa=True).update(mfa_mode="provider_amr")


def backwards(apps, schema_editor):
    OIDCConfig = apps.get_model("settings_manager", "OIDCConfig")
    # The old code knows no acr levels; such configurations return to local MFA.
    OIDCConfig.objects.filter(mfa_mode="provider_amr").update(trust_provider_mfa=True)


class Migration(migrations.Migration):
    dependencies = [
        ("settings_manager", "0014_mfa_mode_and_security_times"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
