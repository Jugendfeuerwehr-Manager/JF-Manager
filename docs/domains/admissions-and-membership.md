# Admissions, Membership Movements And The DJF Annual Report

Two apps cover a member's way from the application to the yearly statistics:

- `backend/admissions/` – digital application forms, vouchers, public submission, committee
  decisions, seals and the takeover into the member administration (own navigation group
  "Aufnahme").
- `backend/membership/` – membership movements (joins, stage changes, transfers, exits) and the
  DJF annual report ("Jahresmeldung").

Both build on the privacy module (`privacy.ConsentRecord`, `privacy.ConsentKind`, legal pages,
`Member.left_at`).

## Membership stages and movements

- `members.Status` has a fixed `category` (`applicant`, `trial`, `active`, `passive`, `left`,
  `transferred`), an owning `department` (NULL = central, visible everywhere, editable
  organisation-wide) and a `sort_order`. Departments name stages freely; reports only use the
  category.
- `membership.MembershipEvent` stores one movement per member **and department**: `joined_new`,
  `joined_other_org`, `joined_from_kf`, `stage_changed`, `exit_ea`, `exit_other` (with one of the six
  DJF exit reasons).
- All writes go through `membership.services.lifecycle`: `admit()`, `record_stage_change()`,
  `record_department_changes()`, `record_exit()`. `record_exit()` wraps
  `members.services.membership_leave.record_leave()`, the only writer of `left_at`.
- `POST /api/v1/members/{id}/leave/` accepts optional `kind` and `exit_reason`; creating or editing a
  member logs joins, stage changes and department moves.
- The member form says how its dates count: `join_kind` and `exit_kind`/`exit_reason` are write-only
  fields of `MemberCreateUpdateSerializer`. The viewset takes them (and `left_at`) out before saving
  and calls `lifecycle.record_join_date()` (moves, re-kinds or removes the join logged for the old
  join date) and `lifecycle.sync_exit()` (logs the leave like the leave dialog). Both do nothing for
  older members without logged movements until a kind is chosen or the date changes, and saving the
  form unchanged rewrites nothing. Member and movements are saved in one transaction.
- `GET /api/v1/members/{id}/` returns `movement` (`join_kind`, `exit_kind`, `exit_reason`) to prefill
  the form; `frontend/src/utils/membershipMovements.ts` mirrors the rules and shows before saving
  what will be logged and where it counts.
- Department changes (`record_department_changes()`) are transfers: `joined_other_org` in the new
  department and an exit in the old one. The exit is `exit_ea` when the member afterwards belongs
  only to departments of the kind `EA` (`StatisticsProfile.org_kind`), otherwise `exit_other` without
  a reason. Nothing is logged for former members; undoing a change on the same day removes the
  movement; the first department adopts movements logged without one. The member form saves the leave
  before the department change, so the leave stays with the departments the member had.
- `/api/v1/membership/events/` lists movements and lets editors correct date, kind, reason or note
  and remove wrong joins and exits (member rights; no create; a join stays a join). Correcting the
  date of the member's own join or leave moves `joined` or `left_at` too. The last movement behind
  `joined` or `left_at` cannot be removed.
- `manage.py backfill_membership_events` creates the join for members that only have `joined`.
- `manage.py check_membership_events` lists movements that older versions logged wrongly around
  department changes (`membership/services/event_check.py`); `--fix` repairs them. On a server: `jfctl admin check-memberships [--fix]`. Finalized reports
  stay as they are.

## Application forms

- `AdmissionForm` holds the draft (`draft_schema`), settings and the decision body;
  `AdmissionFormVersion` is the frozen, immutable version applicants fill in.
- `department=NULL` is an organisation form for every department (visible to all, changed only
  with the right organisation-wide). The voucher, or on a public link the applicant's choice among
  `public_departments`, decides where an application goes.
- The API reports `can_edit`, `can_publish` and `can_delete` per form, computed for the form's own
  department (`_has_right_in_department`). The builder follows these flags instead of the role
  context of the department switcher, so a department role sees an organisation form read-only.
- Deleting (`DELETE /admissions/forms/<id>/`, `admissions.services.forms.delete_form`) needs the
  change right in the form's department and is refused once any version has an application; such a
  form is deactivated (`is_active`) instead. Versions and vouchers go with the form. Standard roles
  carry no `delete_*` right, so the change right decides.
- `access`: `voucher` or `public`. Public forms get a `public_slug` (`/aufnahme/f/<slug>`); vouchers
  keep working for them.
- Schema: pages → sections → elements. Element types: inputs (`text`, `textarea`, `number`, `date`, `email`,
  `phone`, `select`, `radio`, `checkbox`, `photo`), content (`heading`, `richtext`, `divider`), legal
  (`legal_ack` → a published `LegalPage`, `consent` → an active `ConsentKind`), `guardians` and
  `signature`. Visibility: `{"age_below": n}` or `{"field": key, "equals": value}`.
- `admissions/field_catalog.py` lists the member and guardian fields a form may fill, plus the
  additional member fields (`member.extra.<key>`, see below). Every data input needs a target so
  no answer is lost on takeover; only required checkboxes (confirmations) stay in the application
  alone. Legal texts, consents (per kind and person) and signatures (per role) occur once per form.
- Organisation forms may only use organisation-wide additional fields; department forms also their
  own department's. Select options of additional fields are copied into the version on publishing.
- `draft_issues` includes what blocks publishing elsewhere (e.g. an unpublished privacy text), so the
  builder's publish dialog lists it before the request fails.
- `admissions/schema.py` holds the rules (drafts must pass `check_structure`, publishing the full
  `check_schema`). Draft rich text is sanitised on save.
- Publishing copies text blocks, the published legal text and the consent wording into the
  version and stores a canonical SHA-256 (`schema_hash`).
- Text blocks are managed under "Aufnahme → Textbausteine" (`views/admissions/TextBlocksView.vue`).
  Changing and deleting needs `admissions.change_admissiontextblock` in the block's department;
  central blocks (`department=NULL`) are visible to every department but only changeable
  organisation-wide. Deleting (preview: `GET /text-blocks/{id}/deletion-impact/`) writes the block's
  text into every draft that points to it; published versions already hold their own copy.
- The builder (`views/admissions/FormBuilderView.vue`) uses no PrimeVue components: own controls on
  the `--jf-*` tokens, drag & drop with interact.js plus click-to-add and arrow buttons. The palette
  offers blocks by destination (member data, additional fields, people & legal, content); used
  single-use blocks are greyed out. Elements are edited inline; consent kinds
  (`privacy/consent-kinds`) and additional fields can be created from modal dialogs.

## Additional member fields

- `members.MemberFieldDefinition` (`department=NULL`: organisation-wide) with `key`, `label`,
  `field_type` (`text`, `textarea`, `number`, `date`, `select`, `checkbox`) and `options`; values live
  in `Member.extra_fields` keyed by `key`. API `GET/POST /api/v1/member-fields/`: every staff account
  reads, writing needs the model rights in the owning department. Key, type and scope are fixed
  after creation; a field with values can only be deactivated.
- `members/services/extra_fields.py` cleans values for the member dialog and the takeover; a member
  carries the fields of the organisation and of its departments. Anonymization clears them.

## Vouchers and the public form

- `AdmissionVoucher`: 12 Crockford Base32 characters (`XXXX-XXXX-XXXX`), only the SHA-256 is stored,
  the code is returned once by `POST /api/v1/admissions/vouchers/`.
- Public links: `GET`/`POST /api/v1/public/admissions/form/<slug>/` with the chosen `department`
  (must be one of the offered ones) and a honeypot field `website`; same throttle as codes.
- The QR code points to `/aufnahme#code=…`; the fragment never reaches the server. The page sends
  the code in the `X-Admission-Code` header to `GET`/`POST /api/v1/public/admissions/`.
- Unknown, used, expired and revoked codes get the same 404 answer; the endpoints are throttled per
  IP (`admission_code`, 10/min) and CSRF-protected.
- Submissions are checked against the published version, images are re-encoded (photo ≤ 1.5 MB,
  scaled down in the browser), the voucher is redeemed under a row lock and the inbox gets an
  `admission_submitted` task.

## Seals

- `admissions/services/seal.py`: canonical JSON → SHA-256 → Ed25519 signature with
  `ADMISSIONS_SEAL_KEY` (derived from `DJANGO_SECRET_KEY` if unset; `jfctl` creates the key on
  install). Each `Seal` stores its public key, so seals made with an earlier key still verify.
- Seals of a subject form a chain (`prev_hash`): submission → decisions (and their revocations,
  see below) → every export. The
  annual report is sealed when finalized.
- Sealed rows (`Application` content, `ApplicationFile`, `AdmissionDecision`, `Seal`) refuse
  changes in `save()`.
- `GET /api/v1/admissions/applications/{id}/verify/` re-checks all seals against the stored data;
  `GET /api/v1/public/admissions/verify/{public_id}/` answers valid/invalid without personal data
  (QR on every PDF).

## Decisions and takeover

- `CommitteeMeeting` and `AdmissionDecision` (`approved`, `rejected`, `deferred`, optional votes).
  Only `submitted` or `deferred` applications can be decided; `POST /meetings/{id}/decide/` decides
  several at once. Right: `admissions.record_decision`.
- Meetings can be changed and deleted with `admissions.change_committeemeeting` in the meeting's
  department (Jugendwart, Abteilungsjugendwart, superuser); deleting uses this change right like
  deleting a form, since standard roles carry no `delete_*` rights. Once a meeting has decisions,
  department, date and protocol reference are part of their seals and stay fixed; body and note
  can still change (`admissions/services/meetings.py`).
- Deleting a meeting with decisions lifts them: each decision is removed, its application returns
  to the status before it (`submitted`, or `deferred` after an earlier deferral) and gets a new
  inbox task, and a `decision_revoked` seal joins the application's chain. That seal points to the
  lifted decision seal (`Seal.revokes`) and covers its content; verification then reports the
  decision seal as `revoked` instead of comparing it with a record that no longer exists.
  `GET /meetings/{id}/deletion-impact/` lists what would be lifted for the confirmation dialog.
  Deleting is refused while an application is already taken over or was decided again later.
- Applications can be deleted (`DELETE /applications/{id}/`, preview in
  `GET /applications/{id}/deletion-impact/`) by whoever holds `admissions.take_over_application`
  in its department (Jugendwart, Abteilungsjugendwart, superuser; not the committee alone). Answers,
  files, decisions and inbox entries go; the voucher stays redeemed, a member created from it stays.
  Seals stay as well: the public check of an old printout answers without comparing content. The
  dialog warns that the signed application is the evidence for the member's consents
  (`admissions/services/removal.py`).
- `POST /applications/{id}/take-over/` (rights `admissions.take_over_application` and
  `members.add_member`) creates the member (mapped fields, photo, status from the form, join date
  from the decision), creates guardians or links chosen existing parents of the department, logs
  `joined_new` and records every consent through `privacy.services.consent.record_consent`
  with the sealed wording and version. Optionally invites the guardians to the portal.

## DJF annual report

- `StatisticsProfile` per department: 21-character DJF organisation id, kind (JF/KF/EA/SO), founding date and
  the stage categories that count as members (default trial + active).
- A move out of a youth department is an `exit_ea` if the member then belongs to an Einsatzabteilung (EA)
  and to no youth department (JF/KF). Other departments (SO, e.g. a marching band) do not matter for this.
- `membership.services.annual_report.compute()` returns the portal fields: members at 31.12. by
  m/w/d, joins (new, other organisation, children's brigade), exits (Einsatzabteilung, other + six
  reasons), age structure (under 5, 5–18, over 18). Supervisors and under-27s in the Einsatzabteilung are entered by hand.
- Activities come from the service book: `Service.report_category` (blank = undecided) says what a
  service counts as, `Service.report_topics` which yes/no questions it answers.
  `membership.services.report_activities` holds the rows of the portal tabs "Aktivitäten" and
  "Aktivitäten Anzahl"; a value entered by hand wins over the computed one.
  `servicebook.report_services` decides which services count: begun, not cancelled, not restricted.
- The preference `modules__annual_report_enabled` switches the module off for the organisation.
  `membership.module.AnnualReportModuleMixin` then answers 403 on the endpoints below; the frontend
  hides everything about the statistics (`useAnnualReportModule`). Data stays.
- `left_at` belongs to the member, movements belong to a department. `_Periods` combines them into the
  periods a member belonged to *this* department, with at most one join and one exit each: a leave
  after an earlier move counts only in the last department, opposite movements of the same day cancel
  out, and a leave logged in another department supplies its kind and reason. An exit of a member who
  still belongs to the department is not counted but listed as a warning, as are a gone stage without
  a leave date and moves into another department without a reason.
- `movement_details` traces every movement row to its members (date, gender, logged movement or
  only a bare date). It is part of the preview only; `finalize()` drops it, so the sealed snapshot
  keeps numbers, not names. The view shows it in the tab "Nachweis".
- Plausibility like the portal: members = sum of the age structure, previous year + joins − exits
  = members, reasons = other exits. Warnings list members without gender, birthday or exit reason.
- The previous year comes from the finalized report when there is one. Finalizing is possible after
  the reference date and seals the numbers. Anonymized members still count; their age comes from
  the birth year. Erased members are missing from later calculations.
- Endpoints under `/api/v1/membership/annual-reports/`: `preview`, `manual`, `finalize`, `export`
  (xlsx, audited), `slides` (POST, pptx, audited); profiles under `/api/v1/membership/statistics-profiles/`.
- `slides` builds the talk about the year: `annual_slides.py` decides what is said,
  `annual_slides_design.py` holds theme (derived from the brand colour), layouts and native charts,
  `annual_slides_graphics.py` turns the line art of the website (`slide_graphics/*.svg`) into shapes in
  theme colours. The browser sends the organisation's logo along, because the server knows only its
  address and does not fetch it.
  It needs `view_annualreport`; attendance and qualifications join in only with the caller's rights in
  that department. The file is shown to an audience, so it carries sums only: no names, no exit
  reasons, no ages by gender and no count of "divers"; restricted services are left out.

## Rights

See `docs/planning/role-permission-manifest.md`: blocks `admission_editor`, `admission_committee`
and `annual_reporter` (part of the Jugendwart roles, template version 9). Existing installations
see the newer template version in the role templates and can adopt it there.
