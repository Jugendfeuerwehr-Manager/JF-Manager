# API Reference

## Overview

- Base URL: `http://localhost:8000/api/v1/` (dev) / `https://your-domain.com/api/v1/` (prod)
- Format: JSON
- Date format: ISO 8601 (`2025-10-01T10:30:00Z`)
- Authentication: JWT Bearer
- Pagination: list endpoints return `count/next/previous/results`

## Interactive Documentation

| Endpoint | Description |
|----------|-------------|
| `/api/docs/` | Swagger UI |
| `/api/redoc/` | ReDoc |
| `/api/schema/` | OpenAPI schema |

## Authentication

```bash
POST /api/auth/login/
{"username": "user", "password": "pass"}
# -> {"access": "...", "refresh": "..."}

POST /api/auth/refresh/
{"refresh": "..."}
# -> {"access": "..."}
```

OIDC (SSO) flow endpoints:

- `GET /api/v1/auth/oidc/public-config/`
- `GET /api/v1/auth/oidc/login/` (`next`; mit `confirm=1` bestätigt ein angemeldetes SSO-Konto beim Anmeldedienst, zusätzlich mit `popup=1` in einem eigenen Fenster)
- `GET /api/v1/auth/oidc/callback/`
- `POST /api/v1/auth/oidc/backchannel-logout/` (Formularfeld `logout_token`; nur für den Server des Anmeldedienstes, ohne Sitzung und CSRF, Echtheit über die Signatur; 200 oder 400 ohne Einzelheiten)

## Pagination

Example list response:

```json
{
  "count": 42,
  "next": "http://localhost:8000/api/v1/members/?page=2",
  "previous": null,
  "results": []
}
```

Frontend note:

```typescript
const response = await api.list()
items.value = response.data.results
```

## Endpoint Groups

### Users And Admin

```
GET    /api/v1/users/me/
PATCH  /api/v1/users/me/
POST   /api/v1/users/change-password/

GET    /api/v1/admin/users/
POST   /api/v1/admin/users/
PATCH  /api/v1/admin/users/{id}/
DELETE /api/v1/admin/users/{id}/

GET    /api/v1/admin/groups/
POST   /api/v1/admin/groups/
PATCH  /api/v1/admin/groups/{id}/
DELETE /api/v1/admin/groups/{id}/

GET    /api/v1/admin/permissions/
```

### Members, Groups, Parents

```
GET    /api/v1/members/
GET    /api/v1/members/{id}/
POST   /api/v1/members/
PATCH  /api/v1/members/{id}/
DELETE /api/v1/members/{id}/
GET    /api/v1/members/statistics/
GET    /api/v1/members/export-excel/
POST   /api/v1/members/{id}/groups/        {"add": [ids], "remove": [ids]}

GET    /api/v1/groups/
POST   /api/v1/groups/
PATCH  /api/v1/groups/{id}/
DELETE /api/v1/groups/{id}/

GET    /api/v1/group-policies/
PUT    /api/v1/group-policies/org/                {"allow_multiple_groups": bool, "version": n}
PUT    /api/v1/group-policies/{department_id}/    {"allow_multiple_groups": bool|null, "version": n}

GET    /api/v1/parents/
POST   /api/v1/parents/
PATCH  /api/v1/parents/{id}/
DELETE /api/v1/parents/{id}/

GET    /api/v1/statuses/
GET    /api/v1/events/
GET    /api/v1/event-types/
```

**Breaking change (multiple groups, issue #76):** members carry `groups` (list of `{id, name, department}`) instead of `group`/`group_id`. Writes send `groups` as a list of ids (in multipart as a JSON string). Further payloads that changed:

- Portal person data: `group` is now `{"groups": [names], "departments": [names]}`.
- Account links: `member.groups` and `children[].groups` are lists of names.
- Participation staff rows: `group_ids` (list) instead of `group_id`.
- Orders keep `member_group` as a string; with several groups it lists the names, comma-separated.

Details: `docs/domains/members-lists-groups-exports.md`.

### Member Lists

```
GET    /api/v1/member-lists/
GET    /api/v1/member-lists/{id}/
POST   /api/v1/member-lists/
PATCH  /api/v1/member-lists/{id}/
DELETE /api/v1/member-lists/{id}/

POST   /api/v1/member-lists/{id}/add_member/
POST   /api/v1/member-lists/{id}/remove_member/
POST   /api/v1/member-lists/{id}/bulk_add/

POST   /api/v1/member-lists/{id}/toggle_check/
POST   /api/v1/member-lists/{id}/set_check/
POST   /api/v1/member-lists/{id}/check_all/
POST   /api/v1/member-lists/{id}/uncheck_all/
PATCH  /api/v1/member-lists/{id}/update_entry_notes/

GET    /api/v1/member-lists/{id}/attachments/
POST   /api/v1/member-lists/{id}/attachments/
DELETE /api/v1/member-lists/{id}/attachments/{attachment_id}/

GET    /api/v1/member-lists/{id}/export-excel/

GET    /api/v1/document-templates/
POST   /api/v1/document-templates/                  (multipart, field "file")
PATCH  /api/v1/document-templates/{id}/
DELETE /api/v1/document-templates/{id}/
GET    /api/v1/document-templates/{id}/download/
GET    /api/v1/document-templates/placeholders/
GET    /api/v1/document-templates/sample/?kind=letter|certificate|slides|demo
POST   /api/v1/document-templates/{id}/generate/    {"member_ids": [ids]}
```

### Departments

```
GET    /api/v1/departments/
POST   /api/v1/departments/
PATCH  /api/v1/departments/{id}/
DELETE /api/v1/departments/{id}/

GET    /api/v1/admin/department-roles/
POST   /api/v1/admin/department-roles/
PATCH  /api/v1/admin/department-roles/{id}/
DELETE /api/v1/admin/department-roles/{id}/
```

### Settings, LDAP, OIDC

```
GET    /api/v1/settings/
GET    /api/v1/settings/permissions/

GET    /api/v1/settings/general/
PATCH  /api/v1/settings/general/
GET    /api/v1/settings/email/
PATCH  /api/v1/settings/email/
GET    /api/v1/settings/member/
PATCH  /api/v1/settings/member/
GET    /api/v1/settings/service/
PATCH  /api/v1/settings/service/
GET    /api/v1/settings/order/
PATCH  /api/v1/settings/order/
GET    /api/v1/settings/ldap/
PATCH  /api/v1/settings/ldap/
GET    /api/v1/settings/oidc/
PATCH  /api/v1/settings/oidc/

POST   /api/v1/settings/ldap/test-connection/
POST   /api/v1/settings/ldap/browse/
POST   /api/v1/settings/oidc/test-discovery/

GET    /api/v1/auth/oidc/setup-status/          # Notzugang vorhanden? Nur mit OIDC-Einstellungsrecht
POST   /api/v1/auth/oidc/test-login/start/      # Probeanmeldung, zusätzlich Step-up; legt kein Konto an
POST   /api/v1/auth/oidc/test-login/report/     # Ergebnis, einmal abrufbar

GET    /api/v1/ldap-department-mappings/
POST   /api/v1/ldap-department-mappings/
DELETE /api/v1/ldap-department-mappings/{id}/

GET    /api/v1/oidc-group-mappings/
POST   /api/v1/oidc-group-mappings/
DELETE /api/v1/oidc-group-mappings/{id}/
```

### External Sync

```
GET    /api/v1/sync-jobs/
POST   /api/v1/sync-jobs/
PATCH  /api/v1/sync-jobs/{id}/
DELETE /api/v1/sync-jobs/{id}/

POST   /api/v1/sync-jobs/{id}/test_connection/
POST   /api/v1/sync-jobs/{id}/run_now/
GET    /api/v1/sync-jobs/{id}/garbage-collection-preview/
POST   /api/v1/sync-jobs/{id}/garbage-collect/

POST   /api/v1/sync-jobs/spond-top-level-groups/
GET    /api/v1/sync-runs/
```

### Inventory

```
GET    /api/v1/inventory/items/
GET    /api/v1/inventory/items/{id}/
GET    /api/v1/inventory/items/{id}/stock/
GET    /api/v1/inventory/items/{id}/variants/
GET    /api/v1/inventory/items/search/?q=term
POST   /api/v1/inventory/items/
PATCH  /api/v1/inventory/items/{id}/
DELETE /api/v1/inventory/items/{id}/

GET    /api/v1/inventory/categories/
GET    /api/v1/inventory/categories/{id}/items/
POST   /api/v1/inventory/categories/

GET    /api/v1/inventory/locations/
GET    /api/v1/inventory/locations/{id}/stock/

GET    /api/v1/inventory/transactions/
POST   /api/v1/inventory/transactions/
GET    /api/v1/inventory/transactions/discard-statistics/
```

### Servicebook

```
GET    /api/v1/servicebook/services/
GET    /api/v1/servicebook/services/{id}/
POST   /api/v1/servicebook/services/
PATCH  /api/v1/servicebook/services/{id}/
DELETE /api/v1/servicebook/services/{id}/

GET    /api/v1/servicebook/attendances/
POST   /api/v1/servicebook/attendances/
PATCH  /api/v1/servicebook/attendances/{id}/
DELETE /api/v1/servicebook/attendances/{id}/
```

### Orders

```
GET    /api/v1/orders/
GET    /api/v1/orders/{id}/
POST   /api/v1/orders/
PATCH  /api/v1/orders/{id}/
DELETE /api/v1/orders/{id}/

GET    /api/v1/order-items/
PATCH  /api/v1/order-items/{id}/

GET    /api/v1/orderable-items/
GET    /api/v1/order-statuses/
POST   /api/v1/orders/send_summary/
```

### Qualifications

```
GET    /api/v1/qualifications/types/
GET    /api/v1/qualifications/
POST   /api/v1/qualifications/
PATCH  /api/v1/qualifications/{id}/
DELETE /api/v1/qualifications/{id}/

GET    /api/v1/qualifications/specialtask-types/
GET    /api/v1/qualifications/specialtasks/
POST   /api/v1/qualifications/specialtasks/
PATCH  /api/v1/qualifications/specialtasks/{id}/
DELETE /api/v1/qualifications/specialtasks/{id}/
```

### Training

```
GET    /api/v1/training/sessions/
POST   /api/v1/training/sessions/
GET    /api/v1/training/sessions/{id}/
PATCH  /api/v1/training/sessions/{id}/
DELETE /api/v1/training/sessions/{id}/
GET    /api/v1/training/sessions/{id}/handout/
POST   /api/v1/training/sessions/{id}/generate_series/

GET    /api/v1/training/blocks/
POST   /api/v1/training/blocks/
GET    /api/v1/training/blocks/{id}/
PATCH  /api/v1/training/blocks/{id}/
DELETE /api/v1/training/blocks/{id}/
PATCH  /api/v1/training/blocks/{id}/move/
POST   /api/v1/training/blocks/{id}/upload_image/
GET    /api/v1/training/blocks/{id}/media/
DELETE /api/v1/training/blocks/{id}/media/?media_id={id}
GET    /api/v1/training/blocks/{id}/attachments/
POST   /api/v1/training/blocks/{id}/attachments/
DELETE /api/v1/training/blocks/{id}/attachments/

GET    /api/v1/training/library/
POST   /api/v1/training/library/
GET    /api/v1/training/library/{id}/
PATCH  /api/v1/training/library/{id}/
DELETE /api/v1/training/library/{id}/
GET    /api/v1/training/library/{id}/usages/
POST   /api/v1/training/library/{id}/upload_image/
GET    /api/v1/training/library/{id}/media/
DELETE /api/v1/training/library/{id}/media/?media_id={id}
```

Sessions carry `in_calendar_feed` (default `true`): whether the calendar link of the department shows them. Sessions and service book entries carry `restricted`. A hidden service answers 404 to everybody who is neither selected nor planning.

### Staff answers, reminders and calendar

```
GET    /api/v1/my/duties/
GET    /api/v1/my/duties/{session_id}/
PUT    /api/v1/my/duties/{session_id}/response/      # {state: yes|no, reason_category, reason_note, version}

GET    /api/v1/participation/sessions/{id}/staff-responses/
PUT    /api/v1/participation/sessions/{id}/staff-responses/{user_id}/
POST   /api/v1/participation/sessions/{id}/request-response/   # {audience: members|staff}

GET    /api/v1/participation/defaults/
PUT    /api/v1/participation/defaults/{department_id|org}/     # version required, 409 when stale
GET    /api/v1/participation/circles/
POST   /api/v1/participation/circles/
PUT    /api/v1/participation/circles/{id}/

GET    /api/v1/my/calendar/
POST   /api/v1/my/calendar/                          # step-up; the address is returned once
DELETE /api/v1/my/calendar/{id}/
GET    /api/v1/participation/departments/{id}/calendars/            # links of a department for other systems
POST   /api/v1/participation/departments/{id}/calendars/            # step-up; the address is returned once
DELETE /api/v1/participation/departments/{id}/calendars/{link_id}/
GET    /api/v1/calendar/{token}.ics                  # no session; read only; both kinds of address
GET    /api/v1/training/library/{id}/attachments/
POST   /api/v1/training/library/{id}/attachments/
DELETE /api/v1/training/library/{id}/attachments/

POST   /api/v1/training/library/export_blocks/
POST   /api/v1/training/library/import_blocks/

GET    /api/v1/training/library/categories/
POST   /api/v1/training/library/categories/
PATCH  /api/v1/training/library/categories/{id}/
DELETE /api/v1/training/library/categories/{id}/

GET    /api/v1/training/library/tags/
POST   /api/v1/training/library/tags/
DELETE /api/v1/training/library/tags/{id}/
```

## Query Parameters

Common patterns:

```bash
# Filtering
GET /api/v1/members/?status=1&group=2

# Search
GET /api/v1/members/?search=Max

# Ordering
GET /api/v1/members/?ordering=-created_at

# Pagination
GET /api/v1/members/?page=2&page_size=25
GET /api/v1/members/?limit=1000
```

## Error Responses

### 400 Bad Request

```json
{
  "field_name": ["Error message"],
  "non_field_errors": ["General error"]
}
```

### 401 Unauthorized

```json
{
  "detail": "Authentication credentials were not provided."
}
```

### 403 Forbidden

```json
{
  "detail": "You do not have permission to perform this action."
}
```

### 404 Not Found

```json
{
  "detail": "Not found."
}
```
