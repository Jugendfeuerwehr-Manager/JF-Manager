"""Nur Entwicklung: SSO in JF-Manager einrichten ("manage.py shell -c").

JF_SSO_PROVIDER ist "keycloak" oder "authentik". JF_SSO_MODE ist "local" (JF-Manager
prüft den zweiten Faktor) oder "provider" (der Identity Provider prüft ihn).
JF_SSO_ISSUER, JF_SSO_CLIENT_ID und JF_SSO_CLIENT_SECRET ersetzen die festen Werte.
"""

import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import call_command

from departments.models import Department
from settings_manager.models import (
    OIDCAcrMapping,
    OIDCConfig,
    OIDCGroupMapping,
    SecurityPolicy,
)

ISSUERS = {
    "keycloak": ("Keycloak", "https://keycloak.localhost/realms/jf-dev"),
    "authentik": ("authentik", "https://authentik.localhost/application/o/jf-manager/"),
}
MAPPINGS = {
    "jf-wache1": ("wache-1", "supervisor"),
    "jf-wache2": ("wache-2", "inventory_manager"),
    "jf-jugendwart": ("wache-1", "department_youth_director"),
}

if settings.FRONTEND_URL != "https://jf.localhost":
    raise SystemExit("Nur für die lokale Umgebung dev/sso.")

call_command("seed_role_templates", verbosity=0)
name, issuer = ISSUERS[os.environ["JF_SSO_PROVIDER"]]
config = OIDCConfig.get_or_create_default()
config.enabled = True
config.provider_name = name
config.issuer_url = os.environ.get("JF_SSO_ISSUER", issuer)
config.client_id = os.environ.get("JF_SSO_CLIENT_ID", "jf-manager")
config.client_secret = os.environ.get("JF_SSO_CLIENT_SECRET", "nur-dev-client-secret")
config.scope = "openid email profile"
config.groups_claim = "groups"
config.admin_group = "jf-admin"
delegated = os.environ.get("JF_SSO_MODE") == "provider"
provider_mode = "provider_acr" if os.environ["JF_SSO_PROVIDER"] == "keycloak" else "provider_amr"
config.mfa_mode = provider_mode if delegated else "local"
config.step_up_acr = "aal2" if config.mfa_mode == "provider_acr" else ""
config.save()
for value in ("aal1", "aal2"):
    OIDCAcrMapping.objects.update_or_create(oidc_config=config, acr_value=value, defaults={"level": value})
SecurityPolicy.objects.all().delete()
# Jeder Lauf beginnt mit der ersten Anmeldung. Ein neu importierter Realm vergibt
# außerdem neue Kennungen, zu denen die alten Konten nicht mehr passen.
get_user_model().objects.filter(auth_source="oidc").delete()
# Drosselung und zwischengespeicherte Angaben des vorigen Laufs.
cache.clear()

for claim, (code, role) in MAPPINGS.items():
    department, _ = Department.objects.get_or_create(
        code=code, defaults={"name": code.replace("-", " ").title()}
    )
    mapping, _ = OIDCGroupMapping.objects.get_or_create(
        oidc_config=config,
        group_claim_value=claim,
        defaults={"department": department, "revoke_on_mismatch": True},
    )
    mapping.auth_groups.set([Group.objects.get(role_template__key=role)])
print("JF_SEED_OK")
