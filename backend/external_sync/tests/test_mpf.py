import base64
import json
import tempfile

from asgiref.testing import ApplicationCommunicator
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from departments.models import Department, UserDepartmentRole
from external_sync.models import ConnectorDevice, EnrollmentToken, SyncBinding, SyncJob, SyncOutboxEvent
from external_sync.mpf.apply import ApplyError, apply_delete, apply_upsert, ensure_department, snapshot
from external_sync.mpf.enrollment import EnrollmentError, create_enrollment_token, enroll
from external_sync.mpf.gateway_auth import ConnectorCertMiddleware, _cert_from_scope, _device_for_cert
from external_sync.mpf.origin import sync_origin
from members.models import Member

User = get_user_model()
_CA_DIR = tempfile.mkdtemp(prefix="jfm-connector-ca-test-")


class WebsocketCommunicator(ApplicationCommunicator):
    """Schlanker Ersatz für channels.testing.WebsocketCommunicator (dessen Paket daphne voraussetzt)."""

    def __init__(self, application, path, extensions):
        scope = {"type": "websocket", "path": path, "headers": [], "subprotocols": [], "extensions": extensions}
        super().__init__(application, scope)

    async def connect(self, timeout=2):
        await self.send_input({"type": "websocket.connect"})
        response = await self.receive_output(timeout)
        if response["type"] == "websocket.close":
            return False, response.get("code", 1000)
        return True, None

    async def send_json_to(self, data):
        await self.send_input({"type": "websocket.receive", "text": json.dumps(data)})

    async def receive_json_from(self, timeout=2):
        response = await self.receive_output(timeout)
        return json.loads(response["text"])

    async def disconnect(self, code=1000, timeout=2):
        await self.send_input({"type": "websocket.disconnect", "code": code})
        await self.wait(timeout)


def make_csr():
    key = ec.generate_private_key(ec.SECP256R1())
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ignored")]))
        .sign(key, hashes.SHA256())
    )
    return key, csr.public_bytes(serialization.Encoding.PEM).decode()


def make_job(**kwargs):
    return SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MPF, **kwargs)


@override_settings(CONNECTOR_CA_DIR=_CA_DIR)
class EnrollmentTests(TestCase):
    def setUp(self):
        self.job = make_job()

    def test_enroll_issues_certificate_and_consumes_token(self):
        token, record = create_enrollment_token(self.job)
        _, csr = make_csr()
        result = enroll(token, csr, "Wache")
        device = ConnectorDevice.objects.get(pk=result["device_id"])
        cert = x509.load_pem_x509_certificate(result["certificate"].encode())
        self.assertEqual(device.job, self.job)
        self.assertEqual(cert.fingerprint(hashes.SHA256()).hex(), device.cert_fingerprint)
        self.assertIn("BEGIN CERTIFICATE", result["ca_certificate"])
        record.refresh_from_db()
        self.assertIsNotNone(record.used_at)
        with self.assertRaises(EnrollmentError):
            enroll(token, make_csr()[1], "Zweitgerät")

    def test_expired_or_wrong_token_is_rejected(self):
        token, record = create_enrollment_token(self.job)
        record.expires_at = timezone.now() - timezone.timedelta(seconds=1)
        record.save()
        with self.assertRaises(EnrollmentError):
            enroll(token, make_csr()[1], "x")
        with self.assertRaises(EnrollmentError):
            enroll("falsch", make_csr()[1], "x")
        self.assertFalse(ConnectorDevice.objects.exists())

    def test_invalid_csr_is_rejected_without_consuming_token(self):
        token, record = create_enrollment_token(self.job)
        with self.assertRaises(EnrollmentError):
            enroll(token, "kein csr", "x")
        record.refresh_from_db()
        self.assertIsNone(record.used_at)

    def test_token_only_for_mpf_jobs(self):
        spond = SyncJob.objects.create(name="Spond", provider=SyncJob.Provider.SPOND)
        with self.assertRaises(EnrollmentError):
            create_enrollment_token(spond)


@override_settings(CONNECTOR_CA_DIR=_CA_DIR)
class ConnectorApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.job = make_job()
        self.department = Department.objects.create(name="Nord", code="nord")
        self.other_department = Department.objects.create(name="Süd", code="sued")
        self.department_job = make_job(scope=SyncJob.Scope.DEPARTMENT, department=self.department)
        self.admin = User.objects.create_user(username="sync_admin", password="x")
        self.admin.user_permissions.add(
            Permission.objects.get(codename="can_access_all_departments"),
            *Permission.objects.filter(
                content_type__app_label="external_sync", codename__in=["view_syncjob", "change_syncjob"]
            ),
        )
        self.viewer = User.objects.create_user(username="sync_viewer", password="x")
        self.viewer.user_permissions.add(
            Permission.objects.get(codename="can_access_all_departments"),
            Permission.objects.get(content_type__app_label="external_sync", codename="view_syncjob"),
        )
        self.foreign = User.objects.create_user(username="sync_foreign", password="x")
        role_group = AuthGroup.objects.create(name="Sync Süd")
        role_group.permissions.add(
            *Permission.objects.filter(
                content_type__app_label="external_sync", codename__in=["view_syncjob", "change_syncjob"]
            )
        )
        UserDepartmentRole.objects.create(user=self.foreign, department=self.other_department).groups.add(role_group)

    def token_url(self, job):
        return f"/api/v1/sync-jobs/{job.pk}/connector-token/"

    def test_anonymous_cannot_create_token(self):
        response = self.client.post(self.token_url(self.job))
        self.assertIn(response.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_missing_permission_cannot_create_token(self):
        self.client.force_authenticate(self.viewer)
        response = self.client.post(self.token_url(self.job))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(EnrollmentToken.objects.exists())

    def test_foreign_department_cannot_create_token(self):
        self.client.force_authenticate(self.foreign)
        response = self.client.post(self.token_url(self.department_job))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_authorized_user_creates_token_and_device_can_enroll(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(self.token_url(self.job))
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        token = response.data["token"]

        anonymous = APIClient()
        enroll_response = anonymous.post(
            "/api/v1/connector/enroll/", {"token": token, "csr": make_csr()[1], "name": "Wache"}, format="json"
        )
        self.assertEqual(enroll_response.status_code, status.HTTP_201_CREATED)
        device_id = enroll_response.data["device_id"]

        devices = self.client.get(f"/api/v1/sync-jobs/{self.job.pk}/connector-devices/")
        self.assertEqual([d["id"] for d in devices.data["results"]], [device_id])
        revoke = self.client.post(f"/api/v1/sync-jobs/{self.job.pk}/connector-devices/{device_id}/revoke/")
        self.assertEqual(revoke.data["status"], ConnectorDevice.Status.REVOKED)

    def test_connector_status_for_admin_area(self):
        from datetime import timedelta

        from django.utils import timezone

        from external_sync.models import SyncOutboxEvent

        self.client.force_authenticate(self.viewer)
        url = f"/api/v1/sync-jobs/{self.job.pk}/connector-status/"
        empty = self.client.get(url).data
        self.assertEqual((empty["connected"], empty["devices"], empty["outbox"]["pending"]), (False, [], 0))
        token, _ = create_enrollment_token(self.job)
        device = ConnectorDevice.objects.get(pk=enroll(token, make_csr()[1], "Wache")["device_id"])
        SyncOutboxEvent.objects.create(job=self.job, object_type="member", object_id=1, operation="upsert")
        data = self.client.get(url).data
        self.assertFalse(data["connected"])  # noch nie verbunden
        self.assertEqual(data["outbox"]["pending"], 1)
        self.assertIsNotNone(data["outbox"]["oldest_pending_at"])
        device.last_seen_at = timezone.now()
        device.save(update_fields=["last_seen_at"])
        self.assertTrue(self.client.get(url).data["connected"])
        device.last_seen_at = timezone.now() - timedelta(minutes=5)
        device.save(update_fields=["last_seen_at"])
        self.assertFalse(self.client.get(url).data["devices"][0]["connected"])
        self.client.force_authenticate(self.foreign)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_conflicts_are_reported_decided_in_jfm_and_returned_to_the_connector(self):
        from external_sync.mpf.conflicts import report_conflicts

        token, _ = create_enrollment_token(self.job)
        device = ConnectorDevice.objects.get(pk=enroll(token, make_csr()[1], "Wache")["device_id"])
        item = {
            "id": 7,
            "entity": "member",
            "external_id": "PER:1",
            "field": "phone",
            "base": "1",
            "mpf": "2",
            "jfm": "3",
        }
        self.assertEqual(report_conflicts(device, [item]), {"decisions": []})
        self.client.force_authenticate(self.viewer)
        rows = self.client.get(f"/api/v1/sync-jobs/{self.job.pk}/connector-status/").data["conflicts"]
        self.assertEqual([(r["field"], r["mpf"], r["jfm"]) for r in rows], [("phone", "2", "3")])
        url = f"/api/v1/sync-jobs/{self.job.pk}/conflicts/{rows[0]['id']}/decide/"
        self.assertEqual(self.client.post(url, {"take": "jfm"}).status_code, status.HTTP_403_FORBIDDEN)  # nur Lesen
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(url, {"take": "egal"}).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.post(url, {"take": "jfm"}).data["decision"], "jfm")
        # Nächster Bericht des Connectors bekommt die Entscheidung; danach ist der Konflikt weg
        self.assertEqual(report_conflicts(device, [item]), {"decisions": [{"id": 7, "take": "jfm"}]})
        report_conflicts(device, [])
        self.assertEqual(self.client.get(f"/api/v1/sync-jobs/{self.job.pk}/connector-status/").data["conflicts"], [])

    def test_sessions_and_outages_are_logged(self):
        from datetime import timedelta

        from django.utils import timezone

        from external_sync.models import ConnectorSession
        from external_sync.mpf.conflicts import close_session, open_session, outages

        token, _ = create_enrollment_token(self.job)
        device_id = enroll(token, make_csr()[1], "Wache")["device_id"]
        first = open_session(device_id)
        close_session(first, 1006)
        ConnectorSession.objects.filter(pk=first).update(
            connected_at=timezone.now() - timedelta(hours=5), disconnected_at=timezone.now() - timedelta(hours=3)
        )
        # Hart abgebrochene Verbindung (kein disconnect): Ende = letzter Kontakt, nicht der Zeitpunkt des Wiederverbindens
        lost = open_session(device_id)
        ConnectorSession.objects.filter(pk=lost).update(connected_at=timezone.now() - timedelta(minutes=50))
        ConnectorDevice.objects.filter(pk=device_id).update(last_seen_at=timezone.now() - timedelta(minutes=40))
        open_session(device_id)
        self.assertEqual(len(outages(self.job)), 2)
        ConnectorSession.objects.filter(pk=lost).delete()
        gaps = outages(self.job)
        self.assertEqual(len(gaps), 1)
        self.assertAlmostEqual(gaps[0]["minutes"], 180, delta=2)
        self.assertEqual(gaps[0]["reason"], "Verbindung abgebrochen (Netz)")
        self.client.force_authenticate(self.viewer)
        data = self.client.get(f"/api/v1/sync-jobs/{self.job.pk}/connector-status/").data
        self.assertEqual(len(data["sessions"]), 2)
        self.assertEqual(len(data["outages"]), 1)

    def test_enroll_with_bad_token_returns_400(self):
        response = APIClient().post("/api/v1/connector/enroll/", {"token": "nope", "csr": make_csr()[1]}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ApplyTests(TestCase):
    def setUp(self):
        self.job = make_job()

    def _department(self, key="PER:abt-1"):
        return ensure_department(self.job, source_key=key, name="Laudenbach – Einsatzabteilung", kind="einsatz")

    def test_auto_mode_creates_department_once(self):
        first = self._department()
        second = self._department()
        self.assertEqual(first["status"], "created")
        self.assertEqual(second, {"status": "bound", "department_id": first["department_id"]})
        self.assertEqual(Department.objects.get(pk=first["department_id"]).kind, Department.Kind.EINSATZ)

    def test_without_auto_mode_source_stays_unmapped(self):
        result = ensure_department(self.job, source_key="JUG:x", name="J", kind="jugend", auto_create=False)
        self.assertEqual(result["status"], "unmapped")
        self.assertFalse(Department.objects.exists())

    def test_manual_mapping_rebinds_to_existing_department(self):
        self._department()
        target = Department.objects.create(name="Bestehend", code="bestehend")
        result = ensure_department(
            self.job, source_key="PER:abt-1", name="x", kind="einsatz", target_department_id=target.pk
        )
        self.assertEqual(result["department_id"], target.pk)

    def test_upsert_creates_then_updates_member_idempotently(self):
        department_id = self._department()["department_id"]
        fields = {
            "name": "Max",
            "lastname": "Muster",
            "birthday": "1990-05-01",
            "rank": "Brandmeister",
            "group": "Aktive",
        }
        created = apply_upsert(self.job, "member", "PER:guid-1", fields, department_id=department_id)
        again = apply_upsert(self.job, "member", "PER:guid-1", fields, department_id=department_id)
        self.assertEqual(created["status"], "created")
        self.assertEqual(again["status"], "updated")
        self.assertEqual(Member.objects.count(), 1)
        member = Member.objects.get()
        self.assertEqual(member.rank, "Brandmeister")
        group = member.groups.get()
        self.assertEqual((group.name, group.department_id), ("Aktive", department_id))
        apply_upsert(self.job, "member", "PER:guid-1", {"group": "Reserve"}, department_id=department_id)
        self.assertEqual(member.groups.get().name, "Reserve")
        apply_upsert(self.job, "member", "PER:guid-1", {"group": ""}, department_id=department_id)
        self.assertFalse(member.groups.exists())
        self.assertEqual(again["state"]["fields"]["birthday"], "1990-05-01")

    def test_group_of_mpf_joins_other_groups_where_several_are_allowed(self):
        from members.models import Group, GroupPolicy

        department_id = self._department()["department_id"]
        GroupPolicy.objects.create(department_id=department_id, allow_multiple_groups=True)
        apply_upsert(self.job, "member", "PER:g", {"name": "A", "group": "Aktive"}, department_id=department_id)
        member = Member.objects.get()
        member.groups.add(Group.objects.create(name="Bewerb", department_id=department_id))
        result = apply_upsert(self.job, "member", "PER:g", {"group": "Aktive"}, department_id=department_id)
        self.assertEqual(result["state"]["fields"]["group"], "Aktive")
        self.assertEqual(set(member.groups.values_list("name", flat=True)), {"Aktive", "Bewerb"})

    def test_group_change_is_sent_to_mpf(self):
        from members.models import Group

        department_id = self._department()["department_id"]
        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=department_id)
        group = Group.objects.create(name="Aktive", department_id=department_id)
        with self.captureOnCommitCallbacks(execute=True):
            Member.objects.get().groups.add(group)
        event = SyncOutboxEvent.objects.filter(object_type="member").latest("pk")
        self.assertEqual(event.external_id, "PER:g")

    def test_upsert_rejects_unknown_department_and_bad_values(self):
        with self.assertRaises(ApplyError):
            apply_upsert(self.job, "member", "PER:x", {"name": "A"}, department_id=999)
        with self.assertRaises(ApplyError):
            apply_upsert(self.job, "member", "PER:x", {"gender": "unbekannt"})
        with self.assertRaises(ApplyError):
            apply_upsert(self.job, "member", "PER:x", {"birthday": "kein datum"})

    def test_apply_does_not_create_outbox_events(self):
        department_id = self._department()["department_id"]
        with self.captureOnCommitCallbacks(execute=True):
            apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=department_id)
        self.assertFalse(SyncOutboxEvent.objects.exists())

    def test_delete_archives_member(self):
        department_id = self._department()["department_id"]
        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=department_id)
        result = apply_delete(self.job, "member", "PER:g")
        self.assertEqual(result["status"], "archived")
        self.assertEqual(Member.objects.get().left_at, timezone.localdate())
        self.assertTrue(SyncBinding.objects.get(external_id="PER:g").is_deleted_in_source)

    def test_snapshot_lists_members_of_bound_departments(self):
        department_id = self._department()["department_id"]
        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=department_id)
        outside = Member.objects.create(name="Fremd")
        items = snapshot(self.job, "member")
        self.assertEqual([item["external_id"] for item in items], ["PER:g"])
        self.assertNotIn(outside.pk, [item["jfm_id"] for item in items])
        self.assertFalse(items[0]["source_deleted"])
        apply_delete(self.job, "member", "PER:g")
        self.assertTrue(snapshot(self.job, "member")[0]["source_deleted"])


class ChangeCaptureTests(TestCase):
    def setUp(self):
        self.job = make_job()
        self.department_id = ensure_department(self.job, source_key="PER:a", name="EA", kind="einsatz")["department_id"]

    def test_jfm_change_in_bound_department_creates_event(self):
        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=self.department_id)
        member = Member.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            member.city = "Laudenbach"
            member.save()
        event = SyncOutboxEvent.objects.get()
        self.assertEqual(event.external_id, "PER:g")
        self.assertEqual(event.operation, "upsert")
        self.assertEqual(event.payload["fields"]["city"], "Laudenbach")

    def test_repeated_identical_saves_produce_one_event(self):
        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=self.department_id)
        member = Member.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            member.save()
            member.save()
        self.assertEqual(SyncOutboxEvent.objects.count(), 1)

    def test_new_member_in_bound_department_is_captured_without_external_id(self):
        with self.captureOnCommitCallbacks(execute=True):
            member = Member.objects.create(name="Neu")
            member.departments.add(self.department_id)
        event = SyncOutboxEvent.objects.filter(object_id=member.pk).last()
        self.assertEqual(event.external_id, "")
        self.assertEqual(event.payload["fields"]["departments"], [self.department_id])

    def test_member_outside_scope_is_ignored(self):
        with self.captureOnCommitCallbacks(execute=True):
            Member.objects.create(name="Fremd")
        self.assertFalse(SyncOutboxEvent.objects.exists())

    def test_delete_of_bound_member_emits_delete(self):
        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=self.department_id)
        with self.captureOnCommitCallbacks(execute=True):
            Member.objects.get().delete()
        event = SyncOutboxEvent.objects.get()
        self.assertEqual((event.operation, event.external_id), ("delete", "PER:g"))

    def test_rolled_back_change_emits_nothing(self):
        from django.db import transaction

        apply_upsert(self.job, "member", "PER:g", {"name": "A"}, department_id=self.department_id)
        member = Member.objects.get()
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    member.delete()
                    raise RuntimeError
            except RuntimeError:
                pass
        self.assertFalse(SyncOutboxEvent.objects.exists())

    def test_sync_origin_suppresses_capture(self):
        member = Member.objects.create(name="A")
        member.departments.add(self.department_id)
        with self.captureOnCommitCallbacks(execute=True), sync_origin(self.job.pk):
            member.city = "X"
            member.save()
        self.assertFalse(SyncOutboxEvent.objects.filter(payload__fields__city="X").exists())


@override_settings(CONNECTOR_CA_DIR=_CA_DIR, CONNECTOR_CLIENT_CERT_HEADER="")
class GatewayTests(TestCase):
    def setUp(self):
        self.job = make_job()
        token, _ = create_enrollment_token(self.job)
        self.result = enroll(token, make_csr()[1], "Wache")
        self.cert = x509.load_pem_x509_certificate(self.result["certificate"].encode())
        self.scope = {
            "type": "websocket",
            "headers": [],
            "extensions": {"tls": {"client_cert_chain": [self.result["certificate"]]}},
        }

    def test_active_device_is_resolved_from_tls_extension(self):
        device = _device_for_cert(_cert_from_scope(self.scope))
        self.assertEqual(device.pk, self.result["device_id"])

    def test_revoked_device_or_disabled_job_is_rejected(self):
        ConnectorDevice.objects.update(status=ConnectorDevice.Status.REVOKED)
        self.assertIsNone(_device_for_cert(self.cert))
        ConnectorDevice.objects.update(status=ConnectorDevice.Status.ACTIVE)
        SyncJob.objects.filter(pk=self.job.pk).update(enabled=False)
        self.assertIsNone(_device_for_cert(self.cert))

    def test_foreign_certificate_is_rejected(self):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "JF-Manager Connector CA")])
        now = timezone.now()
        forged = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(1)
            .not_valid_before(now - timezone.timedelta(days=1))
            .not_valid_after(now + timezone.timedelta(days=1))
            .sign(key, hashes.SHA256())
        )
        self.assertIsNone(_device_for_cert(forged))

    def test_header_is_ignored_unless_configured(self):
        der = base64.b64encode(self.cert.public_bytes(serialization.Encoding.DER))
        scope = {"type": "websocket", "headers": [(b"x-client-cert", der)], "extensions": {}}
        self.assertIsNone(_cert_from_scope(scope))
        with self.settings(CONNECTOR_CLIENT_CERT_HEADER="X-Client-Cert"):
            self.assertEqual(_cert_from_scope(scope), self.cert)


@override_settings(CONNECTOR_CA_DIR=_CA_DIR)
class ConsumerTests(TestCase):
    def setUp(self):
        self.job = make_job()
        token, _ = create_enrollment_token(self.job)
        self.result = enroll(token, make_csr()[1], "Wache")
        self.scope_ext = {"tls": {"client_cert_chain": [self.result["certificate"]]}}

    def _communicator(self, with_cert=True):
        from channels.routing import URLRouter
        from django.urls import path

        from external_sync.mpf.consumer import ConnectorConsumer

        app = ConnectorCertMiddleware(URLRouter([path("ws/connector/", ConnectorConsumer.as_asgi())]))
        return WebsocketCommunicator(app, "/ws/connector/", self.scope_ext if with_cert else {})

    async def test_connection_without_certificate_is_refused(self):
        communicator = self._communicator(with_cert=False)
        connected, code = await communicator.connect()
        self.assertFalse(connected)
        self.assertEqual(code, 4401)

    async def test_hello_request_and_idempotent_retry(self):
        communicator = self._communicator()
        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        await communicator.send_json_to({"type": "hello", "protocol": 1, "connector_version": "0.1"})
        welcome = await communicator.receive_json_from()
        self.assertEqual(welcome["type"], "welcome")
        self.assertEqual(welcome["job_id"], self.job.pk)

        request = {
            "type": "request",
            "msg_id": "m-1",
            "action": "ensure_department",
            "payload": {"source_key": "PER:a", "name": "EA", "kind": "einsatz"},
        }
        await communicator.send_json_to(request)
        first = await communicator.receive_json_from()
        await communicator.send_json_to(request)
        second = await communicator.receive_json_from()
        self.assertTrue(first["ok"])
        self.assertEqual(first["data"]["status"], "created")
        self.assertEqual(second["data"], first["data"])  # Wiederholung: gespeicherte Antwort
        await communicator.disconnect()

    async def test_incompatible_schema_blocks_writes(self):
        communicator = self._communicator()
        await communicator.connect()
        await communicator.send_json_to({"type": "status", "schema_state": "incompatible", "schema_version": "1"})
        await communicator.send_json_to(
            {
                "type": "request",
                "msg_id": "m-2",
                "action": "ensure_department",
                "payload": {"source_key": "PER:a", "name": "EA", "kind": "einsatz"},
            }
        )
        response = await communicator.receive_json_from()
        self.assertFalse(response["ok"])
        self.assertIn("Schema", response["error"])
        await communicator.disconnect()

    async def test_wrong_protocol_version_closes(self):
        communicator = self._communicator()
        await communicator.connect()
        await communicator.send_json_to({"type": "hello", "protocol": 99})
        error = await communicator.receive_json_from()
        self.assertEqual(error["type"], "error")
        closed = await communicator.receive_output()
        self.assertEqual(closed["type"], "websocket.close")
