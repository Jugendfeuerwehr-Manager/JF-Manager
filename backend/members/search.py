"""Search providers for members and parents."""

from members.api.viewsets.member_viewsets import MemberViewSet
from members.api.viewsets.parent_viewsets import ParentViewSet
from members.field_access import hidden_fields
from search.providers import SearchField, SearchProvider, action, register

CONTACT = "members.view_member_contact"
SENSITIVE = "members.view_member_sensitive"


def _dial(number):
    digits = "".join(char for char in number if char.isdigit())
    return f"tel:{'+' if number.strip().startswith('+') else ''}{digits}" if digits else ""


def _contact_actions(number, email):
    actions = []
    if _dial(number):
        actions.append(action("call", "Anrufen", "pi pi-phone", href=_dial(number)))
    if email:
        actions.append(action("email", "E-Mail schreiben", "pi pi-envelope", href=f"mailto:{email}"))
    return actions


@register
class MemberSearch(SearchProvider):
    kind = "member"
    module = "members"
    label = "Mitglieder"
    icon = "pi pi-user"
    viewset = MemberViewSet
    department_path = "departments"
    # Birthday, notes and health data are left out on purpose.
    fields = (
        SearchField("lastname", title=True),
        SearchField("name", title=True),
        SearchField("email", right=CONTACT),
        SearchField("phone", right=CONTACT, phone=True),
        SearchField("mobile", right=CONTACT, phone=True),
        SearchField("identityCardNumber", right=SENSITIVE, code=True),
    )

    def with_related(self, queryset):
        return queryset.select_related("status").prefetch_related("departments", "groups")

    def department_ids(self, member):
        return [department.pk for department in member.departments.all()]

    def title(self, member):
        return member.get_full_name()

    def subtitle(self, member, access):
        age = member.get_age()
        parts = [f"{age} Jahre" if age else "", *(group.name for group in member.groups.all())]
        if member.status:
            parts.append(member.status.name)
        return " · ".join(part for part in parts if part)

    def target(self, member):
        return f"/members/{member.pk}"

    def _visible_contact(self, member, access):
        hidden = hidden_fields(member, {"request": access.request})
        return {name: "" if name in hidden else getattr(member, name) for name in ("phone", "mobile", "email")}

    def facts(self, member, access):
        contact = self._visible_contact(member, access)
        age = member.get_age()
        return [
            ("Alter", f"{age} Jahre" if age else ""),
            ("Gruppen", ", ".join(group.name for group in member.groups.all())),
            ("Status", member.status.name if member.status else ""),
            ("Mobil", contact["mobile"]),
            ("Telefon", contact["phone"]),
            ("E-Mail", contact["email"]),
        ]

    def actions(self, member, access):
        departments = self.department_ids(member)
        contact = self._visible_contact(member, access)
        actions = []
        if access.has_right("inventory.add_transaction", departments):
            target = f"/inventory?tab=lending&member={member.pk}"
            actions.append(action("lend", "Material ausgeben", "pi pi-box", to=target))
        actions += _contact_actions(contact["mobile"] or contact["phone"], contact["email"])
        if access.has_right("members.change_member", departments):
            actions.append(action("edit", "Bearbeiten", "pi pi-pencil", to=f"/members/{member.pk}/edit"))
        return actions


@register
class ParentSearch(SearchProvider):
    kind = "parent"
    module = "parents"
    label = "Eltern"
    icon = "pi pi-users"
    viewset = ParentViewSet
    department_path = "children__departments"
    # Contact data is part of the parent list. Children are not searched here:
    # a child in another department would show through the hit.
    fields = (
        SearchField("lastname", title=True),
        SearchField("name", title=True),
        SearchField("email"),
        SearchField("email2"),
        SearchField("phone", phone=True),
        SearchField("mobile", phone=True),
    )

    def with_related(self, queryset):
        return queryset.prefetch_related("children__departments")

    def department_ids(self, parent):
        return {department.pk for child in parent.children.all() for department in child.departments.all()}

    def title(self, parent):
        return parent.get_full_name()

    def _children(self, parent, access):
        """Names only of children the user finds in the member list."""
        ids = access.visible_ids(MemberSearch.kind, [child.pk for child in parent.children.all()])
        return ", ".join(child.get_full_name() for child in parent.children.all() if child.pk in ids)

    def subtitle(self, parent, access):
        children = self._children(parent, access)
        return f"Elternteil von {children}" if children else "Elternteil"

    def target(self, parent):
        return f"/parents/{parent.pk}/edit"

    def facts(self, parent, access):
        return [
            ("Kinder", self._children(parent, access)),
            ("Mobil", parent.mobile),
            ("Telefon", parent.phone),
            ("E-Mail 1", parent.email),
            ("E-Mail 2", parent.email2),
        ]

    def actions(self, parent, access):
        return _contact_actions(parent.mobile or parent.phone, parent.email or parent.email2)
