"""Programme performance indicators, compared with Sphere minimum standards."""

from dataclasses import asdict, dataclass
from datetime import date

from django.db.models import Count, Q

from apps.programmes.models import Enrolment

# Sphere Handbook (2018) minimum standards for exits from treatment.
SPHERE = {
    "OTP": {"cure_min": 75.0, "death_max": 10.0, "default_max": 15.0},
    "TSFP": {"cure_min": 75.0, "death_max": 3.0, "default_max": 15.0},
}


@dataclass
class Indicators:
    programme: str
    admissions: int
    exits: int
    cured: int
    died: int
    defaulted: int
    non_response: int
    transferred: int
    cure_rate: float | None
    death_rate: float | None
    default_rate: float | None
    meets_sphere: bool | None

    def as_dict(self) -> dict:
        return asdict(self)


def _pct(part: int, whole: int) -> float | None:
    return round(100.0 * part / whole, 1) if whole else None


def compute(programme: str, start: date, end: date, site_ids=None) -> Indicators:
    base = Enrolment.objects.filter(programme__kind=programme)
    if site_ids is not None:
        base = base.filter(site__in=site_ids)
    admissions = base.filter(admitted_on__range=(start, end)).count()
    exits_qs = base.filter(status="discharged", discharged_on__range=(start, end))
    c = exits_qs.aggregate(
        exits=Count("id"),
        cured=Count("id", filter=Q(outcome="cured")),
        died=Count("id", filter=Q(outcome="died")),
        defaulted=Count("id", filter=Q(outcome="defaulted")),
        non_response=Count("id", filter=Q(outcome="non_response")),
        transferred=Count("id", filter=Q(outcome="transferred")),
    )
    # Transfers are excluded from the denominator, as in standard CMAM reporting.
    denom = c["exits"] - c["transferred"]
    cure, death, default = (
        _pct(c["cured"], denom),
        _pct(c["died"], denom),
        _pct(c["defaulted"], denom),
    )
    sphere = SPHERE[programme]
    meets = (
        None
        if denom == 0
        else (
            cure >= sphere["cure_min"]
            and death <= sphere["death_max"]
            and default <= sphere["default_max"]
        )
    )
    return Indicators(
        programme,
        admissions,
        c["exits"],
        c["cured"],
        c["died"],
        c["defaulted"],
        c["non_response"],
        c["transferred"],
        cure,
        death,
        default,
        meets,
    )
