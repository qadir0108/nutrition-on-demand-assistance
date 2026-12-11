from django.contrib import admin

from .models import Beneficiary, SmartCard


@admin.register(Beneficiary)
class BeneficiaryAdmin(admin.ModelAdmin):
    list_display = ("id", "category", "sex", "date_of_birth", "registration_site", "created_at")
    list_filter = ("category", "registration_site")
    exclude = ("phone_hash", "national_id_hash")


@admin.register(SmartCard)
class SmartCardAdmin(admin.ModelAdmin):
    list_display = ("uid", "beneficiary", "status", "issued_at")
    list_filter = ("status",)
    search_fields = ("uid",)
