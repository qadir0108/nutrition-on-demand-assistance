"""People enrolled for assistance, and the smartcards that identify them at the site."""

import hashlib
import hmac
from datetime import date

from django.conf import settings
from django.db import models

from apps.core.models import BaseModel, Site


def pseudonymise(value: str) -> str:
    """Keyed hash for identifiers (national ID, phone) so they can be matched but not read."""
    key = settings.NODAA["PSEUDONYM_SALT"].encode()
    normalised = "".join(value.split()).upper().encode()
    return hmac.new(key, normalised, hashlib.sha256).hexdigest()


class Beneficiary(BaseModel):
    class Category(models.TextChoices):
        CHILD = "child", "Child 6-59 months"
        PBWG = "pbwg", "Pregnant or breastfeeding woman/girl"

    class Sex(models.TextChoices):
        FEMALE = "F", "Female"
        MALE = "M", "Male"

    category = models.CharField(max_length=8, choices=Category.choices)
    given_name = models.CharField(max_length=120)
    family_name = models.CharField(max_length=120, blank=True)
    sex = models.CharField(max_length=1, choices=Sex.choices)
    date_of_birth = models.DateField()
    dob_estimated = models.BooleanField(default=False)
    caregiver_name = models.CharField(max_length=200, blank=True)
    phone_hash = models.CharField(max_length=64, blank=True, db_index=True)
    national_id_hash = models.CharField(max_length=64, blank=True, db_index=True)
    registration_site = models.ForeignKey(
        Site, on_delete=models.PROTECT, related_name="registered_beneficiaries"
    )
    external_ref = models.CharField(
        max_length=64, blank=True, help_text="ID in a national or partner registry"
    )

    class Meta:
        verbose_name_plural = "beneficiaries"
        indexes = [models.Index(fields=["registration_site", "category"])]

    def __str__(self) -> str:
        return f"{self.category}:{str(self.id)[:8]}"

    def age_in_months(self, on: date | None = None) -> int:
        on = on or date.today()
        months = (on.year - self.date_of_birth.year) * 12 + on.month - self.date_of_birth.month
        if on.day < self.date_of_birth.day:
            months -= 1
        return max(months, 0)

    def set_phone(self, phone: str) -> None:
        self.phone_hash = pseudonymise(phone) if phone else ""

    def set_national_id(self, national_id: str) -> None:
        self.national_id_hash = pseudonymise(national_id) if national_id else ""


class SmartCard(BaseModel):
    """A contactless card held by the caregiver. One active card per beneficiary."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        LOST = "lost", "Reported lost"
        DAMAGED = "damaged", "Damaged"
        REVOKED = "revoked", "Revoked"

    uid = models.CharField(max_length=32, unique=True, help_text="Card serial (not a secret)")
    beneficiary = models.ForeignKey(Beneficiary, on_delete=models.PROTECT, related_name="cards")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    status_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["beneficiary"],
                condition=models.Q(status="active"),
                name="uniq_active_card_per_beneficiary",
            )
        ]

    def __str__(self) -> str:
        return f"card {self.uid} ({self.status})"
