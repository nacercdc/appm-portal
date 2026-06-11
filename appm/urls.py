from django.urls import path, include
from .admin_sites import appm_admin, ms_portal

urlpatterns = [
    path("admin/",   appm_admin.urls),
    path("portal/",  ms_portal.urls),
    path("rosetta/", include("rosetta.urls")),
    path("api/v1/",  include("api.urls")),
    path("ms/",      include("portal.urls", namespace="portal")),
]
