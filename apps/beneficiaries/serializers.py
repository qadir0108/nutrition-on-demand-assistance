from rest_framework import serializers

from .models import Beneficiary, SmartCard


class BeneficiarySerializer(serializers.ModelSerializer):
    phone = serializers.CharField(write_only=True, required=False, allow_blank=True)
    national_id = serializers.CharField(write_only=True, required=False, allow_blank=True)
    age_months = serializers.SerializerMethodField()

    class Meta:
        model = Beneficiary
        fields = [
            "id",
            "category",
            "given_name",
            "family_name",
            "sex",
            "date_of_birth",
            "dob_estimated",
            "caregiver_name",
            "registration_site",
            "external_ref",
            "phone",
            "national_id",
            "age_months",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_age_months(self, obj) -> int:
        return obj.age_in_months()

    def _apply_identifiers(self, instance, phone, national_id):
        if phone is not None:
            instance.set_phone(phone)
        if national_id is not None:
            instance.set_national_id(national_id)

    def create(self, validated_data):
        phone = validated_data.pop("phone", None)
        national_id = validated_data.pop("national_id", None)
        instance = Beneficiary(**validated_data)
        self._apply_identifiers(instance, phone, national_id)
        instance.save()
        return instance

    def update(self, instance, validated_data):
        phone = validated_data.pop("phone", None)
        national_id = validated_data.pop("national_id", None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        self._apply_identifiers(instance, phone, national_id)
        instance.save()
        return instance


class SmartCardSerializer(serializers.ModelSerializer):
    class Meta:
        model = SmartCard
        fields = ["id", "uid", "beneficiary", "status", "status_reason", "issued_at"]
        read_only_fields = ["status", "status_reason", "issued_at"]
        # DRF 3.18 validates conditional unique constraints. Issuing a card deliberately
        # replaces the active one (SmartCardViewSet.perform_create revokes it in the same
        # transaction), so the "one active card" constraint is enforced by the database.
        validators = []


class CardStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[s for s in SmartCard.Status.values if s != "active"])
    reason = serializers.CharField(max_length=200)
