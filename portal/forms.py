"""
Forms for the MS Portal.
"""
from django import forms
from django.forms import inlineformset_factory

from inquiries.models import Inquiry, InquiryLineItem
from documents.models import Document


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
