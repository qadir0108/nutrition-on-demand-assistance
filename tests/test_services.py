from datetime import date, timedelta

import pytest

from apps.core.models import AuditLog
from apps.programmes import services
from apps.programmes.models import Enrolment


def test_sam_child_goes_to_otp_and_is_audited(child, ref, user):
    e = services.enrol(
        beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=110, user=user
    )
    assert e.programme.kind == "OTP"
    assert AuditLog.objects.filter(action="enrolment.admitted", object_id=str(e.pk)).exists()


def test_not_eligible_is_refused(child, ref):
    with pytest.raises(services.DomainError, match="Not eligible"):
        services.enrol(beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=130)


def test_one_open_enrolment(child, ref):
    services.enrol(beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=120)
    with pytest.raises(services.DomainError, match="open enrolment"):
        services.enrol(beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=120)


def test_visit_distributes_ration_then_cures(child, ref):
    start = date.today() - timedelta(days=30)
    e = services.enrol(beneficiary=child, site=ref["site"], admitted_on=start, muac_mm=118)
    r1 = services.record_visit(enrolment=e, visit_date=start + timedelta(days=14), muac_mm=125)
    assert r1.distribution.quantity == 14 and r1.outcome is None
    r2 = services.record_visit(enrolment=e, visit_date=start + timedelta(days=28), muac_mm=127)
    assert r2.outcome == "cured" and r2.distribution is None
    e.refresh_from_db()
    assert e.status == "discharged" and e.outcome == "cured"


def test_closed_enrolment_rejects_visits(child, ref):
    e = services.enrol(beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=118)
    services.discharge(enrolment=e, outcome="transferred", on=date.today())
    with pytest.raises(services.DomainError, match="closed"):
        services.record_visit(enrolment=e, visit_date=date.today(), muac_mm=120)


def test_inactive_card_rejected(child, ref):
    e = services.enrol(beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=118)
    with pytest.raises(services.DomainError, match="Card"):
        services.record_visit(enrolment=e, visit_date=date.today(), muac_mm=120, card_uid="UNKNOWN")


def test_defaulter_sweep(child, mother, ref):
    old = date.today() - timedelta(days=60)
    services.enrol(beneficiary=child, site=ref["site"], admitted_on=old, muac_mm=118)
    services.enrol(beneficiary=mother, site=ref["site"], admitted_on=date.today(), muac_mm=220)
    assert services.mark_defaulters() == 1
    assert Enrolment.objects.filter(outcome="defaulted").count() == 1


def test_otp_visit_without_weight_is_a_domain_error(child, ref):
    e = services.enrol(beneficiary=child, site=ref["site"], admitted_on=date.today(), muac_mm=110)
    with pytest.raises(services.DomainError, match="weight"):
        services.record_visit(enrolment=e, visit_date=date.today(), muac_mm=112)


def test_monthly_dhis2_export_runs(ref):
    from apps.reporting.tasks import monthly_dhis2_export

    assert monthly_dhis2_export(2026, 12) > 0
