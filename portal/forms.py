"""
Forms for the MS Portal.
"""
from django import forms
from django.forms import inlineformset_factory

from complaints.models import Complaint
from documents.models import Document
from inquiries.models import Inquiry, InquiryLineItem
from members.models import DeliveryAddress, MemberState


# ──────────────────────────── Inquiry ─────────────────────────────────────────

class InquiryForm(forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = [
            "title",
            "description",
            "expected_delivery_date",
        ]
        widgets = {
            "expected_delivery_date": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class InquiryLineItemForm(forms.ModelForm):
    class Meta:
        model = InquiryLineItem
        fields = ["product", "quantity_requested", "unit_of_measure", "notes"]
        widgets = {
            "notes": forms.TextInput(),
        }


InquiryLineItemFormSet = inlineformset_factory(
    Inquiry,
    InquiryLineItem,
    form=InquiryLineItemForm,
    extra=1,
    can_delete=True,
    min_num=1,
    validate_min=True,
)


# ──────────────────────────── Document ────────────────────────────────────────

class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = [
            "title",
            "doc_type",
            "file_reference",
            "file_name",
            "file_size_bytes",
            "mime_type",
            "description",
        ]
        widgets = {
            "file_reference": forms.TextInput(attrs={"placeholder": "Storage path or URL"}),
            "description": forms.Textarea(attrs={"rows": 2}),
        }
        help_texts = {
            "file_reference": "Paste the storage path returned after uploading the file.",
            "description": "Optional description of this document.",
        }


# ──────────────────────────── Member State Profile ────────────────────────────

class MemberStateProfileForm(forms.ModelForm):
    class Meta:
        model = MemberState
        fields = [
            "primary_contact_name",
            "primary_contact_email",
            "primary_contact_phone",
        ]
        widgets = {
            "primary_contact_name": forms.TextInput(attrs={"class": "form-control"}),
            "primary_contact_email": forms.EmailInput(attrs={"class": "form-control"}),
            "primary_contact_phone": forms.TextInput(attrs={"class": "form-control"}),
        }


# ──────────────────────────── Delivery Addresses ──────────────────────────────

class DeliveryAddressForm(forms.ModelForm):
    class Meta:
        model = DeliveryAddress
        fields = ["label", "street", "city", "country", "postal_code",
                  "contact_name", "contact_phone", "is_default"]
        widgets = {
            "label": forms.TextInput(attrs={"placeholder": "e.g. Central Medical Stores"}),
        }


# ──────────────────────────── Complaints ──────────────────────────────────────

class ComplaintForm(forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ["order", "complaint_type", "priority", "title", "description"]
        widgets = {
            "title": forms.TextInput(),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, member_state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from orders.models import Order
        self.fields["order"].queryset = Order.objects.filter(member_state=member_state)


class CaseNoteForm(forms.Form):
    note = forms.CharField(widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
                           label="Add Note")


# ──────────────────────────── Procurement Planning ────────────────────────────

class ProcurementPlanForm(forms.ModelForm):
    class Meta:
        from planning.models import ProcurementPlan
        model = ProcurementPlan
        fields = ["cycle", "title", "description", "total_budget", "currency", "notes"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
            "notes": forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
            "total_budget": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "currency": forms.TextInput(attrs={"class": "form-control", "maxlength": "3"}),
        }

    def __init__(self, member_state, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from planning.models import PlanningCycle, ProcurementPlan as PP
        used_cycles = PP.objects.filter(
            member_state=member_state
        ).values_list("cycle_id", flat=True)
        self.fields["cycle"].queryset = PlanningCycle.objects.filter(
            status=PlanningCycle.Status.OPEN
        ).exclude(pk__in=used_cycles)


class ProcurementPlanItemForm(forms.ModelForm):
    class Meta:
        from planning.models import ProcurementPlanItem
        model = ProcurementPlanItem
        fields = [
            "product", "estimated_quantity", "unit_of_measure",
            "estimated_budget", "priority", "expected_delivery_date", "notes",
        ]
        widgets = {
            "expected_delivery_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.TextInput(),
            "estimated_budget": forms.NumberInput(attrs={"step": "0.01"}),
        }


def _build_plan_item_formset():
    from planning.models import ProcurementPlan, ProcurementPlanItem
    # inlineformset_factory: same pattern as InquiryLineItemFormSet.
    # is_valid() works without a parent instance; the view sets
    # formset.instance = plan before calling formset.save().
    return inlineformset_factory(
        ProcurementPlan,
        ProcurementPlanItem,
        form=ProcurementPlanItemForm,
        # extra=0: GET renders exactly max(0, min_num)+0 = 1 form so
        # TOTAL_FORMS=1. extra=1 would give TOTAL_FORMS=2; form-1's
        # 'priority' default ('MEDIUM') makes has_changed()=True even
        # with no POST data, which breaks empty_permitted skipping.
        extra=0,
        can_delete=True,
        min_num=1,
        validate_min=True,
    )


class _LazyPlanItemFormSet:
    """Defers inlineformset_factory until first call so models are fully loaded."""
    _cls = None

    def __call__(self, *args, **kwargs):
        if self._cls is None:
            self.__class__._cls = _build_plan_item_formset()
        return self._cls(*args, **kwargs)

    def __getattr__(self, name):
        if self._cls is None:
            self.__class__._cls = _build_plan_item_formset()
        return getattr(self._cls, name)


ProcurementPlanItemFormSet = _LazyPlanItemFormSet()
