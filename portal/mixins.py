"""
Common mixins for all MS Portal views.
"""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class MemberStateRequiredMixin(LoginRequiredMixin):
    """
    Ensures the logged-in user belongs to a member state.
    APPM staff without a member_state FK are denied access.
    """

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        if request.user.is_authenticated and not getattr(request.user, "member_state_id", None):
            raise PermissionDenied("This portal is for member-state users only.")
        return response

    @property
    def member_state(self):
        return self.request.user.member_state
