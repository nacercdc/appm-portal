from django.contrib.admin import AdminSite
from django.contrib.auth.forms import AuthenticationForm


class MSPortalAuthenticationForm(AuthenticationForm):
    """
    Login form for the MS portal.
    Uses Django's base AuthenticationForm which only checks is_active —
    NOT AdminAuthenticationForm which additionally requires is_staff.
    Portal access is controlled by MSPortalSite.has_permission() instead.
    """
    pass


class APPMAdminSite(AdminSite):
    """Back-office for 6 APPM roles.  Mounted at /admin/"""
    site_header = "APPM Back-Office"
    site_title  = "APPM Administration"
    index_title = "African Pooled Procurement Mechanism — Back Office"
    site_url    = None

    def has_permission(self, request):
        """Allow active users with is_staff=True (all APPM roles)."""
        return request.user.is_active and request.user.is_staff

    def has_module_perms(self, request, app_label):
        """
        All APPM staff can see every registered app in the back-office index.
        Individual ModelAdmin views still control per-object CRUD via their
        own has_*_permission overrides (many already check is_appm_staff).
        Superusers always pass through Django's default logic.
        """
        if request.user.is_active and request.user.is_staff:
            return True
        return super().has_module_perms(request, app_label)


    def index(self, request, extra_context=None):
        """Inject M13 dashboard aggregations into the index context."""
        from appm.dashboard import appm_dashboard_context
        extra_context = extra_context or {}
        try:
            extra_context.update(appm_dashboard_context(request))
        except Exception:
            pass  # dashboard failures must never block admin access
        return super().index(request, extra_context=extra_context)

class MSPortalSite(AdminSite):
    """Portal for 7 MS roles.  Mounted at /portal/"""
    site_header    = "APPM Member-State Portal"
    site_title     = "APPM Portal"
    index_title    = "African Pooled Procurement Mechanism — Member-State Portal"
    site_url       = None
    login_template = "ms_portal/login.html"
    login_form     = MSPortalAuthenticationForm

    def has_permission(self, request):
        """
        Allow active MS users (have a member_state) OR superusers.
        MS users do NOT need is_staff — they are portal-only accounts.
        """
        user = request.user
        return user.is_active and (
            user.is_superuser or
            (hasattr(user, 'member_state') and user.member_state is not None)
        )


    def index(self, request, extra_context=None):
        """Inject M13 MS-scoped dashboard aggregations into the index context."""
        from appm.dashboard import ms_dashboard_context
        extra_context = extra_context or {}
        try:
            extra_context.update(ms_dashboard_context(request))
        except Exception:
            pass  # dashboard failures must never block portal access
        return super().index(request, extra_context=extra_context)

appm_admin = APPMAdminSite(name="appm_admin")
ms_portal   = MSPortalSite(name="ms_portal")
