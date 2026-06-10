from django.contrib.admin import AdminSite


class APPMAdminSite(AdminSite):
    """Back-office for 6 APPM roles.  Mounted at /admin/"""
    site_header  = "APPM Back-Office"
    site_title   = "APPM Administration"
    index_title  = "African Pooled Procurement Mechanism — Back Office"
    site_url     = None  # hide "view site" link


class MSPortalSite(AdminSite):
    """Portal for 7 MS roles.  Mounted at /portal/"""
    site_header  = "APPM Member-State Portal"
    site_title   = "APPM Portal"
    index_title  = "African Pooled Procurement Mechanism — Member-State Portal"
    site_url     = None


appm_admin = APPMAdminSite(name="appm_admin")
ms_portal   = MSPortalSite(name="ms_portal")
