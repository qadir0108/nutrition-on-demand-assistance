from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.core import audit
from apps.core.permissions import SiteScopedPermission, site_ids_for

from .models import Beneficiary, SmartCard
from .serializers import BeneficiarySerializer, CardStatusSerializer, SmartCardSerializer


class BeneficiaryViewSet(viewsets.ModelViewSet):
    serializer_class = BeneficiarySerializer
    permission_classes = [SiteScopedPermission]
    filterset_fields = ["category", "registration_site"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        return Beneficiary.objects.filter(registration_site__in=site_ids_for(self.request.user))

    @staticmethod
    def get_site_id(obj):
        return obj.registration_site_id

    def perform_create(self, serializer):
        site = serializer.validated_data["registration_site"]
        if site.pk not in site_ids_for(self.request.user, write=True):
            raise PermissionDenied("You are not assigned to this site.")
        obj = serializer.save()
        audit.record(self.request.user, "beneficiary.registered", obj, category=obj.category)

    def perform_update(self, serializer):
        obj = serializer.save()
        audit.record(
            self.request.user, "beneficiary.updated", obj, fields=sorted(serializer.validated_data)
        )

    @action(detail=False, url_path="by-card/(?P<uid>[A-Za-z0-9]+)")
    def by_card(self, request, uid=None):
        """Look up the beneficiary behind an active card tapped at the site."""
        card = (
            SmartCard.objects.select_related("beneficiary")
            .filter(
                uid=uid,
                status=SmartCard.Status.ACTIVE,
                beneficiary__registration_site__in=site_ids_for(request.user),
            )
            .first()
        )
        if card is None:
            return Response({"detail": "No active card."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(card.beneficiary).data)


class SmartCardViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = SmartCardSerializer
    permission_classes = [SiteScopedPermission]
    filterset_fields = ["status", "beneficiary"]

    def get_queryset(self):
        return SmartCard.objects.filter(
            beneficiary__registration_site__in=site_ids_for(self.request.user)
        )

    @staticmethod
    def get_site_id(obj):
        return obj.beneficiary.registration_site_id

    @transaction.atomic
    def perform_create(self, serializer):
        ben = serializer.validated_data["beneficiary"]
        if ben.registration_site_id not in site_ids_for(self.request.user, write=True):
            raise PermissionDenied("You are not assigned to this site.")
        # Issuing a new card replaces any active one (lost-card replacement flow).
        for old in SmartCard.objects.select_for_update().filter(
            beneficiary=ben, status=SmartCard.Status.ACTIVE
        ):
            old.status, old.status_reason = SmartCard.Status.REVOKED, "replaced"
            old.save(update_fields=["status", "status_reason", "updated_at"])
            audit.record(self.request.user, "card.revoked", old, reason="replaced")
        card = serializer.save(issued_by=self.request.user)
        audit.record(self.request.user, "card.issued", card)

    @extend_schema(request=CardStatusSerializer, responses=SmartCardSerializer)
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        card = self.get_object()
        ser = CardStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        card.status = ser.validated_data["status"]
        card.status_reason = ser.validated_data["reason"]
        card.save(update_fields=["status", "status_reason", "updated_at"])
        audit.record(request.user, "card.deactivated", card, status=card.status)
        return Response(SmartCardSerializer(card).data)
