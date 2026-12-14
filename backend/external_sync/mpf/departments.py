"""Abteilungen JF Manager → MPF (ABT_STAMM).

Eine MPF-Abteilung erscheint im JF Manager je Personenart als eigene Abteilung, z. B.
„Laudenbach - Jugendfeuerwehr“. Der Grundname vor dem Personenart-Zusatz ist der MPF-Name.

* Neu angelegt (Jugend-, Kinder- oder Einsatzabteilung, nach dem Einrichten des Jobs): der Connector legt die
  MPF-Abteilung an bzw. nutzt eine gleichnamige mit und verknüpft sie.
* Umbenannt: der Connector schreibt den Grundnamen nach MPF; die Schwesterabteilungen derselben MPF-Abteilung
  werden hier mit umbenannt, solange sie dem Namensmuster folgen.
"""

from departments.models import Department
from external_sync.models import SyncBinding

from .origin import current_sync_origin

ObjectType = SyncBinding.ObjectType
SEPARATOR = " – "
# Personenarten, die MPF als eigene Tabellen führt (PER_STAMM, JUG_STAMM, KIN_STAMM)
MPF_KINDS = {Department.Kind.EINSATZ, Department.Kind.JUGEND, Department.Kind.KINDER}
LABELS = {value: label for value, label in Department.Kind.choices}


def base_name(name, kind=None):
    """Name ohne Personenart-Zusatz („Laudenbach - Jugendfeuerwehr“ → „Laudenbach“)."""
    name = (name or "").strip()
    labels = [LABELS[kind]] if kind in LABELS else list(LABELS.values())
    for label in labels:
        for separator in (SEPARATOR, " - "):
            suffix = f"{separator}{label}"
            if name.endswith(suffix) and len(name) > len(suffix):
                return name[: -len(suffix)].strip()
    return name


def department_in_scope(job, department):
    """Neue Abteilung im JF Manager: nur MPF-Personenarten, und nur nach dem Einrichten des Jobs angelegt
    (ältere, bewusst nicht verknüpfte Abteilungen landen nicht nachträglich in MPF)."""
    if department.kind not in MPF_KINDS or not department.is_active:
        return False
    return department.created_at is not None and department.created_at >= job.created_at


def _abt_of(binding):
    _, _, abt_id = binding.external_id.partition(":")
    return abt_id


def remember_name(sender, instance, raw=False, **kwargs):
    if raw or not instance.pk:
        return
    instance._mpf_previous_name = Department.objects.filter(pk=instance.pk).values_list("name", flat=True).first()


def rename_siblings(sender, instance, raw=False, created=False, **kwargs):
    """Grundname geändert: übrige JF-Manager-Abteilungen derselben MPF-Abteilung nachziehen."""
    previous = getattr(instance, "_mpf_previous_name", None)
    if raw or created or current_sync_origin() is not None or previous is None or previous == instance.name:
        return
    if getattr(instance, "_mpf_follows_sibling", False):
        return
    old_base, new_base = base_name(previous, instance.kind), base_name(instance.name, instance.kind)
    if not new_base or old_base == new_base:
        return
    bindings = SyncBinding.objects.filter(object_type=ObjectType.DEPARTMENT, object_id=instance.pk)
    for binding in bindings:
        abt_id = _abt_of(binding)
        if not abt_id:
            continue
        siblings = (
            SyncBinding.objects.filter(
                job_id=binding.job_id, object_type=ObjectType.DEPARTMENT, external_id__endswith=f":{abt_id}"
            )
            .exclude(object_id=instance.pk)
            .values_list("object_id", flat=True)
        )
        for sibling in Department.objects.filter(pk__in=list(siblings)):
            label = LABELS.get(sibling.kind, "")
            if sibling.name != f"{old_base}{SEPARATOR}{label}":
                continue  # eigener Name: nicht anfassen
            sibling.name = f"{new_base}{SEPARATOR}{label}"[:200]
            sibling._mpf_follows_sibling = True  # keine Rekursion über die Schwestern
            sibling.save(update_fields=["name", "updated_at"])
