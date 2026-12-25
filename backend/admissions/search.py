"""Search provider for admission applications."""

from admissions.api.viewsets.applications import ApplicationViewSet
from search.formats import day, joined
from search.providers import SearchField, SearchProvider, action, register


@register
class ApplicationSearch(SearchProvider):
    kind = "application"
    module = "admissions"
    label = "Aufnahmeanträge"
    icon = "pi pi-inbox"
    viewset = ApplicationViewSet
    # The answers hold birthdays, contact and health data and are left out on purpose.
    fields = (SearchField("applicant_name", title=True, person=True),)

    def ordering(self):
        return ["-submitted_at"]

    def with_related(self, queryset):
        return queryset.select_related("form_version")

    def title(self, application):
        return application.applicant_name

    def subtitle(self, application, access):
        return joined(application.get_status_display(), f"eingegangen am {day(application.submitted_at)}")

    def target(self, application):
        return f"/aufnahme/antraege/{application.pk}"

    def facts(self, application, access):
        return [
            ("Status", application.get_status_display()),
            ("Eingegangen am", day(application.submitted_at)),
            ("Formular", application.form_version.title),
        ]

    def actions(self, application, access):
        if not application.member_id or not access.visible_ids("member", [application.member_id]):
            return []
        return [action("member", "Mitglied öffnen", "pi pi-user", to=f"/members/{application.member_id}")]
