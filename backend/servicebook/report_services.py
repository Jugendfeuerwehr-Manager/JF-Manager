"""Which services the DJF annual report looks at."""

from django.db.models import Q
from django.utils import timezone

from training.models import TrainingSession


def report_services(queryset, year):
    """Held services of ``year``: begun, not cancelled and not limited to selected people.

    Hidden services have no participants (issue #57), so they are no evening of the youth group and
    must not show up in numbers others can read.
    """
    return queryset.filter(start__year=year, start__lte=timezone.now(), restricted=False).exclude(
        training_session__status=TrainingSession.Status.CANCELLED
    )


def department_report_services(department, year):
    """Those of one department, including services for the whole organisation."""
    from servicebook.models import Service

    own = Service.objects.filter(Q(department=department) | Q(department__isnull=True))
    return report_services(own, year)
