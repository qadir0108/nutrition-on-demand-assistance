import uuid
from datetime import date, timedelta

from apps.beneficiaries.models import Beneficiary
from apps.sync.models import SyncEvent


def _event(type_, payload, when="2026-12-01T08:00:00Z"):
    return {"event_id": str(uuid.uuid4()), "type": type_, "occurred_at": when, "payload": payload}


def test_offline_batch_applies_in_order_and_is_idempotent(api, ref):
    ben_id = str(uuid.uuid4())
    dob = (date.today() - timedelta(days=500)).isoformat()
    admitted = (date.today() - timedelta(days=14)).isoformat()
    events = [
        _event(
            "visit.record",
            {"enrolment": "will-fail", "visit_date": admitted, "muac_mm": 120},
            "2026-12-01T10:00:00Z",
        ),
        _event(
            "beneficiary.register",
            {
                "id": ben_id,
                "category": "child",
                "given_name": "A",
                "sex": "F",
                "date_of_birth": dob,
                "registration_site": str(ref["site"].pk),
            },
            "2026-12-01T08:00:00Z",
        ),
        _event("card.issue", {"uid": "OFF1", "beneficiary": ben_id}, "2026-12-01T08:01:00Z"),
        _event(
            "enrolment.admit",
            {
                "beneficiary": ben_id,
                "site": str(ref["site"].pk),
                "admitted_on": admitted,
                "muac_mm": 112,
                "weight_kg": "6.0",
            },
            "2026-12-01T08:02:00Z",
        ),
    ]
    body = {"device_id": "tablet-07", "events": events}
    r = api.post("/api/v1/sync/batches", body, format="json")
    assert r.status_code == 200
    results = {x["event_id"]: x["result"] for x in r.json()}
    assert list(results.values()).count("applied") == 3
    assert results[events[0]["event_id"]] == "rejected"
    assert Beneficiary.objects.filter(pk=ben_id).exists()

    again = api.post("/api/v1/sync/batches", body, format="json").json()
    assert {x["result"] for x in again} == {"duplicate"}
    assert SyncEvent.objects.count() == 4


def test_sync_rejects_foreign_site(api, ref):
    ev = _event(
        "beneficiary.register",
        {
            "category": "child",
            "given_name": "A",
            "sex": "F",
            "date_of_birth": "2025-01-01",
            "registration_site": str(ref["other_site"].pk),
        },
    )
    r = api.post("/api/v1/sync/batches", {"device_id": "t1", "events": [ev]}, format="json")
    assert r.json()[0]["result"] == "rejected"


def test_offline_admit_then_visit_in_one_batch(api, child, ref):
    enrolment_id = str(uuid.uuid4())
    day = (date.today() - timedelta(days=7)).isoformat()
    events = [
        _event(
            "enrolment.admit",
            {
                "id": enrolment_id,
                "beneficiary": str(child.pk),
                "site": str(ref["site"].pk),
                "admitted_on": day,
                "muac_mm": 120,
            },
            "2026-12-01T08:00:00Z",
        ),
        _event(
            "visit.record",
            {"enrolment": enrolment_id, "visit_date": date.today().isoformat(), "muac_mm": 121},
            "2026-12-01T09:00:00Z",
        ),
        _event(
            "visit.record",
            {"enrolment": enrolment_id, "visit_date": day, "muac_mm": 121},
            "2026-12-01T09:30:00Z",
        ),
    ]
    r = api.post("/api/v1/sync/batches", {"device_id": "t2", "events": events}, format="json")
    assert [x["result"] for x in r.json()] == ["applied", "applied", "applied"]
    assert r.json()[0]["object_id"] == enrolment_id
