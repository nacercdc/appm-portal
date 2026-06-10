"""
catalogue/admin.py
------------------
M03 — Product Catalogue & Search

APPMAdminSite:
  ProductCategory   — CRUD (APPM-R02 Procurement Officer)
  Product           — full lifecycle management, FSM actions
  ProductShortlist  — visible for admin oversight

MSPortalSite:
  Product           — read-only browse + shortlist action (BR-WF003-01)
                      requires accepted agreement (BR-WF003-04)
  ProductShortlist  — user's own shortlist
"""
from django.contrib import admin, messages
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from appm.admin_sites import appm_admin, ms_portal
from .models import ProductCategory, Product, ProductShortlist


# ── APPM Back-Office ────────────────────────────────────────────

@admin.register(ProductCategory, site=appm_admin)
class ProductCategoryAPPMAdmin(admin.ModelAdmin):
    list_display  = ("code", "name", "is_active", "created_at")
    list_filter   = ("is_active",)
    search_fields = ("code", "name")
    readonly_fields = ("code", "created_at")


@admin.register(Product, site=appm_admin)
class ProductAPPMAdmin(admin.ModelAdmin):
    list_display  = ("product_id", "name", "category", "formulation",
                     "who_pq_status", "status", "published_at")
    list_filter   = ("status", "category", "who_pq_status")
    search_fields = ("product_id", "name", "therapeutic_area", "formulation")
    readonly_fields = ("product_id", "published_at", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("product_id", "name", "category", "description")}),
        (_("Specification"), {
            "fields": ("therapeutic_area", "formulation", "pack_size",
                       "unit_of_measure", "who_pq_status", "specifications")
        }),
        (_("Status"), {"fields": ("status", "published_by", "published_at")}),
        (_("Ownership"), {"fields": ("created_by", "created_at", "updated_at"),
                          "classes": ("collapse",)}),
    )
    actions = ["activate_products", "deactivate_products"]

    def activate_products(self, request, queryset):
        count = 0
        for obj in queryset.filter(status=Product.Status.DRAFT):
            obj.activate(published_by=request.user)
            obj.save()
            count += 1
        self.message_user(request, f"{count} product(s) activated in catalogue.")
    activate_products.short_description = "Activate selected draft products"

    def deactivate_products(self, request, queryset):
        count = 0
        for obj in queryset.filter(status=Product.Status.ACTIVE):
            obj.deactivate()
            obj.save()
            count += 1
        self.message_user(request, f"{count} product(s) deactivated.")
    deactivate_products.short_description = "Deactivate selected active products"


@admin.register(ProductShortlist, site=appm_admin)
class ProductShortlistAPPMAdmin(admin.ModelAdmin):
    list_display  = ("user", "product", "created_at")
    list_filter   = ("product__category",)
    search_fields = ("user__username", "product__name", "product__product_id")
    readonly_fields = ("user", "product", "created_at")

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False


# ── MS Portal ──────────────────────────────────────────────────

class CatalogueAgreementGateMixin:
    """
    BR-WF003-04: Redirect to agreement acceptance if MS has no accepted agreement.
    Applied to all MS-facing catalogue views.
    """
    def changelist_view(self, request, extra_context=None):
        user = request.user
        if (not user.is_superuser and user.member_state
                and not user.member_state.has_accepted_agreement()):
            self.message_user(
                request,
                "Your organisation has not yet accepted the current platform agreement. "
                "Please accept the agreement before accessing the product catalogue (BR-WF003-04).",
                level=messages.WARNING,
            )
        return super().changelist_view(request, extra_context)


@admin.register(Product, site=ms_portal)
class ProductMSAdmin(CatalogueAgreementGateMixin, admin.ModelAdmin):
    """
    MS users browse active products only — read-only (BR-WF003-01).
    Pricing is never shown (BR-WF003-02).
    """
    list_display  = ("product_id", "name", "category", "therapeutic_area",
                     "formulation", "pack_size", "unit_of_measure", "who_pq_status")
    list_filter   = ("category", "therapeutic_area", "who_pq_status")
    search_fields = ("product_id", "name", "therapeutic_area", "formulation")
    readonly_fields = ("product_id", "name", "category", "description",
                       "therapeutic_area", "formulation", "pack_size",
                       "unit_of_measure", "who_pq_status", "specifications",
                       "published_at")
    # No pricing fields (BR-WF003-02)
    fieldsets = (
        (None, {"fields": ("product_id", "name", "category", "description")}),
        (_("Specification"), {
            "fields": ("therapeutic_area", "formulation", "pack_size",
                       "unit_of_measure", "who_pq_status", "specifications")
        }),
    )
    actions = ["shortlist_product"]

    def get_queryset(self, request):
        # BR-WF003-01: MS sees only ACTIVE products
        return super().get_queryset(request).filter(status=Product.Status.ACTIVE)

    def shortlist_product(self, request, queryset):
        """BR-WF003-03: shortlisting is a draft — not a procurement commitment."""
        user = request.user
        added = 0
        for product in queryset:
            _, created = ProductShortlist.objects.get_or_create(user=user, product=product)
            if created:
                added += 1
        self.message_user(
            request,
            f"{added} product(s) added to your shortlist. "
            "Shortlisting does not constitute a procurement commitment (BR-WF003-03).",
        )
    shortlist_product.short_description = "Add selected products to my shortlist (draft only)"

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False


@admin.register(ProductShortlist, site=ms_portal)
class ProductShortlistMSAdmin(admin.ModelAdmin):
    """MS user's personal shortlist."""
    list_display  = ("product", "created_at")
    readonly_fields = ("user", "product", "created_at")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(user=request.user)

    def has_view_permission(self, request, obj=None):  return True
    def has_add_permission(self, request):             return False
    def has_change_permission(self, request, obj=None): return False
