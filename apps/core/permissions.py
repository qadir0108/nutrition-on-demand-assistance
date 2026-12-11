"""Site-scoped authorisation: a user sees and changes only data from sites they belong to."""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Membership

# Roles that work with individual beneficiary records (read and write).
RECORD_ROLES = {
    Membership.Role.ENUMERATOR,
    Membership.Role.SITE_SUPERVISOR,
    Membership.Role.PROGRAMME_OFFICER,
}


WRITE_ROLES = RECORD_ROLES


def site_ids_for(user, write: bool = False, aggregate: bool = False) -> set:
    """Sites the user may act on.

    Record-level access (the default, and all writes) is limited to RECORD_ROLES, so an
    M&E officer never sees individual beneficiaries. aggregate=True returns every assigned
    site and is used only by indicator endpoints that return counts and rates.
    """
    if not user.is_authenticated:
        return set()
    qs = Membership.objects.filter(user=user)
    if write or not aggregate:
        qs = qs.filter(role__in=RECORD_ROLES)
    return set(qs.values_list("site_id", flat=True))


class SiteScopedPermission(BasePermission):
    """Object must belong to one of the user's sites; writes need a write-capable role."""

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        site_id = view.get_site_id(obj)
        return site_id in site_ids_for(request.user, write=request.method not in SAFE_METHODS)
