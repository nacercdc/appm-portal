"""
members/models.py
-----------------
Sprint 0 — Custom User model and MemberState.
AUTH_USER_MODEL = 'members.User' must be set BEFORE the first migration.
"""
import secrets

from django.contrib.auth.models import AbstractUser, Group
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class MemberState(models.Model):
    """Represents an Africa CDC member state participating in APPM."""

    class Status(models.TextChoices):
        PENDING    = "PENDING",    _("Pending Agreement")
        ACTIVE     = "ACTIVE",     _("Active")
        SUSPENDED  = "SUSPENDED",  _("Suspended")
        CLOSED     = "CLOSED",     _("Closed")

    ms_id    = models.CharField(max_length=10, unique=True, editable=False,
                                help_text="Auto-generated, immutable MS reference (e.g. MS-001)")
    name     = models.CharField(max_length=200)
    country  = models.CharField(max_length=100)
    region   = models.CharField(max_length=100, blank=True)
    status   = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    primary_contact_name  = models.CharField(max_length=200, blank=True)
    primary_contact_email = models.EmailField(blank=True)
    primary_contact_phone = models.CharField(max_length=50, blank=True)
    class AgreementStatus(models.TextChoices):
        PENDING  = "PENDING",  _("Pending Acceptance")
        ACCEPTED = "ACCEPTED", _("Accepted")

    base_currency = models.CharField(max_length=3, default="USD",
                                     help_text="ISO 4217 — e.g. USD, EUR (ADL-030)")
    agreement_status = models.CharField(
        max_length=20, choices=AgreementStatus.choices,
        default=AgreementStatus.PENDING,
        help_text="Current agreement acceptance status (M02 gate — BR-WF002-02)"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Member State"
        verbose_name_plural = "Member States"

    def __str__(self):
        return f"{self.ms_id} — {self.name}"

    def has_accepted_agreement(self):
        """Returns True if this MS has an accepted agreement for the current version.
        Used as gate for WF-005 inquiry submission (BR-WF002-02)."""
        return self.agreement_status == self.AgreementStatus.ACCEPTED

    def save(self, *args, **kwargs):
        if not self.ms_id:
            last = MemberState.objects.order_by("-pk").first()
            next_num = (last.pk + 1) if last else 1
            self.ms_id = f"MS-{next_num:03d}"
        super().save(*args, **kwargs)


class DeliveryAddress(models.Model):
    """Delivery addresses for a member state (multiple allowed)."""
    member_state = models.ForeignKey(MemberState, on_delete=models.CASCADE,
                                     related_name="delivery_addresses")
    label        = models.CharField(max_length=100, help_text="e.g. 'Central Medical Stores'")
    street       = models.CharField(max_length=255)
    city         = models.CharField(max_length=100)
    country      = models.CharField(max_length=100)
    postal_code  = models.CharField(max_length=20, blank=True)
    contact_name = models.CharField(max_length=200, blank=True)
    contact_phone = models.CharField(max_length=50, blank=True)
    is_default   = models.BooleanField(default=False)

    class Meta:
        verbose_name = "Delivery Address"
        verbose_name_plural = "Delivery Addresses"
        ordering = ["-is_default", "label"]

    def __str__(self):
        return f"{self.member_state.ms_id} / {self.label}"


class User(AbstractUser):
    """
    Custom User model.
    Every user belongs either to an MS (member_state FK) or is APPM staff.
    AUTH_USER_MODEL = 'members.User'
    """
    member_state       = models.ForeignKey(MemberState, null=True, blank=True,
                                           on_delete=models.PROTECT,
                                           related_name="users",
                                           help_text="Null for APPM staff accounts")
    is_appm_staff      = models.BooleanField(default=False,
                                             help_text="Grants access to APPMAdminSite")
    preferred_language = models.CharField(max_length=10, default="en",
                                          choices=[("en","English"),("fr","French"),("pt","Portuguese")])
    phone              = models.CharField(max_length=50, blank=True)
    must_change_password = models.BooleanField(default=True,
                                               help_text="Force password change on first login (ADL-027)")
    created_by         = models.ForeignKey("self", null=True, blank=True,
                                           on_delete=models.SET_NULL,
                                           related_name="created_users")

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        org = self.member_state.ms_id if self.member_state else "APPM"
        return f"{self.get_full_name() or self.username} ({org})"

    def save(self, *args, **kwargs):
        # Keep Django's built-in is_staff in sync with is_appm_staff.
        # APPMAdminSite.has_permission() checks is_staff; MSPortalSite does not.
        self.is_staff = self.is_appm_staff
        super().save(*args, **kwargs)

    @property
    def role_group(self):
        """Returns the user's single APPM/MS role group name, or None."""
        return self.groups.values_list("name", flat=True).first()


class UserInvite(models.Model):
    """
    One-time invite token that lets a new user set their password.
    Created by APPM-R06 (admin) when provisioning a new account (ADL-027).

    Business rules:
      INV-01  Token is cryptographically random (32-byte hex).
      INV-02  Invite expires after 7 days.
      INV-03  Once accepted the token cannot be reused.
      INV-04  Only one active (non-accepted, non-expired) invite per user.
    """
    class Status(models.TextChoices):
        PENDING  = "PENDING",  _("Pending")
        ACCEPTED = "ACCEPTED", _("Accepted")
        EXPIRED  = "EXPIRED",  _("Expired")
        REVOKED  = "REVOKED",  _("Revoked")

    user       = models.ForeignKey(
        "User", on_delete=models.CASCADE, related_name="invites",
        help_text="User account this invite is for",
    )
    email      = models.EmailField(help_text="Address the invite was sent to")
    role_group = models.ForeignKey(
        Group, null=True, blank=True, on_delete=models.SET_NULL,
        help_text="Role group to assign on acceptance",
    )
    token      = models.CharField(max_length=64, unique=True, editable=False,
                                  help_text="One-time accept token (INV-01)")
    status     = models.CharField(max_length=20, choices=Status.choices,
                                  default=Status.PENDING)
    expires_at = models.DateTimeField(help_text="Invite expiry — 7 days from creation (INV-02)")
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        "User", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="invites_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering     = ["-created_at"]
        verbose_name = "User Invite"
        verbose_name_plural = "User Invites"

    def __str__(self):
        return f"Invite → {self.email} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.token:
            self.token = secrets.token_hex(32)   # INV-01
        if not self.expires_at:
            self.expires_at = timezone.now() + timezone.timedelta(days=7)  # INV-02
        super().save(*args, **kwargs)

    @property
    def is_valid(self):
        """True if invite can still be used (PENDING and not expired)."""
        return (
            self.status == self.Status.PENDING
            and self.expires_at > timezone.now()
        )

    def accept(self):
        """Mark invite as accepted (INV-03)."""
        self.status = self.Status.ACCEPTED
        self.accepted_at = timezone.now()
        # Assign role group to user
        if self.role_group:
            self.user.groups.add(self.role_group)
        self.user.must_change_password = False
        self.user.save(update_fields=["must_change_password"])
        self.save(update_fields=["status", "accepted_at"])

    def revoke(self):
        """Mark invite as revoked."""
        self.status = self.Status.REVOKED
        self.save(update_fields=["status"])
