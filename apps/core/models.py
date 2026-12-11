"""Shared building blocks: UUID keys, timestamps, the organisational hierarchy and the audit log."""

import uuid

from django.conf import settings
from django.db import models


class BaseModel(models.Model):
    """UUID primary key (safe to generate offline on devices) plus audit timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Country(BaseModel):
    iso3 = models.CharField(max_length=3, unique=True)
    name = models.CharField(max_length=120)

    class Meta:
        verbose_name_plural = "countries"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class AdminArea(BaseModel):
    """Administrative boundary (state / region / district), stored as a self-referencing tree."""

    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="areas")
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    level = models.PositiveSmallIntegerField(help_text="1 = first sub-national level")
    pcode = models.CharField(max_length=32, unique=True, help_text="OCHA P-code")
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["pcode"]

    def __str__(self) -> str:
        return f"{self.name} ({self.pcode})"


class Partner(BaseModel):
    """Cooperating partner (NGO or government) that runs nutrition sites."""

    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=40, unique=True)
    country = models.ForeignKey(Country, on_delete=models.PROTECT, related_name="partners")
    is_government = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.short_name


class Site(BaseModel):
    """Nutrition site / health facility where OTP and TSFP services are delivered."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=200)
    area = models.ForeignKey(AdminArea, on_delete=models.PROTECT, related_name="sites")
    partner = models.ForeignKey(Partner, on_delete=models.PROTECT, related_name="sites")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    dhis2_org_unit = models.CharField(
        max_length=11, blank=True, help_text="DHIS2 organisation unit UID for exports"
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} {self.name}"


class Membership(BaseModel):
    """Grants a user a role at one or more sites. Data access is always scoped by membership."""

    class Role(models.TextChoices):
        ENUMERATOR = "enumerator", "Enumerator (field staff)"
        SITE_SUPERVISOR = "site_supervisor", "Site supervisor"
        PROGRAMME_OFFICER = "programme_officer", "Programme officer"
        ME_OFFICER = "me_officer", "M&E officer (read-only, aggregated)"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=32, choices=Role.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "site"], name="uniq_membership_user_site")
        ]

    def __str__(self) -> str:
        return f"{self.user} @ {self.site.code} ({self.role})"


class AuditLog(models.Model):
    """Append-only record of every state-changing action. Never updated or deleted by the app."""

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=64)
    object_type = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64)
    request_id = models.CharField(max_length=64, blank=True)
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-at"]
        indexes = [models.Index(fields=["object_type", "object_id"])]

    def __str__(self) -> str:
        return f"{self.at:%Y-%m-%d %H:%M} {self.action} {self.object_type}:{self.object_id}"
