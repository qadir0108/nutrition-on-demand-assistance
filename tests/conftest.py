from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.beneficiaries.models import Beneficiary
from apps.core.management.commands.seed_demo import load_reference_data
from apps.core.models import AdminArea, Country, Membership, Partner, Site


@pytest.fixture
def ref(db):
    load_reference_data()
    country = Country.objects.create(iso3="XKX", name="Demoland")
    area = AdminArea.objects.create(country=country, level=1, pcode="XK01", name="North")
    partner = Partner.objects.create(name="Partner", short_name="P1", country=country)
    site = Site.objects.create(
        code="S1", name="Site 1", area=area, partner=partner, dhis2_org_unit="OrgUnit0001"
    )
    other = Site.objects.create(code="S2", name="Site 2", area=area, partner=partner)
    return {"site": site, "other_site": other}


@pytest.fixture
def user(ref):
    u = get_user_model().objects.create_user("enumerator", password="x" * 12)
    Membership.objects.create(user=u, site=ref["site"], role="enumerator")
    return u


@pytest.fixture
def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def child(ref):
    return Beneficiary.objects.create(
        category="child",
        given_name="Test",
        sex="F",
        date_of_birth=date.today() - timedelta(days=400),
        registration_site=ref["site"],
    )


@pytest.fixture
def mother(ref):
    return Beneficiary.objects.create(
        category="pbwg",
        given_name="Test",
        sex="F",
        date_of_birth=date.today() - timedelta(days=9000),
        registration_site=ref["site"],
    )
