"""Event handlers. Each one validates its payload with a serializer and calls a domain service,
so offline and online writes obey exactly the same rules."""

from datetime import date

from rest_framework import serializers

from apps.beneficiaries.models import Beneficiary, SmartCard
from apps.beneficiaries.serializers import BeneficiarySerializer
from apps.core import audit
from apps.core.models import Site
from apps.core.permissions import site_ids_for
from apps.programmes import services
from apps.programmes.models import Enrolment


class Rejected(Exception):
    pass


def _check_site(user, site_id):
    if site_id not in site_ids_for(user, write=True):
        raise Rejected("not assigned to site")


def register_beneficiary(user, event_id, payload):
    payload = {**payload, "id": payload.get("id") or event_id}
    ser = BeneficiarySerializer(data=payload)
    if not ser.is_valid():
        raise Rejected(str(ser.errors))
    _check_site(user, ser.validated_data["registration_site"].pk)
    obj = ser.save(id=payload["id"])
    audit.record(user, "beneficiary.registered", obj, via="sync")
    return obj.pk


class _CardIn(serializers.Serializer):
    uid = serializers.CharField(max_length=32)
    beneficiary = serializers.PrimaryKeyRelatedField(queryset=Beneficiary.objects.all())


def issue_card(user, event_id, payload):
    ser = _CardIn(data=payload)
    if not ser.is_valid():
        raise Rejected(str(ser.errors))
    ben = ser.validated_data["beneficiary"]
    _check_site(user, ben.registration_site_id)
    if SmartCard.objects.filter(uid=ser.validated_data["uid"]).exists():
        raise Rejected("card uid already issued")
    SmartCard.objects.filter(beneficiary=ben, status="active").update(
        status="revoked", status_reason="replaced"
    )
    card = SmartCard.objects.create(uid=ser.validated_data["uid"], beneficiary=ben, issued_by=user)
    audit.record(user, "card.issued", card, via="sync")
    return card.pk


class _AdmitIn(serializers.Serializer):
    id = serializers.UUIDField(required=False, help_text="Enrolment id generated on the device")
    beneficiary = serializers.PrimaryKeyRelatedField(queryset=Beneficiary.objects.all())
    site = serializers.PrimaryKeyRelatedField(queryset=Site.objects.all())
    admitted_on = serializers.DateField()
    muac_mm = serializers.IntegerField(min_value=50, max_value=400)
    oedema = serializers.BooleanField(default=False)
    weight_kg = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)


def admit(user, event_id, payload):
    ser = _AdmitIn(data=payload)
    if not ser.is_valid():
        raise Rejected(str(ser.errors))
    d = ser.validated_data
    _check_site(user, d["site"].pk)
    try:
        return services.enrol(
            beneficiary=d["beneficiary"],
            site=d["site"],
            admitted_on=d["admitted_on"],
            muac_mm=d["muac_mm"],
            oedema=d["oedema"],
            weight_kg=d.get("weight_kg"),
            user=user,
            enrolment_id=d.get("id") or event_id,
        ).pk
    except services.DomainError as exc:
        raise Rejected(str(exc)) from exc


class _VisitIn(serializers.Serializer):
    enrolment = serializers.PrimaryKeyRelatedField(queryset=Enrolment.objects.all())
    visit_date = serializers.DateField()
    muac_mm = serializers.IntegerField(min_value=50, max_value=400)
    oedema = serializers.BooleanField(default=False)
    weight_kg = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    height_cm = serializers.DecimalField(max_digits=5, decimal_places=1, required=False)
    card_uid = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_visit_date(self, value):
        if value > date.today():
            raise serializers.ValidationError("visit date is in the future")
        return value


def record_visit(user, event_id, payload):
    ser = _VisitIn(data=payload)
    if not ser.is_valid():
        raise Rejected(str(ser.errors))
    d = ser.validated_data
    _check_site(user, d["enrolment"].site_id)
    try:
        result = services.record_visit(device_event_id=event_id, user=user, **d)
    except services.DomainError as exc:
        raise Rejected(str(exc)) from exc
    return result.visit.pk


HANDLERS = {
    "beneficiary.register": register_beneficiary,
    "card.issue": issue_card,
    "enrolment.admit": admit,
    "visit.record": record_visit,
}
