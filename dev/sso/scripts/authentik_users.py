"""Nur Entwicklung: Testkonten in authentik anlegen ("ak shell -c").

JF_USERS ist JSON: [{"username", "otp": bool, "groups": [...]}]. Vorhandene
Konten bleiben, außer sie beginnen mit "probe-" (Wegwerf-Konten der Messung).
"""

import json
import os

from authentik.core.models import Group, User
from authentik.stages.authenticator_totp.models import TOTPDevice
from authentik.stages.password.models import PasswordDevice
from django.db import transaction

with transaction.atomic():
    for entry in json.loads(os.environ["JF_USERS"]):
        name = entry["username"]
        if name.startswith("probe-"):
            User.objects.filter(username=name).delete()
        if User.objects.filter(username=name).exists():
            continue
        user = User.objects.create(
            username=name, name=f"Test {name}", email=f"{name}@example.org"
        )
        PasswordDevice.set_password(user, os.environ["JF_PASSWORD"])
        for group in entry.get("groups", []):
            user.groups.add(Group.objects.get_or_create(name=group)[0])
        if entry.get("otp"):
            TOTPDevice.objects.create(
                user=user,
                name="dev",
                key=os.environ["JF_OTP"].encode().hex(),
                confirmed=True,
            )
print("JF_USERS_OK")
