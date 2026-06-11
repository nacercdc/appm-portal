"""
api/permissions.py
------------------
Custom DRF permission classes for the APPM API.
"""
from rest_framework.permissions import BasePermission


class IsAPPMStaff(BasePermission):
    """Allow access only to APPM internal staff (is_appm_staff=True)."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "is_appm_staff", False)
        )


class IsMSUser(BasePermission):
    """Allow access only to MS portal users (have a member_state)."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "member_state_id", None) is not None
        )


class IsAPPMStaffOrMSUser(BasePermission):
    """Allow any authenticated user with either role."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return (
            getattr(request.user, "is_appm_staff", False)
            or getattr(request.user, "member_state_id", None) is not None
        )
