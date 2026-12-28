"""Search providers for members, parents, groups, lists and attachments."""

from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.prefetch import GenericPrefetch
from django.db.models import Q

from members.api.viewsets.attachment_viewsets import AttachmentViewSet
from members.api.viewsets.list_viewsets import MemberListViewSet
from members.api.viewsets.member_viewsets import MemberViewSet
from members.api.viewsets.parent_viewsets import ParentViewSet
from members.api.viewsets.status_group_viewsets import GroupViewSet
from members.field_access import hidden_fields
from search.formats import day, excerpt, joined
from search.providers import SearchField, SearchProvider, action, get_provider, register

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
        SearchField("lastname", title=True, person=True),
        SearchField("name", title=True, person=True),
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
        SearchField("lastname", title=True, person=True),
        SearchField("name", title=True, person=True),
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


@register
class GroupSearch(SearchProvider):
    kind = "group"
    module = "groups"
    label = "Gruppen"
    icon = "pi pi-sitemap"
    viewset = GroupViewSet
    fields = (SearchField("name", title=True),)

    def target(self, group):
        return f"/groups?group={group.pk}"

    def facts(self, group, access):
        if not access.has_right_somewhere("members.view_member"):
            return []
        members = access.visible(get_provider(MemberSearch.kind), None).filter(groups=group)
        return [("Mitglieder", str(members.values("pk").distinct().count()))]


@register
class MemberListSearch(SearchProvider):
    kind = "member_list"
    module = "lists"
    label = "Listen"
    icon = "pi pi-list-check"
    viewset = MemberListViewSet
    fields = (SearchField("name", title=True), SearchField("description"))

    def subtitle(self, member_list, access):
        return excerpt(member_list.description)

    def target(self, member_list):
        return f"/lists/{member_list.pk}"

    def facts(self, member_list, access):
        return [
            ("Einträge", str(member_list.member_count)),
            ("Abgehakt", str(member_list.checked_count)),
            ("Angelegt am", day(member_list.created_at)),
        ]


@register
class AttachmentSearch(SearchProvider):
    """Files; rights, departments and page are those of the record they are attached to."""

    kind = "attachment"
    module = "attachments"
    label = "Anhänge"
    icon = "pi pi-paperclip"
    rank = 1
    viewset = AttachmentViewSet
    # The description is free text about the person and is left out on purpose.
    fields = (SearchField("name", title=True),)
    #: Owner model -> search kind that describes it. Exercise blocks are shown as their exercise;
    #: files of exercise templates are missing because templates have no page of their own.
    OWNERS = {
        "members.member": "member",
        "members.memberlist": "member_list",
        "qualifications.qualification": "qualification",
        "qualifications.specialtask": "special_task",
        "training.trainingblock": "training_session",
        "training.libraryblock": "library_block",
    }

    def _owners(self):
        from django.apps import apps

        return [(apps.get_model(label), get_provider(kind)) for label, kind in self.OWNERS.items()]

    def _owner(self, attachment):
        """The owner's provider and the record that provider describes."""
        owner = attachment.content_object
        provider = get_provider(self.OWNERS[owner._meta.label_lower])
        return provider, owner.session if owner._meta.model_name == "trainingblock" else owner

    def available(self, access):
        return any(provider.available(access) for _, provider in self._owners())

    def right_for(self, attachment):
        provider, record = self._owner(attachment)
        return provider.right_for(record)

    def narrow(self, queryset, access):
        condition = Q(pk__in=[])
        for model, provider in self._owners():
            if not provider.available(access):
                continue
            owned = Q(content_type=ContentType.objects.get_for_model(model))
            if provider.model is model:
                owned &= Q(object_id__in=provider.narrow(model._default_manager.all(), access).values("pk"))
            condition |= owned
        return queryset.filter(condition)

    def ordering(self):
        return ["-uploaded_at"]

    def with_related(self, queryset):
        owners = [
            model._default_manager.select_related("session")
            if model._meta.model_name == "trainingblock"
            else provider.with_related(model._default_manager.all())
            for model, provider in self._owners()
        ]
        return queryset.prefetch_related(GenericPrefetch("content_object", owners))

    def department_ids(self, attachment):
        provider, record = self._owner(attachment)
        return provider.department_ids(record)

    def _owner_name(self, attachment, access):
        provider, record = self._owner(attachment)
        if hasattr(record, "get_person_name"):
            return joined(provider.title(record), record.get_person_name())
        return provider.title(record)

    def subtitle(self, attachment, access):
        provider, _ = self._owner(attachment)
        return f"{provider.label}: {self._owner_name(attachment, access)}"

    def target(self, attachment):
        provider, record = self._owner(attachment)
        target = provider.target(record)
        return f"{target}?tab=attachments" if provider.kind == MemberSearch.kind else target

    def facts(self, attachment, access):
        provider, _ = self._owner(attachment)
        size = attachment.get_file_size_human() if attachment.file_size else ""
        return [
            ("Gehört zu", f"{provider.label}: {self._owner_name(attachment, access)}"),
            ("Hochgeladen am", day(attachment.uploaded_at)),
            ("Größe", size),
        ]

    def actions(self, attachment, access):
        if not attachment.file:
            return []
        # The same download as on the owner's page; it checks the rights again.
        return [
            action("download", "Herunterladen", "pi pi-download", href=f"/api/v1/attachments/{attachment.pk}/download/")
        ]
