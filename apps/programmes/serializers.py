from rest_framework import serializers

from .models import Distribution, Enrolment, Visit


class EnrolmentSerializer(serializers.ModelSerializer):
    programme = serializers.SlugRelatedField(slug_field="kind", read_only=True)

    class Meta:
        model = Enrolment
        fields = [
            "id",
            "beneficiary",
            "programme",
            "site",
            "admitted_on",
            "admission_muac_mm",
            "admission_weight_kg",
            "admission_oedema",
            "status",
            "outcome",
            "discharged_on",
        ]
        read_only_fields = ["programme", "status", "outcome", "discharged_on"]


class DistributionSerializer(serializers.ModelSerializer):
    commodity = serializers.SlugRelatedField(slug_field="code", read_only=True)

    class Meta:
        model = Distribution
        fields = ["commodity", "quantity", "card_uid"]


class VisitSerializer(serializers.ModelSerializer):
    card_uid = serializers.CharField(write_only=True, required=False, allow_blank=True)
    distributions = DistributionSerializer(many=True, read_only=True)

    class Meta:
        model = Visit
        fields = [
            "id",
            "enrolment",
            "visit_date",
            "muac_mm",
            "weight_kg",
            "height_cm",
            "oedema",
            "next_visit_on",
            "card_uid",
            "distributions",
        ]
        read_only_fields = ["next_visit_on"]


class DischargeSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=["died", "transferred", "defaulted"])
    on = serializers.DateField()
