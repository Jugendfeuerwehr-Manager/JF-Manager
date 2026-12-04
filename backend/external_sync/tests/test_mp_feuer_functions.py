"""MP-FEUER Phase B: Funktionen ↔ Sonderaufgaben, Tauglichkeit als Gesundheitsdaten."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from departments.models import UserDepartmentRole
from external_sync.models import SyncJob, SyncOutboxEvent
from external_sync.mp_feuer.apply import apply_upsert, ensure_department
from external_sync.mp_feuer.serialize import member_functions
from members.models import Member
from qualifications.models import SpecialTask, SpecialTaskType

User = get_user_model()
BASE = {"name": "Eva", "lastname": "Funk", "birthday": "1985-05-05", "gender": "female", "joined": "2005-01-01"}


class FunctionSyncTests(TestCase):
    def setUp(self):
        self.job = SyncJob.objects.create(name="MPF", provider=SyncJob.Provider.MP_FEUER)
        self.department_id = ensure_department(self.job, source_key="PER:a", name="Einsatz", kind="einsatz")[
            "department_id"
        ]

    def _apply(self, **fields):
        return apply_upsert(self.job, "member", "PER:f1", {**BASE, **fields}, department_id=self.department_id)

    def test_functions_become_active_special_tasks_and_end_when_removed(self):
        result = self._apply(functions=["Gerätewart", "Zugführer"])
        member = Member.objects.get(pk=result["jfm_id"])
        self.assertEqual(result["state"]["fields"]["functions"], ["Gerätewart", "Zugführer"])
        old = SpecialTask.objects.get(member=member, task__name="Zugführer")
        old.start_date = timezone.localdate() - timedelta(days=400)  # seit über einem Jahr Zugführer
        old.save()

        self._apply(functions=["Gerätewart", "stellv. Kommandant"])
        self.assertEqual(member_functions(member), ["Gerätewart", "stellv. Kommandant"])
        old.refresh_from_db()
        self.assertEqual(old.end_date, timezone.localdate())  # Historie bleibt erhalten
        self.assertEqual(SpecialTaskType.objects.filter(name="Gerätewart").count(), 1)

        self._apply(functions=[])
        self.assertEqual(member_functions(member), [])

    def test_existing_task_type_is_reused_case_insensitively(self):
        SpecialTaskType.objects.create(name="Jugendleiter")
        self._apply(functions=["jugendleiter"])
        self.assertEqual(SpecialTaskType.objects.count(), 1)

    def test_special_task_change_in_jfm_emits_member_event(self):
        member = Member.objects.get(pk=self._apply()["jfm_id"])
        SyncOutboxEvent.objects.all().delete()
        task_type = SpecialTaskType.objects.create(name="Kommandant")
        with self.captureOnCommitCallbacks(execute=True):
            SpecialTask.objects.create(task=task_type, member=member, start_date=date(2020, 1, 1))
        event = SyncOutboxEvent.objects.get(object_type="member", object_id=member.pk)
        self.assertEqual(event.payload["fields"]["functions"], ["Kommandant"])

    def test_fitness_is_synced_and_hidden_without_health_right(self):
        member_id = self._apply(fit_for_duty=True, fit_for_respiratory=False, fit_for_exercise=True)["jfm_id"]
        member = Member.objects.get(pk=member_id)
        self.assertEqual((member.fit_for_duty, member.fit_for_respiratory), (True, False))

        def client(*codenames):
            user = User.objects.create_user(username="-".join(codenames), password="x")
            group = AuthGroup.objects.create(name=f"g-{user.username}")
            group.permissions.add(*Permission.objects.filter(codename__in=codenames))
            UserDepartmentRole.objects.create(user=user, department_id=self.department_id).groups.add(group)
            api = APIClient()
            api.force_authenticate(user)
            return api

        without = client("view_member").get(f"/api/v1/members/{member_id}/").data
        self.assertNotIn("fit_for_respiratory", without)
        with_right = client("view_member", "view_member_health").get(f"/api/v1/members/{member_id}/").data
        self.assertIs(with_right["fit_for_respiratory"], False)
