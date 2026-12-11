from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.core.permissions import SiteScopedPermission, site_ids_for

from . import services
from .models import Enrolment, Visit
from .serializers import DischargeSerializer, EnrolmentSerializer, VisitSerializer


class EnrolmentViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = EnrolmentSerializer
    permission_classes = [SiteScopedPermission]
    filterset_fields = ["status", "site", "programme__kind", "beneficiary"]

    def get_queryset(self):
        return Enrolment.objects.select_related("programme").filter(
            site__in=site_ids_for(self.request.user)
        )

    @staticmethod
    def get_site_id(obj):
        return obj.site_id

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if d["site"].pk not in site_ids_for(request.user, write=True):
            raise PermissionDenied("You are not assigned to this site.")
        try:
            enrolment = services.enrol(
                beneficiary=d["beneficiary"],
                site=d["site"],
                admitted_on=d["admitted_on"],
                muac_mm=d["admission_muac_mm"],
                oedema=d.get("admission_oedema", False),
                weight_kg=d.get("admission_weight_kg"),
                user=request.user,
            )
        except services.DomainError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(self.get_serializer(enrolment).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=DischargeSerializer, responses=EnrolmentSerializer)
    @action(detail=True, methods=["post"])
    def discharge(self, request, pk=None):
        enrolment = self.get_object()
        ser = DischargeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            services.discharge(enrolment=enrolment, user=request.user, **ser.validated_data)
        except services.DomainError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(self.get_serializer(enrolment).data)


class VisitViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = VisitSerializer
    permission_classes = [SiteScopedPermission]
    filterset_fields = ["enrolment"]

    def get_queryset(self):
        return Visit.objects.prefetch_related("distributions__commodity").filter(
            enrolment__site__in=site_ids_for(self.request.user)
        )

    @staticmethod
    def get_site_id(obj):
        return obj.enrolment.site_id

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if d["enrolment"].site_id not in site_ids_for(request.user, write=True):
            raise PermissionDenied("You are not assigned to this site.")
        try:
            result = services.record_visit(
                enrolment=d["enrolment"],
                visit_date=d["visit_date"],
                muac_mm=d["muac_mm"],
                oedema=d.get("oedema", False),
                weight_kg=d.get("weight_kg"),
                height_cm=d.get("height_cm"),
                card_uid=d.get("card_uid", ""),
                user=request.user,
            )
        except services.DomainError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        body = self.get_serializer(result.visit).data
        body["outcome"] = result.outcome
        return Response(body, status=status.HTTP_201_CREATED)
