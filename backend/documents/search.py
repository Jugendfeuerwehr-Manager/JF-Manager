"""Search provider for document templates."""

from documents.api.viewsets import DocumentTemplateViewSet
from search.formats import day
from search.providers import SearchField, SearchProvider, register


@register
class DocumentTemplateSearch(SearchProvider):
    kind = "document_template"
    module = "documents"
    label = "Dokumentvorlagen"
    icon = "pi pi-file-word"
    viewset = DocumentTemplateViewSet
    fields = (
        SearchField("name", title=True),
        SearchField("description"),
        SearchField("original_filename"),
    )

    def title(self, template):
        return template.name

    def subtitle(self, template, access):
        return template.description

    def target(self, template):
        return f"/members/document-templates?template={template.pk}"

    def facts(self, template, access):
        return [
            ("Datei", template.original_filename),
            ("Gilt für", "" if template.department_id else "Ganze Organisation"),
            ("Geändert am", day(template.updated_at)),
            ("Status", "" if template.is_active else "Inaktiv"),
        ]
