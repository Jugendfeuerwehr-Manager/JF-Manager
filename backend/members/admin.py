from django import forms
from django.contrib import admin

from .field_access import BIRTHDAY_RIGHT
from .models import Attachment, Event, EventType, Group, GroupPolicy, Member, Parent, Status

# No import/export here: bulk exports of personal data run through the API,
# which scopes by department, asks for step-up and writes an ExportAudit.


class EventsInline(admin.TabularInline):
    model = Event
    autocomplete_fields = ["type", "member"]
    extra = 1


# Register your models here.
@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ["lastname", "name", "group_names", "status", "canSwimm", "birthday"]
    list_editable = ["canSwimm", "status"]
    # Group membership follows GroupPolicy; it changes only through members.services.groups (API).
    exclude = ["groups"]
    search_fields = ["name", "lastname"]
    ordering = ["lastname"]
    inlines = (EventsInline,)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("groups")

    def get_list_display(self, request):
        columns = super().get_list_display(request)
        if request.user.has_perm(BIRTHDAY_RIGHT):
            return columns
        return ["get_age" if column == "birthday" else column for column in columns]

    def get_exclude(self, request, obj=None):
        exclude = list(super().get_exclude(request, obj) or [])
        return exclude if request.user.has_perm(BIRTHDAY_RIGHT) else [*exclude, "birthday"]

    def lookup_allowed(self, lookup, value, request):
        # Filters in the address (?birthday__gte=…) would reveal the date step by step.
        if lookup.split("__")[0] == "birthday" and not request.user.has_perm(BIRTHDAY_RIGHT):
            return False
        return super().lookup_allowed(lookup, value, request)

    @admin.display(description="Gruppen")
    def group_names(self, obj):
        return ", ".join(group.name for group in obj.groups.all())


@admin.register(Parent)
class ParentAdmin(admin.ModelAdmin):
    search_fields = ["name"]
    ordering = ["lastname"]


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    search_fields = ["name"]


class GroupPolicyForm(forms.ModelForm):
    class Meta:
        model = GroupPolicy
        fields = ["department", "allow_multiple_groups"]

    def clean(self):
        from members.services.groups import conflicts_when_single

        cleaned = super().clean()
        if cleaned.get("allow_multiple_groups"):
            return cleaned
        department = cleaned.get("department")
        count = conflicts_when_single(department.pk if department else None).count()
        if count:
            raise forms.ValidationError(f"{count} Mitglieder sind noch in mehreren Gruppen. Zuerst bereinigen.")
        return cleaned


@admin.register(GroupPolicy)
class GroupPolicyAdmin(admin.ModelAdmin):
    form = GroupPolicyForm
    list_display = ["__str__", "allow_multiple_groups", "updated_at"]
    readonly_fields = ["updated_by", "updated_at", "version"]

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        if change:
            obj.version += 1
        super().save_model(request, obj, form, change)


@admin.register(Status)
class StatusAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(EventType)
class EventTypeAdmin(admin.ModelAdmin):
    search_fields = ["name"]
    ordering = ["name"]
    inlines = (EventsInline,)


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ["name", "content_type", "uploaded_by", "uploaded_at", "file_size"]
    list_filter = ["content_type", "uploaded_at", "mime_type"]
    search_fields = ["name", "description"]
    readonly_fields = ["uploaded_at", "file_size", "mime_type"]
    ordering = ["-uploaded_at"]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("content_type", "uploaded_by")
