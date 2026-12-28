# Members, Lists, Group Editor, And Excel Exports

## Overview

This guide documents the member-related features that were recently expanded:

- Member lists (attendance/check lists)
- Group editor (member groups and permission groups)
- Excel export with selectable columns

## UI Entry Points

- Members: `/members`
- Lists: `/lists`
- List detail: `/lists/:id`
- Group management (member groups): `/groups`
- Admin users and permission groups: `/users`

## Member Lists

Member lists are managed via `MemberListViewSet` and support both CRUD and workflow actions.

Core endpoints:

- `GET /api/v1/member-lists/`
- `GET /api/v1/member-lists/{id}/`
- `POST /api/v1/member-lists/`
- `PATCH /api/v1/member-lists/{id}/`
- `DELETE /api/v1/member-lists/{id}/`

List workflow actions:

- `POST /api/v1/member-lists/{id}/add_member/`
- `POST /api/v1/member-lists/{id}/remove_member/`
- `POST /api/v1/member-lists/{id}/bulk_add/`
- `POST /api/v1/member-lists/{id}/toggle_check/`
- `POST /api/v1/member-lists/{id}/set_check/`
- `POST /api/v1/member-lists/{id}/check_all/`
- `POST /api/v1/member-lists/{id}/uncheck_all/`
- `PATCH /api/v1/member-lists/{id}/update_entry_notes/`

Attachments on lists:

- `GET /api/v1/member-lists/{id}/attachments/`
- `POST /api/v1/member-lists/{id}/attachments/`
- `DELETE /api/v1/member-lists/{id}/attachments/{attachment_id}/`

## Group Editor

The product has two different group concepts:

1. Member groups
- Domain concept for member categorization (for example teams/units).
- API: `GET/POST/PATCH/DELETE /api/v1/groups/`
- UI: `/groups`

2. Permission groups (Django auth groups)
- Security and access-control concept (permissions bundle).
- API: `GET/POST/PATCH/DELETE /api/v1/admin/groups/`
- UI: `/users` (admin section)

Use member groups for organization data and auth groups for permissions.

## Group Membership

Since issue #76 a member can belong to several member groups, if the department allows it.

### Model

- `Member.groups` is a many-to-many field to `members.Group` (`related_name="members"`). It replaces the former foreign key `Member.group`.
- Migrations `members.0044`–`0046` add the field, copy every existing assignment and drop the foreign key. The reverse migration keeps the group with the smallest id per member.
- `members.GroupPolicy` stores whether a department allows several groups per member (`allow_multiple_groups`). One row per department, plus one organisation row with `department=NULL`.
- Lookup order: department row → organisation row → `False`. Central groups (`department=NULL`) follow the organisation row. Without any row the old behaviour applies: one group per department.
- The policy is edited under Settings → Members → Groups (`GroupPolicyCard.vue`, store `groupPolicies`), service `members/services/group_policies.py: set_policy`. Switching a row to "one group" is refused while members of the affected scope still have several groups; the organisation row covers central groups and every department without a row. The Django admin applies the same check.

### Service

`members/services/groups.py` is the only place that writes group memberships:

- `validate_groups(department_ids, groups)`: every group belongs to one of the member's departments or is central; in single mode at most one group per department (`single_group_only`). Foreign groups are refused with `foreign_department`.
- `set_groups(member, groups)`: replaces all groups (member form).
- `change_groups(member, add, remove)`: changes only the difference (group board). A move is `add` and `remove` in one call. In single mode a plain `add` to a second group is refused, never turned into a silent move.
- `prune_foreign_groups(member)`: drops groups of departments the member left.
- `members_in_groups(group_ids, queryset)`: members in at least one of the groups, each exactly once. It filters through a subquery on the through table instead of a join plus `distinct()`, so callers can still slice, use `.only()` and send exactly one notification per member.
- `assign_synced_group(member, group)`: used by the Spond sync. Single mode replaces the group within the same department; multiple mode only adds, so manual assignments survive.

Write paths lock the member row (`select_for_update`) and run in one transaction.

### API

- Member list and detail return `groups: [{id, name, department}]`. The fields `group` and `group_id` are gone.
- Create and update accept `groups` as a list of ids. In multipart requests the value may be a JSON string, so `"[]"` clears all groups.
- `POST /api/v1/members/{id}/groups/` with `{"add": [ids], "remove": [ids]}` changes the difference and returns the member's groups. It needs `members.change_member` plus the right in the department of every group that changes.
- `?group=<id>` filters members in that group, also through a second group.
- `GET /api/v1/members/statistics/` counts memberships per group; a member in two groups counts in both.
- Training sessions target every member in at least one of their groups (`participation/targeting.py`); eligibility rules on groups check the intersection with all groups of the member.

- `GET /api/v1/group-policies/` returns `organization` and the departments in the caller's scope, each with `value` (department: `null` = like the organisation), `effective`, `editable`, `version` and `members_in_several_groups`.
- `PUT /api/v1/group-policies/org/` and `PUT /api/v1/group-policies/{department_id}/` take `{"allow_multiple_groups": true|false|null, "version": n}` and answer 204. `null` removes the department row; the organisation needs a value.
- `GET /api/v1/groups/` reports `allows_multiple` per group, so board and form need no extra request.

Error codes: `single_group_only`, `foreign_department`; for the policy 409 `stale` and 409 `multiple_groups_in_use` (`count`, `members` with `id`, `full_name`, `groups`, and `hidden_count`).

## Member Table: Columns, Filters, Views

Since issue #70 the member table is configurable. One key names a column, its filter parameter and its export column.

### Filter parameters of `GET /api/v1/members/`

| Parameter | Meaning |
| --- | --- |
| `status`, `group`, `departments`, `gender` | one or more values, comma-separated |
| `age.min`, `age.max` | whole years; `joined` and `left_at` take dates the same way |
| `city` | part of the text |
| `canSwimm` | `true` or `false` |
| `<column>.set` | `true`: value present, `false`: missing (also `email`, `phone`, `mobile`, `parents`, `qualifications`) |
| `qualification.<type id>` | `valid`, `missing`, `expiring` or `expired`; `.days` sets the window for `expiring` (1 to 730, default 30); higher types count for included ones |
| `qualifications` | several type ids in one state: `.state` (as above, default `valid`), `.match` (`any` default, or `all`), `.days`; without ids any type on record counts |
| `search` | name; e-mail and card number only for members whose field the caller may see (`MemberSearchFilter`) |
| `extra.<key>` | additional field: JSON list for selections, `true`/`false`, text part; `.min`, `.max`, `.set` as above |
| `ordering` | `name`, `lastname`, `age`, `birthday`, `joined`, `left_at`, `gender`, `city`, `status`, `group`, `extra.<key>`; empty values come last |
| `include` | optional fields per member: `canSwimm`, `extra_fields`, `qualifications` |

Rules in `members/services/member_table.py`:

- A filter or order on a protected field only considers members whose field the caller may see (`members.field_access.members_with_right`). Otherwise the result would tell what the table hides.
- `ordering=age` compares whole years, then the name. It never reveals who of two members of the same age is older.
- `qualifications` is `null` (not `[]`) where the caller may not see them.
- The Excel export applies the same parameters and accepts `qualifications`, `qualification.<type id>`, `extra.<key>` and `left_at` as columns.

### Saved views

- `GET/POST /api/v1/saved-list-views/`, `PATCH/DELETE /api/v1/saved-list-views/{id}/`: named views per department (`users.SavedListView`), at most 30 per list and owner.
- `shared: true` moves a view from the account to the department (`user` NULL). Everybody with `members.view_member` there reads it; sharing, changing, deleting and taking back need `members.manage_member_table` in that department, for `department: null` organisation-wide.
- `/api/v1/list-preferences/` keeps the last used columns, filters and order.
- Both refuse typed texts (`search`, `city`, text fields): they may contain names.

### Fields on the phone cards

- `GET /api/v1/member-card-fields/`: organisation row and the departments whose members the caller sees, each with `value` (`null` = like the organisation), `effective`, `editable`, `version`.
- `PUT /api/v1/member-card-fields/{org|department id}/` with `fields` (one or two column keys, `null` removes a department row) and `version`; 409 `stale` after a concurrent change. Right: `members.manage_member_table`.
- The setting only chooses. What the caller may not see is missing in the list response as always.

### Frontend

- `utils/memberColumns.ts`: column registry and filter helpers. A new column goes there, its cell into `MemberCell.vue`.
- `composables/useMembersTableState.ts`: state, URL and persistence; `composables/useMemberColumns.ts`: columns and views for the account; `composables/useMemberCard.ts`: fields on the phone cards.

## Excel Export Changes

### Members export

- Endpoint: `GET /api/v1/members/export-excel/`
- New behavior: optional `columns` query parameter for explicit column selection.
- If `columns` is omitted, backend uses default member export columns.

Example:

`GET /api/v1/members/export-excel/?columns=name,lastname,email,group,departments`

The column key stays `group`; the column is titled "Gruppen" and lists all group names, comma-separated.

### Member list export

- Endpoint: `GET /api/v1/member-lists/{id}/export-excel/`
- Supports same column selection approach via `columns=...`.
- Adds list-specific columns:
  - `list_checked`
  - `list_checked_at`
  - `list_notes`

Default list export includes member defaults plus list check/notes fields.

### Frontend behavior

The export dialog lets users choose export columns before download.
Both members and list-detail pages call the export endpoints with selected columns.

## Related References

- API overview: `docs/api/reference.md`
- Department scoping details: `docs/architecture/departments-and-permissions.md`
