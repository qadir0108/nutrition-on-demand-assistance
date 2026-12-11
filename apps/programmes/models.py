"""Treatment programmes, enrolments, follow-up visits and commodity distributions (CMAM)."""

from django.conf import settings
from django.db import models

from apps.beneficiaries.models import Beneficiary
from apps.core.models import BaseModel, Site


class Programme(BaseModel):
    class Kind(models.TextChoices):
        OTP = "OTP", "Outpatient Therapeutic Programme (SAM)"
        TSFP = "TSFP", "Targeted Supplementary Feeding Programme (MAM)"

    kind = models.CharField(max_length=4, choices=Kind.choices, unique=True)
    name = models.CharField(max_length=120)
    visit_interval_days = models.PositiveSmallIntegerField(default=14)
    default_commodity = models.ForeignKey(
        "Commodity", on_delete=models.PROTECT, null=True, related_name="+"
    )

    def __str__(self) -> str:
        return self.kind


class Commodity(BaseModel):
    code = models.CharField(max_length=16, unique=True, help_text="e.g. RUTF, RUSF, SC+")
    name = models.CharField(max_length=120)
    unit = models.CharField(max_length=16, default="sachet")
    grams_per_unit = models.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        verbose_name_plural = "commodities"

    def __str__(self) -> str:
        return self.code


class Enrolment(BaseModel):
    """One treatment episode. A beneficiary has at most one open enrolment at a time."""

    class Status(models.TextChoices):
        ACTIVE = "active", "In treatment"
        DISCHARGED = "discharged", "Discharged"

    class Outcome(models.TextChoices):
        CURED = "cured", "Cured"
        DEFAULTED = "defaulted", "Defaulted"
        DIED = "died", "Died"
        NON_RESPONSE = "non_response", "Non-response"
        TRANSFERRED = "transferred", "Transferred / referred"

    beneficiary = models.ForeignKey(
        Beneficiary, on_delete=models.PROTECT, related_name="enrolments"
    )
    programme = models.ForeignKey(Programme, on_delete=models.PROTECT, related_name="enrolments")
    site = models.ForeignKey(Site, on_delete=models.PROTECT, related_name="enrolments")
    admitted_on = models.DateField()
    admission_muac_mm = models.PositiveSmallIntegerField()
    admission_weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    admission_oedema = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    outcome = models.CharField(max_length=12, choices=Outcome.choices, blank=True)
    discharged_on = models.DateField(null=True, blank=True)
    enrolled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["beneficiary"],
                condition=models.Q(status="active"),
                name="uniq_open_enrolment_per_beneficiary",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status="active", outcome="")
                    | (models.Q(status="discharged") & ~models.Q(outcome=""))
                ),
                name="enrolment_outcome_matches_status",
            ),
        ]
        indexes = [models.Index(fields=["site", "status", "admitted_on"])]

    def __str__(self) -> str:
        return f"{self.programme.kind} {self.beneficiary} {self.admitted_on}"


class Visit(BaseModel):
    """Follow-up visit with anthropometry. Created online or replayed from an offline device."""

    enrolment = models.ForeignKey(Enrolment, on_delete=models.PROTECT, related_name="visits")
    visit_date = models.DateField()
    muac_mm = models.PositiveSmallIntegerField()
    weight_kg = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    height_cm = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    oedema = models.BooleanField(default=False)
    next_visit_on = models.DateField(null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    device_event_id = models.UUIDField(
        null=True, blank=True, unique=True, help_text="Idempotency key from the offline client"
    )

    class Meta:
        ordering = ["visit_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrolment", "visit_date"], name="uniq_visit_per_enrolment_day"
            )
        ]


class Distribution(BaseModel):
    """Commodity handed over at a visit, confirmed by a card tap."""

    visit = models.ForeignKey(Visit, on_delete=models.PROTECT, related_name="distributions")
    commodity = models.ForeignKey(Commodity, on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField()
    card_uid = models.CharField(max_length=32, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="distribution_quantity_positive"
            )
        ]
