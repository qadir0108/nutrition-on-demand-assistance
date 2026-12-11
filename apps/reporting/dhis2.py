"""Builds a DHIS2 dataValueSet so national health information systems get the same numbers.
Data element UIDs are per-country configuration; the mapping below is an example."""

from datetime import date

from apps.core.models import Site

from .indicators import compute

EXAMPLE_DATA_ELEMENTS = {
    ("OTP", "admissions"): "nodaaOTPadm",
    ("OTP", "cured"): "nodaaOTPcur",
    ("OTP", "died"): "nodaaOTPdie",
    ("OTP", "defaulted"): "nodaaOTPdef",
    ("TSFP", "admissions"): "nodaaTSFadm",
    ("TSFP", "cured"): "nodaaTSFcur",
    ("TSFP", "died"): "nodaaTSFdie",
    ("TSFP", "defaulted"): "nodaaTSFdef",
}


def data_value_set(period: str, start: date, end: date, mapping=None) -> dict:
    """period is a DHIS2 period id such as 202612 (monthly)."""
    mapping = mapping or EXAMPLE_DATA_ELEMENTS
    values = []
    for site in Site.objects.exclude(dhis2_org_unit=""):
        for programme in ("OTP", "TSFP"):
            ind = compute(programme, start, end, site_ids=[site.pk]).as_dict()
            for (prog, field), uid in mapping.items():
                if prog == programme:
                    values.append(
                        {
                            "dataElement": uid,
                            "period": period,
                            "orgUnit": site.dhis2_org_unit,
                            "value": str(ind[field]),
                        }
                    )
    return {"dataValues": values}
