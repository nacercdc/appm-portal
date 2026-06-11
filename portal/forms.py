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
