"""Nur Entwicklung: SSO in JF-Manager einrichten ("manage.py shell -c").

JF_SSO_PROVIDER ist "keycloak" oder "authentik", JF_SSO_TRUST_MFA "1" oder "0".
"""

import os

from departments.models import Department
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.management import call_command
from settings_manager.models import OIDCConfig, OIDCGroupMapping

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
config.issuer_url = issuer
config.client_id = "jf-manager"
config.client_secret = "nur-dev-client-secret"
config.scope = "openid email profile"
config.groups_claim = "groups"
config.admin_group = "jf-admin"
config.trust_provider_mfa = os.environ.get("JF_SSO_TRUST_MFA") == "1"
config.save()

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
