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

from documents.models import Document, DocStatus
from inquiries.models import Inquiry
from orders.models import Order
from quotations.models import Quotation
from shipments.models import Shipment

from .forms import DocumentUploadForm, InquiryForm, InquiryLineItemFormSet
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
