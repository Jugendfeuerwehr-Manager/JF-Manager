"""Staff API for the participation of a planned service (PART-01.3)."""

import re
from datetime import timedelta

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ParseError, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from departments.role_assignments import scoped_permission
from members.models import Member
from portal.permissions import StaffAccountRequired
from training.api.permissions import can_manage_training_department
from training.models import TrainingSession
from training.visibility import visible_sessions

from . import assignment, audience, changes, service, signals, slots, states
from .attendance_counts import attendance_counts
from .defaults import clean_reminders
from .eligibility import neutral_audience_notice
from .models import Mode, Registration, RegistrationEvent, RegistrationSeen, Slot, StaffResponse, WaitlistMode
from .rules import Names, summarize, validate_rule
from .service import ParticipationError
from .staff_responses import effective_reminders, staff_deadline
from .views import MAX_TARGET, target_members

HTML_TAG = re.compile(r"<[^>]*>")


def error_response(error):
    return Response(error.payload(), status=error.status)


def display_state(mode, registration):
    if registration is not None:
        return registration.state
    return "expected" if mode == Mode.OPT_OUT else "no_response"


def load_session(pk, user):
    """404 also for a hidden service the user must not know about (issue #57)."""
    sessions = visible_sessions(user, TrainingSession.objects.select_related("department", "created_by"))
    return get_object_or_404(sessions, pk=pk)


def can_manage(user, session):
    return can_manage_training_department(user, session.department_id)


def can_view(user, session):
    if can_manage(user, session):
        return True
    return session.status != TrainingSession.Status.DRAFT and scoped_permission(
        user, "training.view_trainingsession", session.department_id
    )


def can_read_notes(user, session):
    """D4: the short free text is for the responsible staff only."""
    return can_manage(user, session) or session.created_by_id == user.id


class StaffView(APIView):
    permission_classes = [StaffAccountRequired, IsAuthenticated]

    def session_for(self, request, pk, *, write):
        session = load_session(pk, request.user)
        allowed = can_manage(request.user, session) if write else can_view(request.user, session)
        if not allowed:
            raise PermissionDenied("Keine Berechtigung für diesen Dienst.")
        return session


# ---------------------------------------------------------------- configuration

MAX_SLOTS = 30


def no_markup(value):
    if HTML_TAG.search(value):
        raise serializers.ValidationError("Nur Klartext, keine HTML-Auszeichnung.")
    return value


class SlotInput(serializers.Serializer):
    id = serializers.IntegerField(required=False, allow_null=True)
    label = serializers.CharField(max_length=80, trim_whitespace=True, validators=[no_markup])
    min = serializers.IntegerField(min_value=0, max_value=500)
    max = serializers.IntegerField(min_value=1, max_value=500)
    rule = serializers.JSONField(required=False, allow_null=True)

    def validate_rule(self, value):
        if not value:
            return {}
        errors = validate_rule(value)
        if errors:
            raise serializers.ValidationError(errors)
        return value

    def validate(self, attrs):
        if attrs["min"] > attrs["max"]:
            raise serializers.ValidationError({"min": "Mindestens darf nicht größer als die Zahl der Plätze sein."})
        return attrs


DEADLINES = ("registration_opens_at", "registration_closes_at", "cancellation_closes_at")


class ConfigSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=Mode.choices, required=False)
    portal_visible = serializers.BooleanField(required=False)
    public_note = serializers.CharField(max_length=1000, allow_blank=True, required=False, trim_whitespace=True)
    registration_opens_at = serializers.DateTimeField(allow_null=True, required=False)
    registration_closes_at = serializers.DateTimeField(allow_null=True, required=False)
    cancellation_closes_at = serializers.DateTimeField(allow_null=True, required=False)
    max_participants = serializers.IntegerField(min_value=1, max_value=10000, allow_null=True, required=False)
    min_participants = serializers.IntegerField(min_value=0, max_value=10000, allow_null=True, required=False)
    waitlist_mode = serializers.ChoiceField(choices=WaitlistMode.choices, required=False)
    eligibility = serializers.JSONField(required=False, allow_null=True)
    extra_places = serializers.IntegerField(min_value=0, max_value=500, allow_null=True, required=False)
    # Issue #57: who is asked, who may know the service, and its reminders (null = defaults).
    restricted = serializers.BooleanField(required=False)
    staff_request = serializers.BooleanField(allow_null=True, required=False)
    staff_circles = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=50, required=False)
    staff_users = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=200, required=False)
    staff_response_closes_at = serializers.DateTimeField(allow_null=True, required=False)
    reminders = serializers.JSONField(allow_null=True, required=False)
    slots = SlotInput(many=True, required=False)
    revision = serializers.IntegerField(min_value=0)

    def validate_slots(self, value):
        if len(value) > MAX_SLOTS:
            raise serializers.ValidationError(f"Höchstens {MAX_SLOTS} Positionen.")
        seen = set()
        for item in value:
            key = item["label"].casefold()
            if key in seen:
                raise serializers.ValidationError(f"Die Position „{item['label']}“ ist doppelt.")
            seen.add(key)
        return value

    def validate_reminders(self, value):
        if value is None:
            return None
        if not isinstance(value, dict) or set(value) != {"open", "start"}:
            raise serializers.ValidationError("Erwartet werden die Reihen „open“ und „start“.")
        try:
            return {series: clean_reminders(hours) for series, hours in value.items()}
        except ValueError as error:
            raise serializers.ValidationError(str(error)) from error

    def validate_restricted(self, value):
        session = self.context["session"]
        if not value or session.restricted:
            return value
        if Registration.objects.filter(session=session, state__in=changes.ACTIVE).exists():
            raise serializers.ValidationError(
                "Mitglieder sind schon gemeldet; ein Dienst mit Meldungen lässt sich nicht verbergen."
            )
        return value

    def validate_public_note(self, value):
        if HTML_TAG.search(value):
            raise serializers.ValidationError("Nur Klartext, keine HTML-Auszeichnung.")
        return value

    def validate_eligibility(self, value):
        if not value:
            return {}
        errors = validate_rule(value)
        if errors:
            raise serializers.ValidationError(errors)
        return value

    def validate(self, attrs):
        current = self.context["participation"]
        start = service.session_start(self.context["session"])

        def pick(name):
            return attrs[name] if name in attrs else getattr(current, name)

        mode = pick("mode")
        if mode == Mode.OPT_OUT and attrs.get("slots"):
            raise serializers.ValidationError(
                {
                    "slots": "Im Modus „Abmeldung“ gibt es keine Positionen (Positionen setzen Anmeldung oder Zuteilung voraus)."
                }
            )
        with_slots = bool(attrs["slots"]) if "slots" in attrs else current.pk is not None and current.slots.exists()
        if with_slots:
            # The maximum is derived from the positions (concept 4.7); a sent value is ignored.
            attrs.pop("max_participants", None)
        if "max_participants" in attrs:
            sent_max = attrs["max_participants"]
        else:
            sent_max = None if with_slots else current.max_participants
        if mode == Mode.OPT_OUT and sent_max is not None:
            raise serializers.ValidationError(
                {
                    "max_participants": "Im Modus „Abmeldung“ gibt es keine Höchstzahl (Wartelisten setzen Anmeldung voraus)."
                }
            )
        low, high = pick("min_participants"), pick("max_participants")
        if not with_slots and low is not None and high is not None and low > high:
            raise serializers.ValidationError(
                {"min_participants": "Die Mindestzahl darf die Höchstzahl nicht überschreiten."}
            )
        opens, closes = pick("registration_opens_at"), pick("registration_closes_at")
        if opens is not None and closes is not None and opens > closes:
            raise serializers.ValidationError(
                {"registration_opens_at": "Die Anmeldung muss vor dem Anmeldeschluss beginnen."}
            )
        for name in (*DEADLINES, "staff_response_closes_at"):
            value = pick(name)
            if value is not None and value > start:
                raise serializers.ValidationError({name: "Fristen müssen vor dem Beginn des Dienstes liegen."})
        return attrs


CONFIG_FIELDS = (
    "mode",
    "portal_visible",
    "public_note",
    "registration_opens_at",
    "registration_closes_at",
    "cancellation_closes_at",
    "max_participants",
    "min_participants",
    "waitlist_mode",
    "eligibility",
    "extra_places",
    "staff_request",
    "staff_response_closes_at",
    "reminders",
)


def slot_payload(slot, held):
    return {
        "id": slot.pk,
        "label": slot.label,
        "min": slot.min_count,
        "max": slot.max_count,
        "rule": slot.rule or {},
        "rule_summary": summarize(slot.rule, Names.for_rule(slot.rule)) if slot.rule else None,
        "position": slot.position,
        "seated": held.get(slot.pk, 0),
    }


def seated_held(session):
    return slots.held_by_slot(Registration.objects.filter(session=session, state__in=service.SEATED).only("slot_id"))


def config_payload(session, participation):
    due = service.deadlines(session, participation)
    rule = participation.eligibility
    positions = slots.slots_for(participation)
    held = seated_held(session) if participation.pk else {}
    defaults = service.effective_defaults(session.department_id)
    body = {name: getattr(participation, name) for name in CONFIG_FIELDS}
    saved = participation.pk is not None
    body.update(
        restricted=session.restricted,
        staff_circles=sorted(participation.staff_circles.values_list("pk", flat=True)) if saved else [],
        staff_users=sorted(participation.staff_users.values_list("pk", flat=True)) if saved else [],
        staff_requested_at=participation.staff_requested_at,
    )
    body.update(
        slots=[slot_payload(slot, held) for slot in positions],
        capacity=slots.capacity(participation, positions),
        template_source=(
            {"id": participation.template_source_id, "name": participation.template_source.name}
            if participation.template_source_id
            else None
        ),
        staffing=slots.staffing(participation, positions, held, seated=sum(held.values())),
        revision=participation.revision,
        response_requested_at=participation.response_requested_at,
        session=session.pk,
        department=session.department_id,
        effective={
            "start": due.start,
            "registration_opens_at": due.opens_at,
            "registration_closes_at": due.registration_closes_at,
            "cancellation_closes_at": due.cancellation_closes_at,
            "staff_request": audience.wants_staff_answers(participation, defaults),
            "staff_response_closes_at": staff_deadline(session, participation, defaults),
            "reminders": effective_reminders(participation, defaults),
        },
        defaults=defaults,
        eligibility_summary=summarize(rule, Names.for_rule(rule)) if rule else None,
        audience_notice=neutral_audience_notice(rule) if rule else None,
    )
    return body


class SessionConfigView(StaffView):
    def get(self, request, session_id):
        session = self.session_for(request, session_id, write=False)
        participation, _ = service.participation_for(session)
        return Response(config_payload(session, participation))

    def put(self, request, session_id):
        self.session_for(request, session_id, write=True)
        with transaction.atomic():
            # Lock only the session row: PostgreSQL rejects FOR UPDATE on the nullable side of an outer join.
            session = (
                TrainingSession.objects.select_for_update(of=("self",)).select_related("department").get(pk=session_id)
            )
            participation, _ = service.participation_for(session)
            serializer = ConfigSerializer(
                data=request.data, context={"participation": participation, "session": session}
            )
            serializer.is_valid(raise_exception=True)
            data = dict(serializer.validated_data)
            revision = data.pop("revision")
            slot_items = data.pop("slots", None)
            staff = {name: data.pop(name) for name in ("staff_circles", "staff_users", "restricted") if name in data}
            if revision != participation.revision:
                error = ParticipationError(
                    "stale",
                    "Die Konfiguration wurde inzwischen geändert.",
                    status=409,
                    current=config_payload(session, participation),
                )
                return error_response(error)
            previous_mode = participation.mode
            asked_before = audience.asked_ids(session, participation)
            if "eligibility" in data and data["eligibility"] is None:
                data["eligibility"] = {}
            for name, value in data.items():
                setattr(participation, name, value)
            if participation.mode == Mode.OPT_OUT:
                participation.max_participants = None
                participation.extra_places = None
                slot_items = []
            participation.revision += 1
            participation.save()
            apply_staff_settings(session, participation, staff, asked_before)
            if slot_items is not None:
                sync_slots(session, participation, slot_items, force=participation.mode == Mode.OPT_OUT)
            positions = slots.slots_for(participation)
            if positions:
                participation.max_participants = slots.capacity(participation, positions)
                participation.save(update_fields=["max_participants", "updated_at"])
            elif participation.extra_places is not None:
                participation.extra_places = None
                participation.save(update_fields=["extra_places", "updated_at"])
            changes.apply_mode_change(session, previous_mode, participation)
            service.promote_waitlist(session, participation)
        return Response(config_payload(session, participation))


def apply_staff_settings(session, participation, staff, asked_before):
    """Audience and visibility (issue #57); people added to a published service are asked at once."""
    if "staff_circles" in staff or "staff_users" in staff:
        circles = staff.get("staff_circles", participation.staff_circles.values_list("pk", flat=True))
        users = staff.get("staff_users")
        if users is None:
            # Accounts that left the department since are dropped instead of blocking the form.
            users = audience.department_staff(session.department_id).filter(pk__in=participation.staff_users.all())
            users = users.values_list("pk", flat=True)
        circles, users = audience.clean_selection(session.department_id, circles, users)
        audience.set_selection(participation, circles=circles, users=users)
    opened = session.restricted and staff.get("restricted") is False
    if "restricted" in staff:
        audience.set_restricted(session, staff["restricted"])
    published = session.status == TrainingSession.Status.PUBLISHED and timezone.now() < service.session_start(session)
    if not published:
        return
    added = sorted(audience.asked_ids(session, participation) - asked_before)
    if added:
        transaction.on_commit(
            lambda: signals.staff_asked.send(sender=TrainingSession, session=session, user_ids=added, reason="added")
        )
    if opened and participation.portal_visible:
        # Members hear of the service only now; its staff was asked before.
        transaction.on_commit(
            lambda: signals.session_published.send(sender=TrainingSession, session=session, members_only=True)
        )


def sync_slots(session, participation, items, *, force=False):
    """Replace the positions with ``items`` (kept by id, new ones created, missing ones removed).

    A position may not lose places that are taken: removing it or lowering its maximum below the
    number of people holding it is refused with a field error (``force`` skips this for opt-out,
    where positions do not exist, D5).
    """
    existing = {slot.pk: slot for slot in participation.slots.all()}
    held = seated_held(session)
    errors = {}
    keep = set()
    for index, item in enumerate(items):
        slot = existing.get(item.get("id")) if item.get("id") else None
        if item.get("id") and slot is None:
            errors[f"slots[{index}].id"] = "Unbekannte Position."
            continue
        if slot is not None:
            keep.add(slot.pk)
            if not force and held.get(slot.pk, 0) > item["max"]:
                errors[f"slots[{index}].max"] = (
                    f"„{slot.label}“ ist bereits mit {held[slot.pk]} Personen besetzt; erst umbesetzen oder abmelden."
                )
    for pk, slot in existing.items():
        if pk not in keep and held.get(pk, 0) and not force:
            errors["slots"] = f"„{slot.label}“ ist noch besetzt und kann nicht entfernt werden."
    if errors:
        raise serializers.ValidationError(errors)
    Slot.objects.filter(participation=participation).exclude(pk__in=keep).delete()
    for index, item in enumerate(items):
        values = {
            "label": item["label"],
            "min_count": item["min"],
            "max_count": item["max"],
            "rule": item.get("rule") or {},
            "position": index,
        }
        if item.get("id"):
            Slot.objects.filter(pk=item["id"]).update(**values)
        else:
            Slot.objects.create(participation=participation, **values)


# ---------------------------------------------------------------- registrations


def registration_payload(
    member, registration, mode, result, *, notes, position, in_target=True, group_ids=None, asked_as_staff=False
):
    """``group_ids`` from a list caller's single query; one member alone looks its groups up."""
    if group_ids is None:
        group_ids = sorted(member.groups.values_list("pk", flat=True))
    body = {
        "member_id": member.pk,
        "name": member.name,
        "lastname": member.lastname,
        "group_ids": group_ids,
        "in_target": in_target,
        # The person answers as staff (issue #57) and is not expected as a participant too.
        "asked_as_staff": asked_as_staff,
        "state": display_state(mode, registration),
        "waitlist_position": position,
        "eligibility": {"ok": True, "reasons": []} if result is None else {"ok": result.ok, "reasons": result.reasons},
        "registration": None,
    }
    if registration is not None:
        body["registration"] = {
            "version": registration.version,
            "reason_category": registration.reason_category,
            "reason_note": registration.reason_note if notes else None,
            "source": registration.source,
            "late": registration.late,
            "conflict": registration.conflict,
            "conflict_reasons": registration.conflict_reasons,
            "state_changed_at": registration.state_changed_at,
            "slot": registration.slot_id,
            "preferred_slot": registration.preferred_slot_id,
        }
    return body


def counts_for(mode, participation, rows):
    counts = {state: 0 for state in Registration.State.values}
    counts.update(expected=0, no_response=0, conflicts=0, late=0)
    for row in rows:
        if row["registration"] is None and (row["asked_as_staff"] or not row["in_target"]):
            continue
        key = row["state"]
        counts[key] += 1
        if row["registration"]:
            counts["conflicts"] += row["registration"]["conflict"]
            counts["late"] += row["registration"]["late"]
    seated = counts["registered"] + counts["assigned"]
    counts.update(
        seated=seated,
        max_participants=participation.max_participants,
        min_participants=participation.min_participants,
        free=None if participation.max_participants is None else max(participation.max_participants - seated, 0),
    )
    return counts


def build_rows(session, participation, user):
    members = target_members(session)
    members = list(members) if members is not None else []
    truncated = len(members) > MAX_TARGET
    members = members[:MAX_TARGET]
    registrations = {r.member_id: r for r in Registration.objects.filter(session=session)}
    target_ids = {m.pk for m in members}
    extra = Member.objects.filter(pk__in=[pk for pk in registrations if pk not in target_ids]).order_by(
        "lastname", "name", "pk"
    )
    results = service.eligibility_for(session, participation, [m.pk for m in members])
    waiting = sorted(
        (r for r in registrations.values() if r.state == Registration.State.WAITLISTED),
        key=lambda r: (r.state_changed_at, r.pk),
    )
    positions = {r.member_id: i for i, r in enumerate(waiting, start=1)}
    notes = can_read_notes(user, session)
    extra = list(extra)
    group_ids = {}
    for member_id, group_id in Member.groups.through.objects.filter(
        member_id__in=[m.pk for m in members + extra]
    ).values_list("member_id", "group_id"):
        group_ids.setdefault(member_id, []).append(group_id)
    as_staff = audience.members_asked_as_staff(session, [m.pk for m in members + extra], participation)
    rows = []
    for member, in_target in [(m, True) for m in members] + [(m, False) for m in extra]:
        registration = registrations.get(member.pk)
        rows.append(
            registration_payload(
                member,
                registration,
                participation.mode,
                results.get(member.pk),
                notes=notes,
                position=positions.get(member.pk),
                in_target=in_target,
                group_ids=sorted(group_ids.get(member.pk, [])),
                asked_as_staff=member.pk in as_staff,
            )
        )
    return rows, truncated


class SessionRegistrationsView(StaffView):
    def get(self, request, session_id):
        session = self.session_for(request, session_id, write=False)
        participation, _ = service.participation_for(session)
        rows, truncated = build_rows(session, participation, request.user)
        due = service.deadlines(session, participation)
        positions = slots.slots_for(participation)
        held = seated_held(session) if participation.pk else {}
        return Response(
            {
                "session": {
                    "id": session.pk,
                    "title": session.title,
                    "date": session.date,
                    "start_time": session.start_time,
                    "status": session.status,
                },
                "mode": participation.mode,
                "revision": participation.revision,
                "deadlines": {
                    "registration_opens_at": due.opens_at,
                    "registration_closes_at": due.registration_closes_at,
                    "cancellation_closes_at": due.cancellation_closes_at,
                },
                "counts": counts_for(participation.mode, participation, rows),
                "slots": [slot_payload(slot, held) for slot in positions],
                "extra_places": participation.extra_places if positions else None,
                "staffing": slots.staffing(participation, positions, held, seated=sum(held.values())),
                "truncated": truncated,
                "members": rows,
            }
        )


class RegistrationInput(serializers.Serializer):
    target = serializers.ChoiceField(choices=states.TARGETS)
    reason_category = serializers.CharField(allow_blank=True, required=False, default="", max_length=12)
    reason_note = serializers.CharField(allow_blank=True, required=False, default="", max_length=200)
    version = serializers.IntegerField(min_value=0, required=False, allow_null=True, default=None)
    accept_waitlist = serializers.BooleanField(required=False, default=True)
    # Position asked for (Anmeldung) or wished (Zuteilung, Q3); null = any suitable position.
    slot = serializers.IntegerField(min_value=1, required=False, allow_null=True, default=None)


class MemberRegistrationView(StaffView):
    def put(self, request, session_id, member_id):
        session = self.session_for(request, session_id, write=True)
        member = Member.objects.filter(pk=member_id).first()
        if member is None:
            raise NotFound("Person nicht gefunden.")
        data = RegistrationInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        try:
            registration, changed, _plan = service.set_registration(
                session.pk,
                member.pk,
                values["target"],
                actor=request.user,
                source=Registration.Source.STAFF,
                reason_category=values["reason_category"],
                reason_note=values["reason_note"],
                version=values["version"],
                accept_waitlist=values["accept_waitlist"],
                slot=values["slot"],
            )
        except ParticipationError as error:
            return error_response(error)
        participation, _ = service.participation_for(session)
        body = registration_payload(
            member,
            registration,
            participation.mode,
            None,
            notes=can_read_notes(request.user, session),
            position=service.waitlist_position(registration),
        )
        body["changed"] = changed
        return Response(body, status=status.HTTP_200_OK)


# ---------------------------------------------------------------- asking for a response (NOTIF-02.3)

REQUEST_INTERVAL = timedelta(hours=1)


def asked_recently(last, now):
    if last is None or now - last >= REQUEST_INTERVAL:
        return None
    local = timezone.localtime(last).strftime("%H:%M")
    return ParticipationError(
        "too_soon", f"Um {local} Uhr wurde bereits um Rückmeldung gebeten; bitte später erneut.", status=429
    )


class ResponseRequestView(StaffView):
    """Ask target people without a response by portal notice, e-mail and push (NOTIF-02.3).

    Only people without any registration who meet the requirements are asked; people
    without a portal account are counted so staff can ask them in person or on paper.
    """

    def post(self, request, session_id):
        self.session_for(request, session_id, write=True)
        if request.data.get("audience", "members") == "staff":
            return self.ask_staff(session_id)
        from notifications.producers import accounts_for_member

        now = timezone.now()
        with transaction.atomic():
            session = TrainingSession.objects.select_for_update(of=("self",)).get(pk=session_id)
            participation, persisted = service.participation_for(session)
            if session.status != TrainingSession.Status.PUBLISHED:
                return error_response(ParticipationError("not_open", "Der Dienst ist nicht veröffentlicht."))
            if not participation.portal_visible:
                return error_response(ParticipationError("not_open", "Der Dienst ist im Portal nicht sichtbar."))
            if now >= service.session_start(session):
                return error_response(ParticipationError("deadline_passed", "Der Dienst hat bereits begonnen."))
            too_soon = asked_recently(participation.response_requested_at, now)
            if too_soon:
                return error_response(too_soon)
            members = target_members(session)
            members = list(members) if members is not None else []
            answered = set(Registration.objects.filter(session=session).values_list("member_id", flat=True))
            members = [m for m in members if m.pk not in answered]
            as_staff = audience.members_asked_as_staff(session, [m.pk for m in members], participation)
            members = [m for m in members if m.pk not in as_staff]
            results = service.eligibility_for(session, participation, [m.pk for m in members])
            members = [m for m in members if results.get(m.pk) is None or results[m.pk].ok]
            reachable = [m for m in members if accounts_for_member(m)]
            if not persisted:
                participation.revision = 1
            participation.response_requested_at = now
            participation.save()
            ids = [m.pk for m in reachable]
            if ids:
                from .signals import response_requested

                transaction.on_commit(
                    lambda: response_requested.send(sender=TrainingSession, session=session, member_ids=ids)
                )
        return Response(
            {
                "asked": len(reachable),
                "without_account": len(members) - len(reachable),
                "response_requested_at": now,
            }
        )

    def ask_staff(self, session_id):
        """Ask the staff who have not answered yet (issue #57); own hourly limit."""
        now = timezone.now()
        with transaction.atomic():
            session = TrainingSession.objects.select_for_update(of=("self",)).get(pk=session_id)
            participation, persisted = service.participation_for(session)
            if session.status != TrainingSession.Status.PUBLISHED:
                return error_response(ParticipationError("not_open", "Der Dienst ist nicht veröffentlicht."))
            if now >= service.session_start(session):
                return error_response(ParticipationError("deadline_passed", "Der Dienst hat bereits begonnen."))
            defaults = service.effective_defaults(session.department_id)
            if not audience.wants_staff_answers(participation, defaults):
                return error_response(
                    ParticipationError("not_open", "Betreuende werden für diesen Dienst nicht um Rückmeldung gebeten.")
                )
            too_soon = asked_recently(participation.staff_requested_at, now)
            if too_soon:
                return error_response(too_soon)
            answered = set(StaffResponse.objects.filter(session=session).values_list("user_id", flat=True))
            ids = sorted(audience.asked_ids(session, participation, defaults) - answered)
            if not persisted:
                participation.revision = 1
            participation.staff_requested_at = now
            participation.save()
            if ids:
                transaction.on_commit(
                    lambda: signals.staff_asked.send(
                        sender=TrainingSession, session=session, user_ids=ids, reason="asked"
                    )
                )
        return Response({"asked": len(ids), "without_account": 0, "response_requested_at": now})


# ---------------------------------------------------------------- new responses (NOTIF-02.3)

MAX_NEWS_IDS = 500
# Counting needs a few queries per service; the calendar asks in portions.
MAX_COUNT_IDS = 60
NOTICE_KINDS = ("reg_received", "reg_cancelled", "staff_response")


def new_responses(user, sessions):
    """``{session_id: n}``: responses by others after the user last opened the registrations."""
    seen = dict(RegistrationSeen.objects.filter(user=user, session__in=sessions).values_list("session_id", "seen_at"))
    events = (
        RegistrationEvent.objects.filter(registration__session__in=sessions)
        .exclude(via="system")
        .exclude(actor=user)
        .values_list("registration__session_id", "at")
    )
    answers = (
        StaffResponse.objects.filter(session__in=sessions)
        .exclude(created_by=user)
        .values_list("session_id", "responded_at")
    )
    counts = {}
    for session_id, at in [*events, *answers]:
        if session_id not in seen or at > seen[session_id]:
            counts[session_id] = counts.get(session_id, 0) + 1
    return counts


def session_ids(request, limit):
    """``?ids=1,2,3`` of a list endpoint."""
    try:
        ids = sorted({int(value) for value in request.query_params.get("ids", "").split(",") if value.strip()})
    except ValueError as error:
        raise ParseError("Ungültige Dienstliste.") from error
    if len(ids) > limit:
        raise ParseError(f"Höchstens {limit} Dienste.")
    return ids


class AttendanceCountsView(StaffView):
    """Expected participants and missing answers per service for the exercise list (``?ids=1,2,3``).

    Services the account may not view are left out, like in the list of new responses.
    """

    def get(self, request):
        ids = session_ids(request, MAX_COUNT_IDS)
        sessions = visible_sessions(request.user, TrainingSession.objects.filter(pk__in=ids, restricted=False))
        sessions = [s for s in sessions.prefetch_related("groups") if can_view(request.user, s)]
        return Response({"sessions": {str(pk): body for pk, body in attendance_counts(sessions).items()}})


class NewResponsesView(StaffView):
    """Number of new responses per service for the calendar and the planner (``?ids=1,2,3``)."""

    def get(self, request):
        ids = session_ids(request, MAX_NEWS_IDS)
        today = timezone.localdate()
        sessions = [
            session
            for session in visible_sessions(
                request.user, TrainingSession.objects.filter(pk__in=ids, date__gte=today)
            ).annotate(responses=Count("registrations", distinct=True) + Count("staff_responses", distinct=True))
            if session.responses and can_view(request.user, session)
        ]
        counts = new_responses(request.user, sessions)
        return Response({"sessions": {str(pk): n for pk, n in counts.items()}})


class RegistrationsSeenView(StaffView):
    """Mark the registrations of a service as seen; also reads its registration notices in the inbox."""

    def post(self, request, session_id):
        session = self.session_for(request, session_id, write=False)
        from notifications.models import InboxRecipient

        now = timezone.now()
        RegistrationSeen.objects.update_or_create(user=request.user, session=session, defaults={"seen_at": now})
        InboxRecipient.objects.filter(
            user=request.user,
            read_at__isnull=True,
            item__item_type="notice",
            item__kind__in=NOTICE_KINDS,
            item__object_type="training.trainingsession",
            item__object_id=session.pk,
        ).update(read_at=now)
        return Response({"seen_at": now})


# ---------------------------------------------------------------- assignment board (PART-04.4)


class AssignmentInput(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    draft = serializers.DictField(child=serializers.JSONField(), required=False, default=dict)


class PublishInput(serializers.Serializer):
    revision = serializers.IntegerField(min_value=0)
    keep_open = serializers.BooleanField(required=False, default=False)


class AssignmentView(StaffView):
    def get(self, request, session_id):
        session = self.session_for(request, session_id, write=False)
        participation, _ = service.participation_for(session)
        return Response(assignment.board(session, participation))

    def put(self, request, session_id):
        session = self.session_for(request, session_id, write=True)
        data = AssignmentInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            body = assignment.save_draft(session.pk, data.validated_data["draft"], data.validated_data["revision"])
        except ParticipationError as error:
            return error_response(error)
        return Response(body)


class AssignmentPublishView(StaffView):
    def post(self, request, session_id):
        session = self.session_for(request, session_id, write=True)
        data = PublishInput(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            body = assignment.publish(
                session.pk,
                data.validated_data["revision"],
                actor=request.user,
                keep_open=data.validated_data["keep_open"],
            )
        except ParticipationError as error:
            return error_response(error)
        return Response(body)
