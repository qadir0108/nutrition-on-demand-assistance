from celery import shared_task

from .services import mark_defaulters


@shared_task
def nightly_defaulter_sweep() -> int:
    return mark_defaulters()
