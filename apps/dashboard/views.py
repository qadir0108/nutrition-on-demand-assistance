from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.core.models import Site
from apps.core.permissions import site_ids_for
from apps.programmes.models import Enrolment
from apps.reporting.indicators import SPHERE, compute


@login_required
def home(request):
    sites = site_ids_for(request.user, aggregate=True)
    end = date.today()
    start = end - timedelta(days=90)
    return render(
        request,
        "dashboard/home.html",
        {
            "indicators": [compute(p, start, end, sites) for p in ("OTP", "TSFP")],
            "sphere": SPHERE,
            "start": start,
            "end": end,
            "sites": Site.objects.filter(pk__in=sites),
            "active": Enrolment.objects.filter(
                site__in=sites, status="active"
            ).count(),  # a count only
        },
    )
