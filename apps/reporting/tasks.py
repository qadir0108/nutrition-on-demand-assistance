import json
import logging
from datetime import date, timedelta

from celery import shared_task

from .dhis2 import data_value_set

log = logging.getLogger(__name__)


@shared_task
def monthly_dhis2_export(year: int, month: int) -> int:
    start = date(year, month, 1)
    # Last day of the month; date ranges are inclusive, so the next month's 1st is excluded.
    end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    payload = data_value_set(f"{year}{month:02d}", start, end)
    # In production this POSTs to /api/dataValueSets with a service account (see docs).
    log.info("dhis2 export prepared values=%s", len(payload["dataValues"]))
    return len(json.dumps(payload))
