"""Pure CMAM decision rules, kept free of Django so they are easy to test and to review
with nutritionists. Thresholds follow common WHO/UNICEF guidance; national protocols vary,
so every value here is configuration to be confirmed per country before go-live."""

from dataclasses import dataclass
from enum import StrEnum


class Status(StrEnum):
    SAM = "SAM"
    MAM = "MAM"
    NORMAL = "NORMAL"
    AT_RISK = "AT_RISK"  # PBW/G below the MUAC cut-off


CHILD_SAM_MUAC_MM = 115
CHILD_MAM_MUAC_MM = 125
PBWG_MUAC_CUTOFF_MM = 230
MIN_CHILD_AGE_MONTHS = 6
MAX_CHILD_AGE_MONTHS = 59

# RUTF sachets per week by weight band (kg, lower bound inclusive). Approx. 200 kcal/kg/day.
RUTF_WEEKLY_SACHETS = [
    (3.5, 11),
    (4.0, 14),
    (5.5, 18),
    (7.0, 21),
    (8.5, 25),
    (9.5, 28),
    (10.5, 32),
    (12.0, 35),
]
RUSF_SACHETS_PER_DAY = 1


@dataclass(frozen=True)
class Assessment:
    status: Status
    programme: str | None  # "OTP", "TSFP" or None
    reason: str


def classify_child(muac_mm: int, oedema: bool, age_months: int) -> Assessment:
    if not MIN_CHILD_AGE_MONTHS <= age_months <= MAX_CHILD_AGE_MONTHS:
        return Assessment(Status.NORMAL, None, "age outside 6-59 months")
    if oedema:
        return Assessment(Status.SAM, "OTP", "bilateral pitting oedema")
    if muac_mm < CHILD_SAM_MUAC_MM:
        return Assessment(Status.SAM, "OTP", f"MUAC {muac_mm} < {CHILD_SAM_MUAC_MM} mm")
    if muac_mm < CHILD_MAM_MUAC_MM:
        return Assessment(Status.MAM, "TSFP", f"MUAC {muac_mm} < {CHILD_MAM_MUAC_MM} mm")
    return Assessment(Status.NORMAL, None, "MUAC in normal range")


def classify_pbwg(muac_mm: int) -> Assessment:
    if muac_mm < PBWG_MUAC_CUTOFF_MM:
        return Assessment(Status.AT_RISK, "TSFP", f"MUAC {muac_mm} < {PBWG_MUAC_CUTOFF_MM} mm")
    return Assessment(Status.NORMAL, None, "MUAC above cut-off")


def rutf_sachets_per_week(weight_kg: float) -> int:
    if weight_kg < RUTF_WEEKLY_SACHETS[0][0]:
        raise ValueError("Weight below 3.5 kg: refer to inpatient care (stabilisation centre).")
    sachets = RUTF_WEEKLY_SACHETS[0][1]
    for lower, value in RUTF_WEEKLY_SACHETS:
        if weight_kg >= lower:
            sachets = value
    return sachets


def ration_for(programme: str, days: int, weight_kg: float | None = None) -> int:
    """Units to hand over to cover `days` until the next visit."""
    if days <= 0:
        raise ValueError("days must be positive")
    if programme == "OTP":
        if weight_kg is None:
            raise ValueError("OTP ration needs the child's weight")
        weekly = rutf_sachets_per_week(weight_kg)
        return -(-weekly * days // 7)  # ceiling
    if programme == "TSFP":
        return RUSF_SACHETS_PER_DAY * days
    raise ValueError(f"unknown programme {programme}")


def discharge_outcome(
    programme: str,
    category: str,
    muacs_mm: list[int],
    oedema_last: bool,
    weeks_in_treatment: int,
    non_response_weeks: int = 16,
) -> str | None:
    """Return 'cured', 'non_response' or None (continue treatment), from visit history."""
    if not muacs_mm:
        return None
    # Children (OTP and TSFP): MUAC >= 125 mm on two consecutive visits, no oedema.
    target = PBWG_MUAC_CUTOFF_MM if category == "pbwg" else CHILD_MAM_MUAC_MM
    last_two = muacs_mm[-2:]
    if len(last_two) == 2 and all(m >= target for m in last_two) and not oedema_last:
        return "cured"
    if weeks_in_treatment >= non_response_weeks:
        return "non_response"
    return None


def is_defaulter(consecutive_missed_visits: int, threshold: int = 3) -> bool:
    return consecutive_missed_visits >= threshold
