import uuid
from datetime import date, timedelta

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from apps.beneficiaries.models import Beneficiary
from apps.programmes import services
from apps.programmes.models import Visit

scenarios("admission.feature", "offline_sync.feature")


@pytest.fixture
def ctx():
    return {}


@given(parsers.parse("a registered child aged {age:d} months at my site"), target_fixture="ben")
def registered_child(ref, age):
    dob = date.today() - timedelta(days=int(age * 30.44) + 5)
    return Beneficiary.objects.create(
        category="child", given_name="B", sex="M", date_of_birth=dob, registration_site=ref["site"]
    )


@when(parsers.parse('I screen the child with a MUAC of {muac:d} mm and oedema "{oedema}"'))
def screen(ctx, ben, ref, muac, oedema):
    try:
        e = services.enrol(
            beneficiary=ben,
            site=ref["site"],
            admitted_on=date.today(),
            muac_mm=muac,
            oedema=oedema == "yes",
        )
        ctx["result"] = e.programme.kind
    except services.DomainError:
        ctx["result"] = "refused"


@then(parsers.parse('the admission result is "{result}"'))
def admission_result(ctx, result):
    assert ctx["result"] == result


@given("a child in OTP treatment at my site", target_fixture="enrolment")
def child_in_otp(child, ref):
    return services.enrol(
        beneficiary=child,
        site=ref["site"],
        admitted_on=date.today() - timedelta(days=7),
        muac_mm=110,
    )


@given("a tablet batch containing one visit event", target_fixture="batch")
def tablet_batch(enrolment):
    return {
        "device_id": "tablet-01",
        "events": [
            {
                "event_id": str(uuid.uuid4()),
                "type": "visit.record",
                "occurred_at": "2026-12-01T09:00:00Z",
                "payload": {
                    "enrolment": str(enrolment.pk),
                    "visit_date": date.today().isoformat(),
                    "muac_mm": 116,
                    "weight_kg": "7.0",
                },
            }
        ],
    }


@when("the tablet uploads the batch twice")
def upload_twice(ctx, api, batch):
    ctx["first"] = api.post("/api/v1/sync/batches", batch, format="json").json()
    ctx["second"] = api.post("/api/v1/sync/batches", batch, format="json").json()


@then(parsers.parse('the first upload reports "{result}"'))
def first_upload(ctx, result):
    assert ctx["first"][0]["result"] == result


@then(parsers.parse('the second upload reports "{result}"'))
def second_upload(ctx, result):
    assert ctx["second"][0]["result"] == result


@then("exactly one visit is stored")
def one_visit(enrolment):
    assert Visit.objects.filter(enrolment=enrolment).count() == 1
