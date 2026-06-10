"""
Sprint 9 — Document Management (M16) tests.

Coverage:
  - Document auto-ID generation
  - DocumentVersion immutability
  - add_version() helper
  - FSM transitions: submit / verify / reject / reopen
  - FSM guard: submit blocked without file_reference
  - APPM admin: verify, reject, reopen actions
  - MS portal admin: scoping, submit action, confidential filter,
    has_add/change/delete permissions
  - version_count property
  - current_version property
"""
import pytest
from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory

from documents.models import Document, DocumentVersion, DocStatus, DocType
from documents.admin import DocumentAPPMAdmin, DocumentMSAdmin


# ────────────────────────── fixtures ──────────────────────────────────────────

@pytest.fixture
def appm_user(db):
    from members.models import User
    return User.objects.create_user(
        username="appm_doc_admin",
        password="pass12345678",
        is_appm_staff=True,
        is_staff=True,
    )


@pytest.fixture
def member_state(db):
    from members.models import MemberState
    ms, _ = MemberState.objects.get_or_create(
        name="Tanzania",
        defaults={"country": "Tanzania", "region": "ESA", "status": "ACTIVE"},
    )
    return ms


@pytest.fixture
def ms_user(db, member_state):
    from members.models import User
    return User.objects.create_user(
        username="tz_doc_user",
        password="pass12345678",
        member_state=member_state,
        is_staff=False,
    )


@pytest.fixture
def draft_doc(db, member_state, ms_user):
    return Document.objects.create(
        title="Kenya Purchase Order Q1",
        doc_type=DocType.PURCHASE_ORDER,
        member_state=member_state,
        uploaded_by=ms_user,
        file_reference="blobs/po_q1.pdf",
        file_name="po_q1.pdf",
        file_size_bytes=204800,
        mime_type="application/pdf",
    )


@pytest.fixture
def submitted_doc(db, draft_doc):
    doc = Document.objects.get(pk=draft_doc.pk)
    doc.submit()
    doc.save()
    return Document.objects.get(pk=doc.pk)


@pytest.fixture
def verified_doc(db, submitted_doc):
    doc = Document.objects.get(pk=submitted_doc.pk)
    doc.verify()
    doc.save()
    return Document.objects.get(pk=doc.pk)


@pytest.fixture
def rf():
    return RequestFactory()


def _appm_request(rf, appm_user):
    req = rf.get("/")
    req.user = appm_user
    req._messages = type("M", (), {"add": lambda *a: None})()
    return req


def _ms_request(rf, ms_user):
    req = rf.get("/")
    req.user = ms_user
    req._messages = type("M", (), {"add": lambda *a: None})()
    return req


# ────────────────────────── auto-ID ───────────────────────────────────────────

@pytest.mark.django_db
def test_doc_auto_id_format(draft_doc):
    assert draft_doc.doc_id.startswith("DOC-")
    parts = draft_doc.doc_id.split("-")
    assert len(parts) == 3
    assert parts[2].isdigit()


@pytest.mark.django_db
def test_doc_auto_id_sequential(db, member_state):
    d1 = Document.objects.create(
        title="Doc A", member_state=member_state,
        file_reference="a.pdf", file_name="a.pdf"
    )
    d2 = Document.objects.create(
        title="Doc B", member_state=member_state,
        file_reference="b.pdf", file_name="b.pdf"
    )
    seq1 = int(d1.doc_id.split("-")[2])
    seq2 = int(d2.doc_id.split("-")[2])
    assert seq2 == seq1 + 1


# ────────────────────────── DocumentVersion ───────────────────────────────────

@pytest.mark.django_db
def test_document_version_immutable(draft_doc, ms_user):
    ver = DocumentVersion.objects.create(
        document=draft_doc,
        version_number=1,
        file_reference="blobs/v1.pdf",
        uploaded_by=ms_user,
    )
    ver.notes = "changed"
    with pytest.raises(PermissionError):
        ver.save()


@pytest.mark.django_db
def test_add_version_creates_version_record(draft_doc, ms_user):
    draft_doc.add_version(
        file_reference="blobs/v1.pdf",
        file_name="v1.pdf",
        uploaded_by=ms_user,
        notes="Initial upload",
        file_size_bytes=102400,
        mime_type="application/pdf",
    )
    assert draft_doc.versions.count() == 1


@pytest.mark.django_db
def test_add_version_updates_parent_file_reference(draft_doc, ms_user):
    draft_doc.add_version(
        file_reference="blobs/v2.pdf",
        file_name="v2.pdf",
        uploaded_by=ms_user,
    )
    refreshed = Document.objects.get(pk=draft_doc.pk)
    assert refreshed.file_reference == "blobs/v2.pdf"


@pytest.mark.django_db
def test_version_count_property(draft_doc, ms_user):
    assert draft_doc.version_count == 0
    draft_doc.add_version("v1.pdf", "v1.pdf", ms_user)
    draft_doc.add_version("v2.pdf", "v2.pdf", ms_user)
    assert Document.objects.get(pk=draft_doc.pk).version_count == 2


@pytest.mark.django_db
def test_current_version_returns_latest(draft_doc, ms_user):
    draft_doc.add_version("v1.pdf", "v1.pdf", ms_user, notes="first")
    draft_doc.add_version("v2.pdf", "v2.pdf", ms_user, notes="second")
    cv = draft_doc.current_version
    assert cv.version_number == 2


# ────────────────────────── FSM transitions ───────────────────────────────────

@pytest.mark.django_db
def test_submit_transitions_to_submitted(draft_doc):
    doc = Document.objects.get(pk=draft_doc.pk)
    doc.submit()
    doc.save()
    assert Document.objects.get(pk=doc.pk).status == DocStatus.SUBMITTED


@pytest.mark.django_db
def test_verify_transitions_to_verified(submitted_doc):
    doc = Document.objects.get(pk=submitted_doc.pk)
    doc.verify()
    doc.save()
    assert Document.objects.get(pk=doc.pk).status == DocStatus.VERIFIED


@pytest.mark.django_db
def test_reject_from_submitted(submitted_doc):
    doc = Document.objects.get(pk=submitted_doc.pk)
    doc.reject(reason="Wrong format")
    doc.save()
    refreshed = Document.objects.get(pk=doc.pk)
    assert refreshed.status == DocStatus.REJECTED
    assert refreshed.rejection_reason == "Wrong format"


@pytest.mark.django_db
def test_reject_from_verified(verified_doc):
    doc = Document.objects.get(pk=verified_doc.pk)
    doc.reject(reason="Revoked")
    doc.save()
    assert Document.objects.get(pk=doc.pk).status == DocStatus.REJECTED


@pytest.mark.django_db
def test_reopen_from_rejected(db, draft_doc):
    doc = Document.objects.get(pk=draft_doc.pk)
    doc.submit()
    doc.save()
    doc = Document.objects.get(pk=doc.pk)
    doc.reject(reason="Bad file")
    doc.save()
    doc = Document.objects.get(pk=doc.pk)
    doc.reopen()
    doc.save()
    refreshed = Document.objects.get(pk=doc.pk)
    assert refreshed.status == DocStatus.DRAFT
    assert refreshed.rejection_reason == ""


@pytest.mark.django_db
def test_cannot_submit_draft_twice(draft_doc):
    from django_fsm import TransitionNotAllowed
    doc = Document.objects.get(pk=draft_doc.pk)
    doc.submit()
    doc.save()
    doc2 = Document.objects.get(pk=doc.pk)
    with pytest.raises(TransitionNotAllowed):
        doc2.submit()


# ────────────────────────── APPM admin actions ────────────────────────────────

@pytest.mark.django_db
def test_appm_verify_action(submitted_doc, appm_user, rf):
    ma = DocumentAPPMAdmin(Document, AdminSite())
    req = _appm_request(rf, appm_user)
    qs = Document.objects.filter(pk=submitted_doc.pk)
    ma.verify_action(req, qs)
    assert Document.objects.get(pk=submitted_doc.pk).status == DocStatus.VERIFIED


@pytest.mark.django_db
def test_appm_reject_action(submitted_doc, appm_user, rf):
    ma = DocumentAPPMAdmin(Document, AdminSite())
    req = _appm_request(rf, appm_user)
    qs = Document.objects.filter(pk=submitted_doc.pk)
    ma.reject_action(req, qs)
    assert Document.objects.get(pk=submitted_doc.pk).status == DocStatus.REJECTED


@pytest.mark.django_db
def test_appm_reopen_action(db, draft_doc, appm_user, rf):
    doc = Document.objects.get(pk=draft_doc.pk)
    doc.submit()
    doc.save()
    doc = Document.objects.get(pk=doc.pk)
    doc.reject()
    doc.save()
    ma = DocumentAPPMAdmin(Document, AdminSite())
    req = _appm_request(rf, appm_user)
    qs = Document.objects.filter(pk=doc.pk)
    ma.reopen_action(req, qs)
    assert Document.objects.get(pk=doc.pk).status == DocStatus.DRAFT


@pytest.mark.django_db
def test_appm_verify_action_skips_non_submitted(draft_doc, appm_user, rf):
    """verify_action should only act on SUBMITTED documents."""
    ma = DocumentAPPMAdmin(Document, AdminSite())
    req = _appm_request(rf, appm_user)
    qs = Document.objects.filter(pk=draft_doc.pk)
    ma.verify_action(req, qs)
    # Should remain DRAFT (skipped)
    assert Document.objects.get(pk=draft_doc.pk).status == DocStatus.DRAFT


# ────────────────────────── MS portal admin ───────────────────────────────────

@pytest.mark.django_db
def test_ms_portal_queryset_scoped_to_own_ms(draft_doc, ms_user, rf):
    # Create a doc for a different MS
    from members.models import MemberState
    other_ms, _ = MemberState.objects.get_or_create(
        name="Nigeria", defaults={"country": "Nigeria", "region": "WA", "status": "ACTIVE"}
    )
    Document.objects.create(
        title="Nigeria doc",
        member_state=other_ms,
        file_reference="ng.pdf",
        file_name="ng.pdf",
    )
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    qs = ma.get_queryset(req)
    for doc in qs:
        assert doc.member_state == ms_user.member_state


@pytest.mark.django_db
def test_ms_portal_confidential_docs_hidden(db, member_state, ms_user, rf):
    Document.objects.create(
        title="Secret doc",
        member_state=member_state,
        is_confidential=True,
        file_reference="secret.pdf",
        file_name="secret.pdf",
    )
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    qs = ma.get_queryset(req)
    assert not qs.filter(is_confidential=True).exists()


@pytest.mark.django_db
def test_ms_portal_submit_action(draft_doc, ms_user, rf):
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    qs = Document.objects.filter(pk=draft_doc.pk)
    ma.submit_action(req, qs)
    assert Document.objects.get(pk=draft_doc.pk).status == DocStatus.SUBMITTED


@pytest.mark.django_db
def test_ms_portal_submit_blocked_no_file(db, member_state, ms_user, rf):
    doc = Document.objects.create(
        title="No file doc",
        member_state=member_state,
        uploaded_by=ms_user,
        file_reference="",  # no file
    )
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    qs = Document.objects.filter(pk=doc.pk)
    ma.submit_action(req, qs)
    assert Document.objects.get(pk=doc.pk).status == DocStatus.DRAFT


@pytest.mark.django_db
def test_ms_portal_no_delete_permission(draft_doc, ms_user, rf):
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    assert not ma.has_delete_permission(req, draft_doc)


@pytest.mark.django_db
def test_ms_portal_no_change_once_verified(verified_doc, ms_user, rf):
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    assert not ma.has_change_permission(req, verified_doc)


@pytest.mark.django_db
def test_ms_portal_has_add_permission_with_ms(ms_user, rf):
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, ms_user)
    assert ma.has_add_permission(req)


@pytest.mark.django_db
def test_ms_portal_no_add_permission_without_ms(appm_user, rf):
    """APPM users (no member_state) should not add docs in the MS portal."""
    ma = DocumentMSAdmin(Document, AdminSite())
    req = _ms_request(rf, appm_user)
    assert not ma.has_add_permission(req)
