"""State of one qualification type for one person on a day. Pure: works on preloaded ``PersonFacts``."""

from dataclasses import dataclass
from datetime import date, timedelta

SOON_DAYS = 90
VALID, SOON, EXPIRED, FUTURE, MISSING = "valid", "soon", "expired", "future", "missing"


@dataclass(frozen=True)
class Evidence:
    state: str
    until: date | None = None  # last valid day; for "expired" the day it ended, for "future" the first valid day
    via: int | None = None  # the higher type that covers this one

    @property
    def holds(self):
        return self.state in (VALID, SOON)


def evidence(type_id, entries_by_type, satisfying, day):
    """The best record counts; a higher type counts for the lower ones it includes (E18)."""
    candidates = [type_id, *sorted(satisfying.get(type_id, {type_id}) - {type_id})]
    best, ended, starts = None, None, None
    for candidate in candidates:
        for start, end in entries_by_type.get(candidate, ()):
            if start > day:
                starts = min(starts or start, start)
            elif end is not None and end < day:
                ended = max(ended or end, end)
            elif best is None or (best[0] is not None and (end is None or end > best[0])):
                best = (end, candidate)
    if best is not None:
        until, holder = best
        soon = until is not None and until <= day + timedelta(days=SOON_DAYS)
        return Evidence(SOON if soon else VALID, until, holder if holder != type_id else None)
    if ended:
        return Evidence(EXPIRED, ended)
    return Evidence(FUTURE, starts) if starts else Evidence(MISSING)
