from datetime import date, timedelta

from apps.programmes import services
from apps.reporting.dhis2 import data_value_set
from apps.reporting.indicators import compute


def test_indicators_and_dhis2(child, mother, ref):
    today = date.today()
    e1 = services.enrol(beneficiary=child, site=ref["site"], admitted_on=today, muac_mm=110)
    e2 = services.enrol(beneficiary=mother, site=ref["site"], admitted_on=today, muac_mm=220)
    services.discharge(enrolment=e1, outcome="cured", on=today)
    services.discharge(enrolment=e2, outcome="defaulted", on=today)
    otp = compute("OTP", today - timedelta(days=1), today)
    assert otp.cure_rate == 100.0 and otp.meets_sphere is True
    tsfp = compute("TSFP", today - timedelta(days=1), today)
    assert tsfp.default_rate == 100.0 and tsfp.meets_sphere is False
    empty = compute("OTP", today - timedelta(days=99), today - timedelta(days=98))
    assert empty.meets_sphere is None
    dvs = data_value_set("202612", today - timedelta(days=1), today)
    assert any(v["orgUnit"] == "OrgUnit0001" and v["value"] == "1" for v in dvs["dataValues"])


def test_dashboard_requires_login(client, db):
    assert client.get("/").status_code == 302


def test_dashboard_renders(client, user):
    client.force_login(user)
    r = client.get("/")
    assert r.status_code == 200 and b"Programme performance" in r.content
