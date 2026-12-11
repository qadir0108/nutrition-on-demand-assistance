from django.contrib import admin

from .models import Commodity, Distribution, Enrolment, Programme, Visit

admin.site.register([Programme, Commodity])


class VisitInline(admin.TabularInline):
    model = Visit
    extra = 0
    fields = ("visit_date", "muac_mm", "weight_kg", "oedema", "next_visit_on")
    readonly_fields = fields


@admin.register(Enrolment)
class EnrolmentAdmin(admin.ModelAdmin):
    list_display = ("beneficiary", "programme", "site", "admitted_on", "status", "outcome")
    list_filter = ("programme", "status", "outcome", "site")
    inlines = [VisitInline]


@admin.register(Distribution)
class DistributionAdmin(admin.ModelAdmin):
    list_display = ("visit", "commodity", "quantity", "card_uid")
