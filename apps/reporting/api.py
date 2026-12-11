from datetime import date, timedelta

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import site_ids_for

from .indicators import compute


class IndicatorOut(serializers.Serializer):
    programme = serializers.CharField()
    admissions = serializers.IntegerField()
    exits = serializers.IntegerField()
    cured = serializers.IntegerField()
    died = serializers.IntegerField()
    defaulted = serializers.IntegerField()
    non_response = serializers.IntegerField()
    transferred = serializers.IntegerField()
    cure_rate = serializers.FloatField(allow_null=True)
    death_rate = serializers.FloatField(allow_null=True)
    default_rate = serializers.FloatField(allow_null=True)
    meets_sphere = serializers.BooleanField(allow_null=True)


class IndicatorView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter("start", str), OpenApiParameter("end", str)],
        responses=IndicatorOut(many=True),
    )
    def get(self, request):
        end = date.fromisoformat(request.query_params.get("end", date.today().isoformat()))
        start = date.fromisoformat(
            request.query_params.get("start", (end - timedelta(days=90)).isoformat())
        )
        sites = site_ids_for(request.user, aggregate=True)
        return Response([compute(p, start, end, sites).as_dict() for p in ("OTP", "TSFP")])
