from datetime import date, timedelta

from django.urls import reverse

from apps.beneficiaries.models import Beneficiary, SmartCard


def test_health(client, db):
    assert client.get("/healthz").json() == {"status": "ok"}
    r = client.get("/readyz")
    assert r.status_code == 200 and r["X-Request-ID"]


def test_api_requires_auth(client, db):
    assert client.get("/api/v1/beneficiaries/").status_code in (401, 403)


def test_register_hashes_identifiers(api, ref):
    r = api.post(
        "/api/v1/beneficiaries/",
        {
            "category": "child",
            "given_name": "Amina",
            "sex": "F",
            "date_of_birth": (date.today() - timedelta(days=500)).isoformat(),
            "registration_site": str(ref["site"].pk),
            "phone": "+211 900 000 000",
            "national_id": "AB123",
        },
        format="json",
    )
    assert r.status_code == 201, r.content
    assert "phone" not in r.json() and "national_id" not in r.json()
    b = Beneficiary.objects.get(pk=r.json()["id"])
    assert len(b.phone_hash) == 64 and "211" not in b.phone_hash


def test_cannot_register_at_foreign_site(api, ref):
    r = api.post(
        "/api/v1/beneficiaries/",
        {
            "category": "child",
            "given_name": "X",
            "sex": "F",
            "date_of_birth": "2025-01-01",
            "registration_site": str(ref["other_site"].pk),
        },
        format="json",
    )
    assert r.status_code == 403


def test_site_scoping_hides_other_sites(api, ref):
    Beneficiary.objects.create(
        category="child",
        given_name="Hidden",
        sex="M",
        date_of_birth=date(2025, 1, 1),
        registration_site=ref["other_site"],
    )
    assert api.get("/api/v1/beneficiaries/").json()["results"] == []


def test_card_issue_replaces_old_and_lookup(api, child):
    SmartCard.objects.create(uid="OLD1", beneficiary=child)
    r = api.post(
        "/api/v1/smartcards/", {"uid": "NEW1", "beneficiary": str(child.pk)}, format="json"
    )
    assert r.status_code == 201
    assert SmartCard.objects.get(uid="OLD1").status == "revoked"
    assert api.get("/api/v1/beneficiaries/by-card/NEW1/").json()["id"] == str(child.pk)
    assert api.get("/api/v1/beneficiaries/by-card/OLD1/").status_code == 404


def test_card_deactivate(api, child):
    card = SmartCard.objects.create(uid="C1", beneficiary=child)
    r = api.post(
        f"/api/v1/smartcards/{card.pk}/deactivate/",
        {"status": "lost", "reason": "caregiver report"},
        format="json",
    )
    assert r.json()["status"] == "lost"


def test_enrol_visit_and_indicators(api, child, ref):
    start = date.today() - timedelta(days=20)
    r = api.post(
        "/api/v1/enrolments/",
        {
            "beneficiary": str(child.pk),
            "site": str(ref["site"].pk),
            "admitted_on": start.isoformat(),
            "admission_muac_mm": 110,
            "admission_weight_kg": "7.2",
        },
        format="json",
    )
    assert r.status_code == 201 and r.json()["programme"] == "OTP"
    eid = r.json()["id"]
    v = api.post(
        "/api/v1/visits/",
        {
            "enrolment": eid,
            "visit_date": (start + timedelta(days=7)).isoformat(),
            "muac_mm": 117,
            "weight_kg": "7.4",
        },
        format="json",
    )
    assert v.status_code == 201 and v.json()["distributions"][0]["quantity"] == 21
    bad = api.post(
        f"/api/v1/enrolments/{eid}/discharge/",
        {"outcome": "cured", "on": date.today().isoformat()},
        format="json",
    )
    assert bad.status_code == 400
    ok = api.post(
        f"/api/v1/enrolments/{eid}/discharge/",
        {"outcome": "transferred", "on": date.today().isoformat()},
        format="json",
    )
    assert ok.json()["outcome"] == "transferred"
    ind = api.get(reverse("indicators")).json()
    assert ind[0]["programme"] == "OTP" and ind[0]["admissions"] == 1


def test_openapi_schema(api):
    assert api.get("/api/schema/").status_code == 200


def test_me_officer_sees_indicators_not_records(client, ref, child):
    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient

    from apps.core.models import Membership

    me = get_user_model().objects.create_user("me.officer", password="x" * 12)
    Membership.objects.create(user=me, site=ref["site"], role="me_officer")
    c = APIClient()
    c.force_authenticate(me)
    assert c.get("/api/v1/beneficiaries/").json()["results"] == []
    assert c.get("/api/v1/indicators").status_code == 200


def test_schema_requires_auth(client, db):
    assert client.get("/api/schema/").status_code in (401, 403)


def test_token_expiry(user):
    from datetime import timedelta

    from django.utils import timezone
    from rest_framework.authtoken.models import Token
    from rest_framework.test import APIClient

    token = Token.objects.create(user=user)
    c = APIClient(HTTP_AUTHORIZATION=f"Token {token.key}")
    assert c.get("/api/v1/indicators").status_code == 200
    Token.objects.filter(pk=token.pk).update(created=timezone.now() - timedelta(days=8))
    assert c.get("/api/v1/indicators").status_code == 401


def test_json_log_escapes_quotes():
    import json
    import logging

    from apps.core.logging import JsonFormatter

    rec = logging.LogRecord("x", logging.INFO, "f", 1, 'say "hi"\nthere', None, None)
    rec.request_id = "r1"
    assert json.loads(JsonFormatter().format(rec))["msg"] == 'say "hi"\nthere'
