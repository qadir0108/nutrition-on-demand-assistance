"""Loads reference data and a synthetic demo dataset. Never contains real beneficiary data."""

import random
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.beneficiaries.models import Beneficiary, SmartCard
from apps.core.models import AdminArea, Country, Membership, Partner, Site
from apps.programmes import services
from apps.programmes.models import Commodity, Programme


def load_reference_data():
    rutf, _ = Commodity.objects.get_or_create(
        code="RUTF", defaults={"name": "Ready-to-use therapeutic food", "grams_per_unit": 92}
    )
    rusf, _ = Commodity.objects.get_or_create(
        code="RUSF", defaults={"name": "Ready-to-use supplementary food", "grams_per_unit": 100}
    )
    Programme.objects.get_or_create(
        kind="OTP",
        defaults={
            "name": "Outpatient Therapeutic Programme",
            "visit_interval_days": 7,
            "default_commodity": rutf,
        },
    )
    Programme.objects.get_or_create(
        kind="TSFP",
        defaults={
            "name": "Targeted Supplementary Feeding Programme",
            "visit_interval_days": 14,
            "default_commodity": rusf,
        },
    )


class Command(BaseCommand):
    help = "Seed reference data and synthetic demo beneficiaries."

    def add_arguments(self, parser):
        parser.add_argument("--beneficiaries", type=int, default=60)
        parser.add_argument("--password", default="demo-password-123")

    @transaction.atomic
    def handle(self, *args, **opts):
        rng = random.Random(42)  # noqa: S311  # nosec B311 - synthetic data only
        load_reference_data()
        country, _ = Country.objects.get_or_create(iso3="XKX", defaults={"name": "Demoland"})
        region, _ = AdminArea.objects.get_or_create(
            pcode="XK01", defaults={"country": country, "level": 1, "name": "North Region"}
        )
        partner, _ = Partner.objects.get_or_create(
            short_name="DEMO-NGO", defaults={"name": "Demo Nutrition Partner", "country": country}
        )
        sites = [
            Site.objects.get_or_create(
                code=f"XK01-S{i}",
                defaults={
                    "name": f"Demo Health Centre {i}",
                    "area": region,
                    "partner": partner,
                    "dhis2_org_unit": f"DemoOrgU{i:03d}",
                },
            )[0]
            for i in (1, 2)
        ]
        User = get_user_model()
        user, created = User.objects.get_or_create(username="demo.supervisor")
        if created:
            user.set_password(opts["password"])
            user.save()
        for site in sites:
            Membership.objects.get_or_create(
                user=user, site=site, defaults={"role": "site_supervisor"}
            )

        today = date.today()
        for n in range(opts["beneficiaries"]):
            site = rng.choice(sites)
            is_child = rng.random() < 0.8
            dob = (
                today - timedelta(days=rng.randint(200, 1700))
                if is_child
                else today - timedelta(days=rng.randint(6500, 11000))
            )
            ben = Beneficiary.objects.create(
                category="child" if is_child else "pbwg",
                given_name=f"Demo{n:03d}",
                sex=rng.choice("FM") if is_child else "F",
                date_of_birth=dob,
                registration_site=site,
                caregiver_name="Synthetic caregiver",
            )
            SmartCard.objects.create(uid=f"DEMO{n:06d}", beneficiary=ben, issued_by=user)
            admitted = today - timedelta(days=rng.randint(20, 120))
            muac = rng.randint(100, 124) if is_child else rng.randint(200, 229)
            try:
                enr = services.enrol(
                    beneficiary=ben,
                    site=site,
                    admitted_on=admitted,
                    muac_mm=muac,
                    weight_kg=round(rng.uniform(5, 12), 1),
                    user=user,
                )
            except services.DomainError:
                continue
            visit_day = admitted
            for _ in range(rng.randint(1, 8)):
                visit_day += timedelta(days=enr.programme.visit_interval_days)
                if visit_day > today or enr.status != "active":
                    break
                muac = min(muac + rng.randint(0, 6), 250)
                services.record_visit(
                    enrolment=enr,
                    visit_date=visit_day,
                    muac_mm=muac,
                    weight_kg=round(rng.uniform(5, 12), 1),
                    card_uid=f"DEMO{n:06d}",
                    user=user,
                )
                enr.refresh_from_db()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {opts['beneficiaries']} synthetic beneficiaries; login demo.supervisor"
            )
        )
