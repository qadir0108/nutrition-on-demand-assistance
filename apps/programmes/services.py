"""Application services: the only code that changes enrolments, visits and distributions.
The REST API and the offline sync endpoint both call these, so the rules are enforced once."""

from dataclasses import dataclass
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction

from apps.beneficiaries.models import Beneficiary, SmartCard
from apps.core import audit
from apps.core.models import Site

from . import rules
from .models import Distribution, Enrolment, Programme, Visit


class DomainError(Exception):
    """A business rule refused the action. The message is safe to show to field staff."""


def assess(beneficiary: Beneficiary, muac_mm: int, oedema: bool, on: date) -> rules.Assessment:
    if beneficiary.category == Beneficiary.Category.CHILD:
        return rules.classify_child(muac_mm, oedema, beneficiary.age_in_months(on))
    return rules.classify_pbwg(muac_mm)


@transaction.atomic
def enrol(
    *,
    beneficiary: Beneficiary,
    site: Site,
    admitted_on: date,
    muac_mm: int,
    oedema: bool = False,
    weight_kg=None,
    user=None,
    enrolment_id=None,
) -> Enrolment:
    if (
        Enrolment.objects.select_for_update()
        .filter(beneficiary=beneficiary, status=Enrolment.Status.ACTIVE)
        .exists()
    ):
        raise DomainError("Beneficiary already has an open enrolment.")
    result = assess(beneficiary, muac_mm, oedema, admitted_on)
    if result.programme is None:
        raise DomainError(f"Not eligible: {result.reason}.")
    programme = Programme.objects.get(kind=result.programme)
    extra = {"id": enrolment_id} if enrolment_id else {}
    enrolment = Enrolment.objects.create(
        **extra,
        beneficiary=beneficiary,
        programme=programme,
        site=site,
        admitted_on=admitted_on,
        admission_muac_mm=muac_mm,
        admission_oedema=oedema,
        admission_weight_kg=weight_kg,
        enrolled_by=user,
    )
    audit.record(
        user, "enrolment.admitted", enrolment, programme=programme.kind, reason=result.reason
    )
    return enrolment


@dataclass
class VisitResult:
    visit: Visit
    distribution: Distribution | None
    outcome: str | None


@transaction.atomic
def record_visit(
    *,
    enrolment: Enrolment,
    visit_date: date,
    muac_mm: int,
    oedema: bool = False,
    weight_kg=None,
    height_cm=None,
    card_uid: str = "",
    user=None,
    device_event_id=None,
) -> VisitResult:
    enrolment = Enrolment.objects.select_for_update().get(pk=enrolment.pk)
    if enrolment.status != Enrolment.Status.ACTIVE:
        raise DomainError("Enrolment is closed.")
    if visit_date < enrolment.admitted_on:
        raise DomainError("Visit date is before admission.")
    if (
        card_uid
        and not SmartCard.objects.filter(
            uid=card_uid, beneficiary=enrolment.beneficiary, status=SmartCard.Status.ACTIVE
        ).exists()
    ):
        raise DomainError("Card is not active for this beneficiary.")

    programme = enrolment.programme
    visit = Visit.objects.create(
        enrolment=enrolment,
        visit_date=visit_date,
        muac_mm=muac_mm,
        oedema=oedema,
        weight_kg=weight_kg,
        height_cm=height_cm,
        recorded_by=user,
        next_visit_on=visit_date + timedelta(days=programme.visit_interval_days),
        device_event_id=device_event_id,
    )

    history = list(enrolment.visits.order_by("visit_date").values_list("muac_mm", flat=True))
    weeks = (visit_date - enrolment.admitted_on).days // 7
    limit_key = f"{programme.kind}_NON_RESPONSE_WEEKS"
    outcome = rules.discharge_outcome(
        programme.kind,
        enrolment.beneficiary.category,
        history,
        oedema,
        weeks,
        settings.NODAA.get(limit_key, 16),
    )

    distribution = None
    if outcome is None and programme.default_commodity_id:
        try:
            qty = rules.ration_for(
                programme.kind,
                programme.visit_interval_days,
                float(weight_kg) if weight_kg is not None else None,
            )
        except ValueError as exc:
            # e.g. OTP visit without weight, or weight below 3.5 kg (refer to inpatient care)
            raise DomainError(str(exc)) from exc
        distribution = Distribution.objects.create(
            visit=visit,
            commodity_id=programme.default_commodity_id,
            quantity=qty,
            card_uid=card_uid,
        )
    audit.record(user, "visit.recorded", visit, muac_mm=muac_mm, outcome=outcome or "")
    if outcome:
        discharge(enrolment=enrolment, outcome=outcome, on=visit_date, user=user)
    return VisitResult(visit, distribution, outcome)


@transaction.atomic
def discharge(*, enrolment: Enrolment, outcome: str, on: date, user=None) -> Enrolment:
    if outcome not in Enrolment.Outcome.values:
        raise DomainError(f"Unknown outcome {outcome}.")
    if enrolment.status != Enrolment.Status.ACTIVE:
        raise DomainError("Enrolment is already closed.")
    enrolment.status = Enrolment.Status.DISCHARGED
    enrolment.outcome = outcome
    enrolment.discharged_on = on
    enrolment.save(update_fields=["status", "outcome", "discharged_on", "updated_at"])
    audit.record(user, "enrolment.discharged", enrolment, outcome=outcome)
    return enrolment


def mark_defaulters(today: date | None = None) -> int:
    """Nightly job: close enrolments whose caregivers missed N scheduled visits in a row."""
    today = today or date.today()
    missed_limit = settings.NODAA["DEFAULTER_MISSED_VISITS"]
    closed = 0
    for enrolment in Enrolment.objects.filter(status=Enrolment.Status.ACTIVE).select_related(
        "programme"
    ):
        last = enrolment.visits.order_by("-visit_date").first()
        last_date = last.visit_date if last else enrolment.admitted_on
        missed = (today - last_date).days // enrolment.programme.visit_interval_days
        if rules.is_defaulter(missed, missed_limit):
            discharge(enrolment=enrolment, outcome=Enrolment.Outcome.DEFAULTED, on=today)
            closed += 1
    return closed
