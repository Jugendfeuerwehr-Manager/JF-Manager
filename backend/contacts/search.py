"""Search provider for the address book. Bank details, notes and private numbers are not part of the search."""

from contacts.api import VIEW, ContactViewSet
from contacts.models import Contact
from search.formats import joined
from search.providers import SearchField, SearchProvider, register


@register
class ContactSearch(SearchProvider):
    kind = "contact"
    module = "contacts"
    optional_module = "contacts"
    label = "Adressbuch"
    icon = "pi pi-address-book"
    viewset = ContactViewSet
    model = Contact
    fields = (
        SearchField("company", title=True),
        SearchField("short_name", title=True),
        SearchField("last_name", title=True, person=True),
        SearchField("first_name", title=True, person=True),
        SearchField("number", code=True),
        SearchField("city"),
        SearchField("phone_work", phone=True),
        SearchField("mobile_work", phone=True),
        SearchField("email_work"),
        SearchField("people__last_name", person=True, many=True),
        SearchField("people__first_name", person=True, many=True),
    )

    def available(self, access):
        """The address book belongs to the whole organisation: a role in one department does not open it."""
        return access.user.has_perm(VIEW)

    def department_ids(self, contact):
        return []

    def with_related(self, queryset):
        return queryset.prefetch_related("people")

    def title(self, contact):
        return contact.display_name

    def subtitle(self, contact, access):
        person = contact.person_name if contact.company else ""
        return joined(person, contact.city, ", ".join(contact.categories or []))

    def target(self, contact):
        return f"/adressbuch?id={contact.pk}"

    def facts(self, contact, access):
        town = " ".join(part for part in (contact.postal_code, contact.city) if part)
        return [
            ("Anschrift", ", ".join(part for part in (contact.street, town) if part)),
            ("Telefon", contact.phone_work),
            ("Mobil", contact.mobile_work),
            ("E-Mail", contact.email_work),
            ("Ansprechpersonen", "\n".join(joined(person, person.phone) for person in contact.people.all())),
        ]
