"""
catalogue/models.py
-------------------
M03 — Product Catalogue & Search (Sprint 2)

Models
  ProductCategory  : top-level grouping (e.g. Essential Medicines)
  Product          : individual catalogue entry — NO pricing (BR-WF003-02)
  ProductShortlist : per-user draft shortlist — not a procurement commitment (BR-WF003-03)

FSM (Product.status):
  DRAFT -> ACTIVE -> INACTIVE

Business rules enforced here:
  BR-WF003-01  Read-only for MS users (enforced in admin layer)
  BR-WF003-02  No pricing fields on Product model
  BR-WF003-03  ProductShortlist is a draft convenience record only
  BR-WF003-04  Catalogue access requires accepted agreement (enforced in admin/view)

References: WF-003, FR-M03-001/002/003
"""
from django.db import models
from django.utils.translation import gettext_lazy as _
from django_fsm import FSMField, transition


class ProductCategory(models.Model):
    """Top-level product grouping (e.g. Essential Medicines, Medical Devices)."""
    code        = models.CharField(max_length=10, unique=True, editable=False,
                                   help_text="Auto-generated (e.g. CAT-001)")
    name        = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    is_active   = models.BooleanField(default=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Product Category"
        verbose_name_plural = "Product Categories"

    def __str__(self):
        return f"{self.code} — {self.name}"

    def save(self, *args, **kwargs):
        if not self.code:
            count = ProductCategory.objects.count() + 1
            self.code = f"CAT-{count:03d}"
        super().save(*args, **kwargs)


class Product(models.Model):
    """
    An APPM catalogue product entry.
    Pricing is NEVER stored here (BR-WF003-02) — it appears in quotations only.
    """

    class Status(models.TextChoices):
        DRAFT    = "DRAFT",    _("Draft")
        ACTIVE   = "ACTIVE",   _("Active")
        INACTIVE = "INACTIVE", _("Inactive / Discontinued")

    class WHOPQStatus(models.TextChoices):
        PREQUALIFIED    = "PREQUALIFIED",    _("WHO Prequalified")
        PENDING         = "PENDING",         _("PQ Pending")
        NOT_APPLICABLE  = "NOT_APPLICABLE",  _("Not Applicable")

    product_id       = models.CharField(max_length=15, unique=True, editable=False,
                                        help_text="Auto-generated (e.g. PROD-001)")
    name             = models.CharField(max_length=300)
    category         = models.ForeignKey(ProductCategory, on_delete=models.PROTECT,
                                         related_name="products")
    description      = models.TextField(blank=True)

    # Specification fields
    therapeutic_area = models.CharField(max_length=200, blank=True,
                                        help_text="e.g. Anti-malarials, HIV/AIDS, Vaccines")
    formulation      = models.CharField(max_length=200, blank=True,
                                        help_text="e.g. Tablet 500mg, Oral suspension 250mg/5ml")
    pack_size        = models.CharField(max_length=100, blank=True,
                                        help_text="e.g. 1000 tablets/bottle, 100 vials/box")
    unit_of_measure  = models.CharField(max_length=50, blank=True,
                                        help_text="e.g. Tablet, Vial, Unit, Bottle")
    who_pq_status    = models.CharField(max_length=20, choices=WHOPQStatus.choices,
                                        default=WHOPQStatus.NOT_APPLICABLE)
    specifications   = models.TextField(blank=True,
                                        help_text="Technical specifications, storage conditions, etc.")

    # Status & lifecycle
    status           = FSMField(default=Status.DRAFT, choices=Status.choices, protected=True)
    created_by       = models.ForeignKey("members.User", null=True, on_delete=models.SET_NULL,
                                         related_name="products_created")
    published_by     = models.ForeignKey("members.User", null=True, blank=True,
                                         on_delete=models.SET_NULL, related_name="products_published")
    published_at     = models.DateTimeField(null=True, blank=True)
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]
        verbose_name = "Product"
        verbose_name_plural = "Products"

    def __str__(self):
        return f"{self.product_id} — {self.name} [{self.formulation}]"

    def save(self, *args, **kwargs):
        if not self.product_id:
            count = Product.objects.count() + 1
            self.product_id = f"PROD-{count:03d}"
        super().save(*args, **kwargs)

    # ── FSM transitions ──────────────────────────────────────────

    @transition(field=status, source=Status.DRAFT, target=Status.ACTIVE)
    def activate(self, published_by=None):
        """APPM Procurement Officer publishes the product to the catalogue."""
        from django.utils import timezone
        self.published_at = timezone.now()
        if published_by:
            self.published_by = published_by

    @transition(field=status, source=Status.ACTIVE, target=Status.INACTIVE)
    def deactivate(self):
        """Deactivate — product no longer available. Record retained (BR-WF003-03)."""

    @transition(field=status, source=Status.INACTIVE, target=Status.ACTIVE)
    def reactivate(self):
        """Re-activate a previously deactivated product."""


class ProductShortlist(models.Model):
    """
    A draft convenience record linking an MS user to products of interest.
    Not a procurement commitment (BR-WF003-03).
    Populated when MS user clicks 'Shortlist' in the catalogue.
    """
    user        = models.ForeignKey("members.User", on_delete=models.CASCADE,
                                    related_name="shortlisted_products")
    product     = models.ForeignKey(Product, on_delete=models.CASCADE,
                                    related_name="shortlisted_by")
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "product")]
        verbose_name = "Product Shortlist Entry"
        verbose_name_plural = "Product Shortlist Entries"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} → {self.product.product_id}"
