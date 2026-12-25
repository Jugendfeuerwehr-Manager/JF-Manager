"""Search providers for qualifications and special tasks."""

from qualifications.api.viewsets import QualificationViewSet, SpecialTaskViewSet
from search.formats import day, joined
from search.providers import SearchField, SearchProvider, action, register

# Everybody who sees the record sees whose it is. Not title fields: the member comes first.
PERSON_FIELDS = (
    SearchField("member__lastname", person=True),
    SearchField("member__name", person=True),
    SearchField("user__last_name", person=True),
    SearchField("user__first_name", person=True),
)


class PersonRecordSearch(SearchProvider):
    """Belongs to a member or to a staff account. Notes are left out on purpose."""

    module = "qualifications"
    department_path = "member__departments"
    member_tab = ""

    def narrow(self, queryset, access):
        # Records of the own account have no department. They open under "all departments"
        # only, which is not offered to accounts limited to their departments.
        return queryset if access.org_wide else queryset.filter(member__isnull=False)

    def with_related(self, queryset):
        return queryset.select_related("user").prefetch_related("member__departments")

    def department_ids(self, record):
        return [department.pk for department in record.member.departments.all()] if record.member else []

    def actions(self, record, access):
        if not record.member_id or not access.visible_ids("member", [record.member_id]):
            return []
        target = f"/members/{record.member_id}?tab={self.member_tab}"
        return [action("member", "Mitglied öffnen", "pi pi-user", to=target)]


@register
class QualificationSearch(PersonRecordSearch):
    kind = "qualification"
    label = "Qualifikationen"
    icon = "pi pi-crown"
    viewset = QualificationViewSet
    member_tab = "qualifications"
    fields = (SearchField("type__name", title=True), *PERSON_FIELDS, SearchField("issued_by"))

    def ordering(self):
        return ["-date_acquired"]

    def with_related(self, queryset):
        return super().with_related(queryset).select_related("type")

    def title(self, qualification):
        return qualification.type.name

    def _validity(self, qualification):
        if qualification.is_expired():
            return f"abgelaufen am {day(qualification.date_expires)}"
        return f"gültig bis {day(qualification.date_expires)}" if qualification.date_expires else ""

    def subtitle(self, qualification, access):
        return joined(qualification.get_person_name(), self._validity(qualification))

    def target(self, qualification):
        return f"/qualifications/{qualification.pk}"

    def facts(self, qualification, access):
        return [
            ("Person", qualification.get_person_name()),
            ("Erworben am", day(qualification.date_acquired)),
            ("Gültigkeit", self._validity(qualification) or "unbegrenzt"),
            ("Ausgestellt von", qualification.issued_by),
        ]


@register
class SpecialTaskSearch(PersonRecordSearch):
    kind = "special_task"
    label = "Sonderaufgaben"
    icon = "pi pi-star"
    viewset = SpecialTaskViewSet
    member_tab = "specialtasks"
    fields = (SearchField("task__name", title=True), *PERSON_FIELDS)

    def ordering(self):
        return ["-start_date"]

    def with_related(self, queryset):
        return super().with_related(queryset).select_related("task")

    def title(self, task):
        return task.task.name

    def subtitle(self, task, access):
        return joined(task.get_person_name(), "" if task.is_active() else "beendet")

    def target(self, task):
        return f"/qualifications/specialtasks/{task.pk}"

    def facts(self, task, access):
        return [
            ("Person", task.get_person_name()),
            ("Seit", day(task.start_date)),
            ("Bis", day(task.end_date)),
            ("Status", "aktiv" if task.is_active() else "beendet"),
        ]
