"""Single router for all v1 resources so the OpenAPI document stays in one place."""

from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.beneficiaries.api import BeneficiaryViewSet, SmartCardViewSet
from apps.programmes.api import EnrolmentViewSet, VisitViewSet
from apps.reporting.api import IndicatorView
from apps.sync.api import SyncBatchView

router = DefaultRouter()
router.register("beneficiaries", BeneficiaryViewSet, basename="beneficiary")
router.register("smartcards", SmartCardViewSet, basename="smartcard")
router.register("enrolments", EnrolmentViewSet, basename="enrolment")
router.register("visits", VisitViewSet, basename="visit")

urlpatterns = router.urls + [
    path("sync/batches", SyncBatchView.as_view(), name="sync-batches"),
    path("indicators", IndicatorView.as_view(), name="indicators"),
]
