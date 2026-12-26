"""Every mail keeps readable colours after the sanitizer and shares one frame."""

import re
from html.parser import HTMLParser
from types import SimpleNamespace

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry

from jf_manager_backend.branding import contrast, text_color_on
from notifications.email_catalog import CATALOG
from notifications.emails import render
from orders.notifications.template_service import TemplateRenderer

VOID = {"br", "hr", "img"}


class ColorAudit(HTMLParser):
    """Collects the lowest text contrast, following inherited colour and background."""

    def __init__(self):
        super().__init__()
        self.stack = [("root", "#000000", "#ffffff")]
        self.worst = (99, "")

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        _, color, background = self.stack[-1]
        style = dict(attrs).get("style") or ""
        for name, value in re.findall(r"([\w-]+)\s*:\s*(#[0-9a-fA-F]{6})", style):
            if name == "color":
                color = value
            if name in ("background", "background-color"):
                background = value
        self.stack.append((tag, color, background))

    def handle_endtag(self, tag):
        if tag not in VOID:
            assert self.stack.pop()[0] == tag

    def handle_data(self, data):
        if data.strip():
            _, color, background = self.stack[-1]
            self.worst = min(self.worst, (contrast(color, background), data.strip()))


def order_context():
    member = SimpleNamespace(get_full_name=lambda: "Mia Becker")
    item = SimpleNamespace(name="T-Shirt")
    user = SimpleNamespace(get_full_name=lambda: "Alex Sommer", first_name="Alex", username="alex")
    status = SimpleNamespace(name="Bestellt")
    order = SimpleNamespace(pk=42, order_date=timezone.now(), ordered_by=user, notes="Eilig", member=member)
    row = SimpleNamespace(item=item, size="M", quantity=2, status=status, notes="Mit Logo", order=order)
    order.items = SimpleNamespace(all=[row])
    entry = {
        "item_name": "T-Shirt",
        "category": "Kleidung",
        "sizes": {"M": 2},
        "total_quantity": 2,
        "statuses": ["Neu"],
    }
    return {
        "order": order,
        "member": member,
        "order_item": row,
        "items": [row],
        "pending_items": [row],
        "old_status": status,
        "new_status": SimpleNamespace(name="Geliefert"),
        "updated_by": user,
        "order_url": "https://example.invalid/orders/42",
        "orders": [order],
        "total_items": 2,
        "shopping_list": [entry],
        "grouped_items": {"Kleidung": [{"item": item, "order_items": [row], "total_quantity": 2}]},
        "group_by_category": True,
        "include_notes": True,
        "additional_notes": "Bitte prüfen",
        "user": user,
        "reset_url": "https://example.invalid/reset/abc",
        "auth_source_label": "OIDC / Single Sign-On",
        "provider_name": "Authentik",
        "issuer_url": "https://login.example.invalid",
    }


def all_mails():
    for kind, entry in CATALOG.items():
        yield kind, render(kind, entry["sample_data"])
    for kind in TemplateRenderer.DEFAULT_TEMPLATES:
        yield kind, TemplateRenderer.render_email_content(kind, order_context())


class MailDesignTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_every_mail_is_readable_and_shares_the_frame(self):
        for kind, (subject, html, text) in all_mails():
            with self.subTest(kind=kind):
                audit = ColorAudit()
                audit.feed(html)
                self.assertGreaterEqual(audit.worst[0], 4.5, audit.worst)
                self.assertIn("max-width:600px", html)
                self.assertIn("Diese E-Mail wurde automatisch von", html)
                self.assertNotRegex(html, r"\b(Ihr|Ihre|Ihrer|Sie)\b")
                self.assertNotIn("{", subject + html + text)

    def test_order_and_account_mails_keep_their_link_in_the_text_part(self):
        for kind, link in (("order_created", "/orders/42"), ("password_reset", "/reset/abc")):
            _subject, _html, text = TemplateRenderer.render_email_content(kind, order_context())
            self.assertIn(link, text)

    def test_organisation_name_and_colour_come_from_the_settings(self):
        preferences = global_preferences_registry.manager()
        preferences["general__title"] = "JF Musterstadt"
        preferences["general__brand_color"] = "#facc15"
        subject, html, _text = TemplateRenderer.render_email_content("password_reset", order_context())
        self.assertIn("JF Musterstadt", subject)
        self.assertIn("background-color:#facc15", html)
        self.assertIn("color:#111827", html)  # dark text on a yellow button


class TextColorTests(SimpleTestCase):
    def test_button_text_stays_readable_on_any_brand_colour(self):
        self.assertEqual(text_color_on("#b91c1c"), "#ffffff")
        self.assertEqual(text_color_on("#facc15"), "#111827")
