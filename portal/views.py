"""
MS Portal views — member-state-scoped browser UI.

All views require login + a member_state on the user account.
HTMX actions return partial HTML fragments (HX-Trigger on success).
"""
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
)
from django_fsm import TransitionNotAllowed

from agreements.models import AgreementVersion, MSAgreementAcceptance
from complaints.models import CaseNote, Complaint
from documents.models import Document, DocStatus
from funding.models import FundingAllocation
from inquiries.models import Inquiry
from notifications.models import Notification
from orders.models import Order
from planning.models import PlanningCycle, ProcurementPlan, ProcurementPlanItem
from quotations.models import Quotation
from receipts.models import ReceiptNote
from shipments.models import Shipment

from .forms import (
    CaseNoteForm, ComplaintForm, DeliveryAddressForm,
    DocumentUploadForm, InquiryForm, InquiryLineItemFormSet,
    MemberStateProfileForm,
    ProcurementPlanForm, ProcurementPlanItemFormSet,
)
from .mixins import MemberStateRequiredMixin


# ──────────────────────────── Auth ────────────────────────────────────────────

class PortalLoginView(auth_views.LoginView):
    template_name = "portal/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        return reverse_lazy("portal:dashboard")


class PortalLogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("portal:login")


# ──────────────────────────── Dashboard ───────────────────────────────────────

class DashboardView(MemberStateRequiredMixin, TemplateView):
    template_name = "portal/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ms = self.member_state
        ctx.update(
            {
                "open_inquiries": Inquiry.objects.filter(
                    member_state=ms
                ).exclude(status__in=[Inquiry.Status.ACCEPTED, Inquiry.Status.REJECTED]).count(),
                "pending_quotations": Quotation.objects.filter(
                    inquiry__member_state=ms, status=Quotation.Status.ISSUED
                ).count(),
                "active_orders": Order.objects.filter(
                    member_state=ms
                ).exclude(status__in=[Order.Status.COMPLETED, Order.Status.CANCELLED]).count(),
                "in_transit_shipments": Shipment.objects.filter(
                    order__member_state=ms, status="IN_TRANSIT"
                ).count(),
                "recent_inquiries": Inquiry.objects.filter(member_state=ms).order_by(
                    "-created_at"
                )[:5],
                "recent_orders": Order.objects.filter(member_state=ms).order_by(
                    "-created_at"
                )[:5],
                "pending_documents": Document.objects.filter(
                    member_state=ms, status=DocStatus.DRAFT
                ).count(),
            }
        )
        return ctx


# ──────────────────────────── Inquiries ───────────────────────────────────────

class InquiryListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/inquiries/list.html"
    context_object_name = "inquiries"
    paginate_by = 20

    def get_queryset(self):
        qs = Inquiry.objects.filter(member_state=self.member_state).order_by("-created_at")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Inquiry.Status.choices
        ctx["active_status"] = self.request.GET.get("status", "")
        return ctx


class InquiryCreateView(MemberStateRequiredMixin, CreateView):
    template_name = "portal/inquiries/create.html"
    form_class = InquiryForm

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx["formset"] = InquiryLineItemFormSet(self.request.POST)
        else:
            ctx["formset"] = InquiryLineItemFormSet()
        return ctx

    def form_valid(self, form):
        ctx = self.get_context_data()
        formset = ctx["formset"]
        if formset.is_valid():
            inquiry = form.save(commit=False)
            inquiry.member_state = self.member_state
            inquiry.submitted_by = self.request.user
            inquiry.save()
            formset.instance = inquiry
            formset.save()
            messages.success(self.request, f"Inquiry {inquiry.inquiry_id} created.")
            return redirect("portal:inquiry_detail", pk=inquiry.pk)
        return self.render_to_response(self.get_context_data(form=form))


class InquiryDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/inquiries/detail.html"
    context_object_name = "inquiry"

    def get_queryset(self):
        return Inquiry.objects.filter(member_state=self.member_state).prefetch_related(
            "line_items__product"
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        inquiry = self.object
        ctx["quotations"] = Quotation.objects.filter(inquiry=inquiry)
        return ctx


def inquiry_submit(request, pk):
    """HTMX POST — submit an inquiry for APPM review."""
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    inquiry = get_object_or_404(Inquiry, pk=pk, member_state=request.user.member_state)
    if request.method == "POST":
        try:
            inq = Inquiry.objects.get(pk=pk)
            inq.submit()
            inq.save()
            inq = Inquiry.objects.get(pk=pk)
            if request.headers.get("HX-Request"):
                return render(
                    request,
                    "portal/partials/inquiry_status_badge.html",
                    {"inquiry": inq},
                )
            messages.success(request, "Inquiry submitted.")
        except TransitionNotAllowed:
            messages.error(request, "Cannot submit inquiry in its current state.")
    return redirect("portal:inquiry_detail", pk=pk)


# ──────────────────────────── Quotations ──────────────────────────────────────

class QuotationListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/quotations/list.html"
    context_object_name = "quotations"
    paginate_by = 20

    def get_queryset(self):
        return Quotation.objects.filter(
            inquiry__member_state=self.member_state
        ).select_related("inquiry").order_by("-created_at")


class QuotationDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/quotations/detail.html"
    context_object_name = "quotation"

    def get_queryset(self):
        return Quotation.objects.filter(
            inquiry__member_state=self.member_state
        ).prefetch_related("line_items__product")


def quotation_accept(request, pk):
    """HTMX POST — MS user accepts a quotation."""
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    quotation = get_object_or_404(
        Quotation, pk=pk, inquiry__member_state=request.user.member_state
    )
    if request.method == "POST":
        try:
            q = Quotation.objects.get(pk=pk)
            q.accept()
            q.save()
            q = Quotation.objects.get(pk=pk)
            if request.headers.get("HX-Request"):
                return render(
                    request,
                    "portal/partials/quotation_status_badge.html",
                    {"quotation": q},
                )
            messages.success(request, "Quotation accepted.")
        except TransitionNotAllowed:
            messages.error(request, "Cannot accept quotation in its current state.")
    return redirect("portal:quotation_detail", pk=pk)


# ──────────────────────────── Orders ──────────────────────────────────────────

class OrderListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/orders/list.html"
    context_object_name = "orders"
    paginate_by = 20

    def get_queryset(self):
        return Order.objects.filter(member_state=self.member_state).order_by("-created_at")


class OrderDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/orders/detail.html"
    context_object_name = "order"

    def get_queryset(self):
        return Order.objects.filter(
            member_state=self.member_state
        ).prefetch_related("line_items__product", "shipments")


# ──────────────────────────── Documents ───────────────────────────────────────

class DocumentListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/documents/list.html"
    context_object_name = "documents"
    paginate_by = 20

    def get_queryset(self):
        return Document.objects.filter(
            member_state=self.member_state, is_confidential=False
        ).order_by("-created_at")


class DocumentUploadView(MemberStateRequiredMixin, CreateView):
    template_name = "portal/documents/upload.html"
    form_class = DocumentUploadForm

    def form_valid(self, form):
        doc = form.save(commit=False)
        doc.member_state = self.member_state
        doc.uploaded_by = self.request.user
        doc.save()
        messages.success(self.request, f"Document {doc.doc_id} uploaded.")
        return redirect("portal:document_detail", pk=doc.pk)


class DocumentDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/documents/detail.html"
    context_object_name = "document"

    def get_queryset(self):
        return Document.objects.filter(
            member_state=self.member_state, is_confidential=False
        ).prefetch_related("versions")


def document_submit(request, pk):
    """HTMX POST — submit a document for APPM verification."""
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    doc = get_object_or_404(
        Document, pk=pk, member_state=request.user.member_state, is_confidential=False
    )
    if request.method == "POST":
        try:
            d = Document.objects.get(pk=pk)
            d.submit()
            d.save()
            d = Document.objects.get(pk=pk)
            if request.headers.get("HX-Request"):
                return render(
                    request,
                    "portal/partials/document_status_badge.html",
                    {"document": d},
                )
            messages.success(request, "Document submitted for verification.")
        except TransitionNotAllowed:
            messages.error(request, "Cannot submit document in its current state.")
    return redirect("portal:document_detail", pk=pk)


# ──────────────────────────── Profile ─────────────────────────────────────────

class ProfileView(MemberStateRequiredMixin, TemplateView):
    template_name = "portal/profile/view.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["ms"] = self.member_state
        ctx["users"] = self.member_state.users.all().order_by("username")
        return ctx


class ProfileEditView(MemberStateRequiredMixin, TemplateView):
    template_name = "portal/profile/edit.html"

    def get(self, request, *args, **kwargs):
        form = MemberStateProfileForm(instance=self.member_state)
        return render(request, self.template_name, {"form": form, "ms": self.member_state})

    def post(self, request, *args, **kwargs):
        form = MemberStateProfileForm(request.POST, instance=self.member_state)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated.")
            return redirect("portal:profile")
        return render(request, self.template_name, {"form": form, "ms": self.member_state})


# ──────────────────────────── Delivery Addresses ──────────────────────────────

class AddressListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/addresses/list.html"
    context_object_name = "addresses"

    def get_queryset(self):
        return self.member_state.delivery_addresses.all()


class AddressCreateView(MemberStateRequiredMixin, CreateView):
    template_name = "portal/addresses/form.html"
    form_class = DeliveryAddressForm

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["action"] = "Add"
        return ctx

    def form_valid(self, form):
        addr = form.save(commit=False)
        addr.member_state = self.member_state
        if addr.is_default:
            self.member_state.delivery_addresses.update(is_default=False)
        addr.save()
        messages.success(self.request, "Delivery address added.")
        return redirect("portal:address_list")


class AddressEditView(MemberStateRequiredMixin, TemplateView):
    template_name = "portal/addresses/form.html"

    def _get_address(self):
        from members.models import DeliveryAddress
        return get_object_or_404(
            DeliveryAddress, pk=self.kwargs["pk"], member_state=self.member_state
        )

    def get(self, request, *args, **kwargs):
        addr = self._get_address()
        form = DeliveryAddressForm(instance=addr)
        return render(request, self.template_name, {"form": form, "action": "Edit", "address": addr})

    def post(self, request, *args, **kwargs):
        addr = self._get_address()
        form = DeliveryAddressForm(request.POST, instance=addr)
        if form.is_valid():
            if form.cleaned_data.get("is_default"):
                self.member_state.delivery_addresses.exclude(pk=addr.pk).update(is_default=False)
            form.save()
            messages.success(request, "Address updated.")
            return redirect("portal:address_list")
        return render(request, self.template_name, {"form": form, "action": "Edit", "address": addr})


def address_delete(request, pk):
    """POST only — delete a delivery address."""
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    from members.models import DeliveryAddress
    addr = get_object_or_404(DeliveryAddress, pk=pk, member_state=request.user.member_state)
    if request.method == "POST":
        addr.delete()
        messages.success(request, "Address deleted.")
    return redirect("portal:address_list")


# ──────────────────────────── Receipts ────────────────────────────────────────

class ReceiptListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/receipts/list.html"
    context_object_name = "receipts"
    paginate_by = 20

    def get_queryset(self):
        return ReceiptNote.objects.filter(
            member_state=self.member_state
        ).select_related("shipment").order_by("-created_at")


class ReceiptDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/receipts/detail.html"
    context_object_name = "receipt"

    def get_queryset(self):
        return ReceiptNote.objects.filter(
            member_state=self.member_state
        ).prefetch_related("line_items__product")


def receipt_submit(request, pk):
    """HTMX POST — submit a receipt note."""
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    receipt = get_object_or_404(ReceiptNote, pk=pk, member_state=request.user.member_state)
    if request.method == "POST":
        try:
            r = ReceiptNote.objects.get(pk=pk)
            r.submit()
            r.save()
            r = ReceiptNote.objects.get(pk=pk)
            if request.headers.get("HX-Request"):
                return render(request, "portal/partials/receipt_status_badge.html", {"receipt": r})
            messages.success(request, "Receipt note submitted.")
        except TransitionNotAllowed:
            messages.error(request, "Cannot submit receipt note in its current state.")
    return redirect("portal:receipt_detail", pk=pk)


# ──────────────────────────── Complaints ──────────────────────────────────────

class ComplaintListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/complaints/list.html"
    context_object_name = "complaints"
    paginate_by = 20

    def get_queryset(self):
        return Complaint.objects.filter(
            member_state=self.member_state
        ).order_by("-created_at")


class ComplaintCreateView(MemberStateRequiredMixin, TemplateView):
    template_name = "portal/complaints/create.html"

    def get(self, request, *args, **kwargs):
        form = ComplaintForm(self.member_state)
        return render(request, self.template_name, {"form": form})

    def post(self, request, *args, **kwargs):
        form = ComplaintForm(self.member_state, request.POST)
        if form.is_valid():
            complaint = form.save(commit=False)
            complaint.member_state = self.member_state
            complaint.submitted_by = request.user
            complaint.save()
            messages.success(request, f"Complaint {complaint.complaint_id} submitted.")
            return redirect("portal:complaint_detail", pk=complaint.pk)
        return render(request, self.template_name, {"form": form})


class ComplaintDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/complaints/detail.html"
    context_object_name = "complaint"

    def get_queryset(self):
        return Complaint.objects.filter(
            member_state=self.member_state
        ).prefetch_related("case_notes__author")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["note_form"] = CaseNoteForm()
        # Only show non-internal notes to MS users
        ctx["case_notes"] = self.object.case_notes.filter(is_internal=False)
        return ctx

    def post(self, request, *args, **kwargs):
        """Add a case note."""
        self.object = self.get_object()
        form = CaseNoteForm(request.POST)
        if form.is_valid():
            CaseNote.objects.create(
                complaint=self.object,
                author=request.user,
                note=form.cleaned_data["note"],
                is_internal=False,
            )
            messages.success(request, "Note added.")
            return redirect("portal:complaint_detail", pk=self.object.pk)
        ctx = self.get_context_data()
        ctx["note_form"] = form
        return self.render_to_response(ctx)


# ──────────────────────────── Notifications ───────────────────────────────────

class NotificationListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/notifications/list.html"
    context_object_name = "notifications"
    paginate_by = 30

    def get_queryset(self):
        return Notification.objects.filter(
            recipient=self.request.user
        ).order_by("-created_at")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["unread_count"] = Notification.objects.filter(
            recipient=self.request.user, is_read=False
        ).count()
        return ctx


def notification_mark_read(request, pk):
    """HTMX POST — mark a single notification as read."""
    if not request.user.is_authenticated:
        raise PermissionDenied
    from django.utils import timezone
    notif = get_object_or_404(Notification, pk=pk, recipient=request.user)
    if request.method == "POST":
        notif.is_read = True
        notif.read_at = timezone.now()
        notif.save(update_fields=["is_read", "read_at"])
        if request.headers.get("HX-Request"):
            return render(request, "portal/partials/notification_row.html", {"notif": notif})
    return redirect("portal:notification_list")


def notification_mark_all_read(request):
    """POST — mark all notifications as read."""
    if not request.user.is_authenticated:
        raise PermissionDenied
    if request.method == "POST":
        from django.utils import timezone
        Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
        messages.success(request, "All notifications marked as read.")
    return redirect("portal:notification_list")


# ──────────────────────────── Shipments ───────────────────────────────────────

class ShipmentListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/shipments/list.html"
    context_object_name = "shipments"
    paginate_by = 20

    def get_queryset(self):
        qs = Shipment.objects.filter(
            member_state=self.member_state
        ).select_related("order").order_by("-created_at")
        status = self.request.GET.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = Shipment.Status.choices
        ctx["current_status"] = self.request.GET.get("status", "")
        return ctx


class ShipmentDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/shipments/detail.html"
    context_object_name = "shipment"

    def get_queryset(self):
        return Shipment.objects.filter(
            member_state=self.member_state
        ).select_related("order").prefetch_related("line_items__product")


# ──────────────────────────── Funding Visibility ──────────────────────────────

class FundingListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/funding/list.html"
    context_object_name = "allocations"
    paginate_by = 30

    def get_queryset(self):
        return FundingAllocation.objects.filter(
            order__member_state=self.member_state
        ).select_related("funding_source", "order").order_by("-allocation_date")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from django.db.models import Sum
        total = FundingAllocation.objects.filter(
            order__member_state=self.member_state
        ).aggregate(total=Sum("committed_amount"))["total"] or 0
        ctx["total_committed"] = total
        return ctx


# ──────────────────────────── Procurement Planning ────────────────────────────

class PlanListView(MemberStateRequiredMixin, ListView):
    template_name = "portal/planning/list.html"
    context_object_name = "plans"
    paginate_by = 20

    def get_queryset(self):
        return ProcurementPlan.objects.filter(
            member_state=self.member_state
        ).select_related("cycle").order_by("-created_at")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["open_cycles"] = PlanningCycle.objects.filter(
            status=PlanningCycle.Status.OPEN
        ).order_by("-year")
        return ctx


class PlanCreateView(MemberStateRequiredMixin, TemplateView):
    template_name = "portal/planning/create.html"

    def _get_form_and_formset(self, data=None):
        # is_valid() works without a parent instance; instance is set before save().
        form = ProcurementPlanForm(self.member_state, data)
        formset = ProcurementPlanItemFormSet(data)
        return form, formset

    def get(self, request, *args, **kwargs):
        form, formset = self._get_form_and_formset()
        return render(request, self.template_name, {"form": form, "formset": formset})

    def post(self, request, *args, **kwargs):
        form, formset = self._get_form_and_formset(request.POST)
        if form.is_valid() and formset.is_valid():
            plan = form.save(commit=False)
            plan.member_state = self.member_state
            plan.created_by = request.user
            plan.save()
            # Set instance BEFORE save so the inline FK is correctly populated.
            formset.instance = plan
            formset.save()
            messages.success(request, f"Procurement plan {plan.plan_id} created.")
            return redirect("portal:plan_detail", pk=plan.pk)
        return render(request, self.template_name, {"form": form, "formset": formset})


class PlanDetailView(MemberStateRequiredMixin, DetailView):
    template_name = "portal/planning/detail.html"
    context_object_name = "plan"

    def get_queryset(self):
        return ProcurementPlan.objects.filter(
            member_state=self.member_state
        ).select_related("cycle").prefetch_related("items__product")


def plan_submit(request, pk):
    """HTMX POST — submit a procurement plan for APPM review."""
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    plan = get_object_or_404(ProcurementPlan, pk=pk, member_state=request.user.member_state)
    if request.method == "POST":
        try:
            plan.submit()
            plan.save()
            plan = ProcurementPlan.objects.get(pk=pk)
            if request.headers.get("HX-Request"):
                return render(request, "portal/partials/plan_status_badge.html", {"plan": plan})
            messages.success(request, f"Plan {plan.plan_id} submitted for review.")
        except TransitionNotAllowed:
            messages.error(request, "Cannot submit plan in its current state.")
    return redirect("portal:plan_detail", pk=pk)


# ──────────────────────────── Agreement / MoU ─────────────────────────────────

class AgreementView(MemberStateRequiredMixin, TemplateView):
    """
    Single-page agreement hub:
    - Shows the current published AgreementVersion (if any)
    - Shows the MS's acceptance status
    - Lists prior acceptances for audit trail
    BR-WF002-05: user must mark document as viewed before Accept button is enabled.
    """
    template_name = "portal/agreements/view.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ms = self.member_state

        # Current published agreement for this member_state
        try:
            current = AgreementVersion.objects.get(is_current=True, member_state=ms)
        except AgreementVersion.DoesNotExist:
            current = None

        # Has this MS already accepted the current version?
        accepted = False
        acceptance = None
        if current:
            try:
                acceptance = MSAgreementAcceptance.objects.get(
                    member_state=ms, agreement_version=current
                )
                accepted = True
            except MSAgreementAcceptance.DoesNotExist:
                pass

        # document_viewed flag stored in session (BR-WF002-05)
        viewed_key = f"agreement_viewed_{current.pk}" if current else None
        document_viewed = bool(viewed_key and self.request.session.get(viewed_key))

        # Acceptance history (all versions)
        history = MSAgreementAcceptance.objects.filter(
            member_state=ms
        ).select_related("agreement_version", "accepted_by").order_by("-accepted_at")

        ctx.update({
            "current": current,
            "ms": ms,
            "accepted": accepted,
            "acceptance": acceptance,
            "document_viewed": document_viewed,
            "history": history,
        })
        return ctx


def agreement_mark_viewed(request, pk):
    """
    HTMX POST — sets session flag indicating the MS user has opened/viewed the document.
    Required before the Accept button is unlocked (BR-WF002-05).
    """
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    ms = request.user.member_state
    agreement = get_object_or_404(AgreementVersion, pk=pk, is_current=True, member_state=ms)
    if request.method == "POST":
        request.session[f"agreement_viewed_{pk}"] = True
        if request.headers.get("HX-Request"):
            return render(
                request,
                "portal/partials/agreement_accept_button.html",
                {"current": agreement, "document_viewed": True, "accepted": False},
            )
    return redirect("portal:agreement")


def agreement_accept(request):
    """
    POST — creates an immutable MSAgreementAcceptance record.
    Guards:
      - document must have been viewed this session (BR-WF002-05)
      - not already accepted for the current version
      - current agreement must exist
    """
    if not request.user.is_authenticated or not getattr(request.user, "member_state_id", None):
        raise PermissionDenied
    if request.method != "POST":
        return redirect("portal:agreement")

    ms = request.user.member_state
    try:
        current = AgreementVersion.objects.get(is_current=True, member_state=ms)
    except AgreementVersion.DoesNotExist:
        messages.error(request, "No published agreement found.")
        return redirect("portal:agreement")

    # BR-WF002-05: document must have been viewed
    if not request.session.get(f"agreement_viewed_{current.pk}"):
        messages.warning(request, "Please open and read the agreement document before accepting.")
        return redirect("portal:agreement")

    # Already accepted?
    if MSAgreementAcceptance.objects.filter(
        member_state=ms, agreement_version=current
    ).exists():
        messages.info(request, "You have already accepted this agreement version.")
        return redirect("portal:agreement")

    # Record acceptance
    client_ip = (
        request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
        or request.META.get("REMOTE_ADDR")
    )
    MSAgreementAcceptance.objects.create(
        member_state=ms,
        agreement_version=current,
        accepted_by=request.user,
        accepted_ip=client_ip or None,
        document_viewed=True,
    )
    # BR-WF002-06: update MS agreement_status to ACCEPTED
    from members.models import MemberState as _MS
    _MS.objects.filter(pk=ms.pk).update(
        agreement_status=_MS.AgreementStatus.ACCEPTED
    )
    messages.success(
        request,
        f"Agreement {current.version_id} accepted successfully. "
        "You can now submit inquiries and procurement plans."
    )
    return redirect("portal:agreement")
