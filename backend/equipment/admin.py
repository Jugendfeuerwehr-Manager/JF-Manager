from django.contrib import admin

from .models import Asset, AssetInspection, EquipmentGroup, InspectionSchedule, InspectionType


@admin.register(EquipmentGroup)
class EquipmentGroupAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "kind", "sort_order"]


@admin.register(InspectionType)
class InspectionTypeAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "group", "kind", "interval_value", "interval_unit"]
    list_filter = ["group", "kind"]


class InspectionInline(admin.TabularInline):
    model = AssetInspection
    extra = 0
    fields = ["date", "code", "title", "result", "valid_until", "performed_by"]


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ["name", "number", "group", "size", "status", "member", "vehicle", "department"]
    list_filter = ["group", "status", "department"]
    search_fields = ["name", "number", "barcode", "inventory_number", "serial_number"]
    raw_id_fields = ["member", "vehicle"]
    inlines = [InspectionInline]


@admin.register(InspectionSchedule)
class InspectionScheduleAdmin(admin.ModelAdmin):
    list_display = ["asset", "title", "due_date", "last_date", "last_result"]
    list_filter = ["asset__group"]
    date_hierarchy = "due_date"
