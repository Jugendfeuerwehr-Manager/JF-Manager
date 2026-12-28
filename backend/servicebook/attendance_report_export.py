"""Excel copy of the attendance evaluation: people, who was there when, and the services."""

from datetime import datetime
from io import BytesIO

import openpyxl
from dynamic_preferences.registries import global_preferences_registry
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from jf_manager_backend.safe_exports import append_safe_row

HEADER = PatternFill("solid", fgColor="1F3A6B")
HEADER_FONT = Font(bold=True, color="FFFFFF")
# The file leaves the application; hidden services keep their hours but not their topic and place.
HIDDEN_TOPIC = "Interner Dienst"


def _header(sheet, titles):
    append_safe_row(sheet, titles)
    for cell in sheet[sheet.max_row]:
        cell.fill = HEADER
        cell.font = HEADER_FONT


def _widths(sheet, widths):
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width


def _rate_cell(sheet, column, rate):
    """Rates as real percentages so that Excel can calculate with them."""
    cell = sheet.cell(row=sheet.max_row, column=column)
    cell.value = None if rate is None else rate / 100
    cell.number_format = "0 %"


def _people_sheet(workbook, title, group, with_groups):
    sheet = workbook.create_sheet(title)
    titles = ["Name", "Gruppen"] if with_groups else ["Name"]
    _header(sheet, [*titles, "Quote", "Anwesend", "Entschuldigt", "Gefehlt", "Erfasst", "Stunden"])
    for person in group["people"]:
        lead = [person["list_name"], ", ".join(person["groups"])] if with_groups else [person["list_name"]]
        counts = [person[key] for key in ("present", "excused", "absent", "recorded", "hours")]
        append_safe_row(sheet, [*lead, None, *counts])
        _rate_cell(sheet, len(lead) + 1, person["rate"])
    _widths(sheet, [28, 24, 10, 12, 14, 10, 10, 10] if with_groups else [28, 10, 12, 14, 10, 10, 10])
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


def _entries_sheet(workbook, title, services, group):
    sheet = workbook.create_sheet(title)
    _header(sheet, ["Name", *(service["date"] for service in services)])
    _header(sheet, ["", *(service["topic"] for service in services)])
    for cell in sheet[2]:
        cell.alignment = Alignment(text_rotation=90, vertical="bottom")
    for person in group["people"]:
        append_safe_row(sheet, [person["list_name"], *(state if state != "-" else None for state in person["entries"])])
    append_safe_row(sheet, ["Anwesend", *(counts["present"] for counts in group["services"])])
    for cell in sheet[sheet.max_row]:
        cell.font = Font(bold=True)
    _widths(sheet, [28, *([11] * len(services))])
    sheet.freeze_panes = "B3"


def _sheet_titles(member_label, staff_label):
    """Valid, distinct sheet names from the terms the organisation chose."""

    def clean(value, fallback):
        name = "".join(char for char in value if char not in "[]:*?/\\").strip(" '")[:20]
        return name or fallback

    members, staff = clean(member_label, "Mitglieder"), clean(staff_label, "Betreuende")
    if members.casefold() == staff.casefold():
        staff = f"{staff} (Team)"
    return members, staff


def build_workbook(report) -> bytes:
    preferences = global_preferences_registry.manager()
    members, staff = _sheet_titles(preferences["general__member_label"], preferences["general__staff_label"])
    services = [
        {
            **service,
            "date": datetime.fromisoformat(service["start"]).date(),
            "topic": HIDDEN_TOPIC if service["restricted"] else service["topic"] or "Ohne Thema",
            "place": "" if service["restricted"] else service["place"],
        }
        for service in report["services"]["items"]
    ]
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    _people_sheet(workbook, members, report["members"], with_groups=True)
    _people_sheet(workbook, staff, report["staff"], with_groups=False)
    _entries_sheet(workbook, f"Raster {members}", services, report["members"])
    _entries_sheet(workbook, f"Raster {staff}", services, report["staff"])

    sheet = workbook.create_sheet("Übersicht Dienste")
    _header(
        sheet,
        ["Datum", "Thema", "Ort", "Stunden", f"{members} anwesend", f"{members} erfasst", "Quote", f"{staff} anwesend"],
    )
    for service, present, team in zip(
        services, report["members"]["services"], report["staff"]["services"], strict=True
    ):
        recorded = present["recorded"]
        row = [service["date"], service["topic"], service["place"], service["hours"], present["present"], recorded]
        append_safe_row(sheet, [*row, None, team["present"]])
        _rate_cell(sheet, 7, 100 * present["present"] / recorded if recorded else None)
    _widths(sheet, [12, 34, 28, 10, 22, 20, 10, 22])
    sheet.freeze_panes = "A2"

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
