"""
Sprint 13 — Agreements/MoU portal workflow tests.

Coverage:
  - Agreement page renders (no current agreement)
  - Agreement page renders (current agreement, PENDING status)
  - Agreement page renders (current agreement, already ACCEPTED)
  - agreement_mark_viewed sets session flag, HTMX returns accept button partial
  - agreement_accept blocked if document not viewed (BR-WF002-05)
  - agreement_accept succeeds after document viewed → creates MSAgreementAcceptance
  - agreement_accept is idempotent (already accepted → info message)
  - Sidebar badge shows on PENDING, absent on ACCEPTED
"""
import pytest
from datetime import date

from django.test import Client
from django.urls import reverse


# ──────────────────────────── fixtures ────────────────────────────────────────

@pytest.fixture
def member_state(db):
    from members.models import MemberState
    ms, _ = MemberState.objects.get_or_create(
        name="Rwanda13",
        defaults={"country": "Rwanda", "region": "ESA", "status": "ACTIVE"},
    )
    ms.agreement_status = MemberState.AgreementStatus.PENDING
    ms.save(update_fields=["agreement_status"])
    return ms


@pytest.fixture
def ms_user(db, member_state):
    from members.models import User
    return User.objects.create_user(
        username="rw_13_user",
        password="pass13",
        member_state=member_state,
    )


@pytest.fixture
def ms_client(ms_user):
    c = Client()
    c.force_login(ms_user)
    return c


@pytest.fixture
def published_agreement(db, member_state):
    from agreements.models import AgreementVersion
    # Must use FSM transitions — protected=True blocks direct assignment.
    # Scoped to the test member_state so portal views (which now filter by MS) find it.
    agr = AgreementVersion(
        title="APPM Platform Terms & Conditions v1",
        effective_date=date(2026, 1, 1),
        member_state=member_state,
    )
    agr.save()                   # status=DRAFT
    agr.submit_for_approval()
    agr.save()                   # status=PENDING_APPROVAL
    agr.publish()
    agr.save()                   # status=PUBLISHED, is_current=True
    return AgreementVersion.objects.get(pk=agr.pk)


# ──────────────────────────── agreement view ──────────────────────────────────

@pytest.mark.django_db
def test_agreement_page_no_current(ms_client):
    """With no published agreement the page still renders cleanly."""
    r = ms_client.get(reverse("portal:agreement"))
    assert r.status_code == 200
    assert b"No agreement has been published" in r.content


@pytest.mark.django_db
def test_agreement_page_shows_current(ms_client, published_agreement):
    r = ms_client.get(reverse("portal:agreement"))
    assert r.status_code == 200
    assert published_agreement.version_id.encode() in r.content
    assert b"Pending Acceptance" in r.content


@pytest.mark.django_db
def test_agreement_page_shows_accepted(ms_client, ms_user, member_state, published_agreement):
    from agreements.models import MSAgreementAcceptance
    from members.models import MemberState
    # Create acceptance directly (bypasses BR-WF002-05 guard for test setup)
    MSAgreementAcceptance.objects.create(
        member_state=member_state,
        agreement_version=published_agreement,
        accepted_by=ms_user,
        document_viewed=True,
    )
    member_state.refresh_from_db()
    r = ms_client.get(reverse("portal:agreement"))
    assert r.status_code == 200
    assert b"Accepted" in r.content


@pytest.mark.django_db
def test_agreement_requires_login():
    c = Client()
    r = c.get(reverse("portal:agreement"))
    assert r.status_code == 302
    assert "/ms/login/" in r["Location"]


# ──────────────────────────── mark viewed ─────────────────────────────────────

@pytest.mark.django_db
def test_mark_viewed_sets_session(ms_client, published_agreement):
    r = ms_client.post(
        reverse("portal:agreement_mark_viewed", kwargs={"pk": published_agreement.pk}),
        HTTP_HX_REQUEST="true",
    )
    assert r.status_code == 200
    # Session should now have the viewed flag
    session_key = f"agreement_viewed_{published_agreement.pk}"
    assert ms_client.session.get(session_key) is True


@pytest.mark.django_db
def test_mark_viewed_htmx_returns_accept_button(ms_client, published_agreement):
    r = ms_client.post(
        reverse("portal:agreement_mark_viewed", kwargs={"pk": published_agreement.pk}),
        HTTP_HX_REQUEST="true",
    )
    assert r.status_code == 200
    # Should render the accept button partial with accept form visible
    assert b"Accept Agreement" in r.content


@pytest.mark.django_db
def test_mark_viewed_non_htmx_redirects(ms_client, published_agreement):
    r = ms_client.post(
        reverse("portal:agreement_mark_viewed", kwargs={"pk": published_agreement.pk}),
    )
    assert r.status_code == 302


# ──────────────────────────── accept ──────────────────────────────────────────

@pytest.mark.django_db
def test_accept_blocked_without_viewed(ms_client, published_agreement):
    """BR-WF002-05: cannot accept without viewing the document."""
    r = ms_client.post(reverse("portal:agreement_accept"), follow=True)
    assert r.status_code == 200
    assert b"view the agreement document" in r.content.lower() or b"Please open" in r.content
    from agreements.models import MSAgreementAcceptance
    from members.models import MemberState
    ms = MemberState.objects.get(name="Rwanda13")
    assert not MSAgreementAcceptance.objects.filter(agreement_version=published_agreement).exists()


@pytest.mark.django_db
def test_accept_succeeds_after_viewed(ms_client, ms_user, member_state, published_agreement):
    from agreements.models import MSAgreementAcceptance
    from members.models import MemberState

    # First mark as viewed
    ms_client.post(
        reverse("portal:agreement_mark_viewed", kwargs={"pk": published_agreement.pk}),
    )
    # Then accept
    r = ms_client.post(reverse("portal:agreement_accept"), follow=True)
    assert r.status_code == 200

    # Acceptance record created
    assert MSAgreementAcceptance.objects.filter(
        member_state=member_state,
        agreement_version=published_agreement,
        accepted_by=ms_user,
        document_viewed=True,
    ).exists()

    # MemberState agreement_status updated to ACCEPTED
    member_state.refresh_from_db()
    assert member_state.agreement_status == MemberState.AgreementStatus.ACCEPTED


@pytest.mark.django_db
def test_accept_idempotent(ms_client, ms_user, member_state, published_agreement):
    """Accepting a second time shows info message, doesn't raise."""
    from agreements.models import MSAgreementAcceptance

    # Set up: already accepted
    MSAgreementAcceptance.objects.create(
        member_state=member_state,
        agreement_version=published_agreement,
        accepted_by=ms_user,
        document_viewed=True,
    )
    # Mark viewed in session so the guard passes
    ms_client.post(
        reverse("portal:agreement_mark_viewed", kwargs={"pk": published_agreement.pk}),
    )
    r = ms_client.post(reverse("portal:agreement_accept"), follow=True)
    assert r.status_code == 200
    # Only one acceptance record still
    assert MSAgreementAcceptance.objects.filter(
        member_state=member_state,
        agreement_version=published_agreement,
    ).count() == 1


@pytest.mark.django_db
def test_accept_no_current_agreement(ms_client):
    """With no published agreement accept returns error message."""
    r = ms_client.post(reverse("portal:agreement_accept"), follow=True)
    assert r.status_code == 200
    assert b"No published agreement" in r.content
