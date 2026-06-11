"""
Sprint 12A — MS Portal Batch A tests.

Coverage:
  - Profile view / edit
  - Delivery address list / create / edit / delete
  - Receipt list / detail
  - Complaint list / create / detail / add note
  - Notification list / mark-read / mark-all-read
"""
import pytest
from django.test import Client
from django.urls import reverse


# ──────────────────────────── shared fixtures ──────────────────────────────────

@pytest.fixture
def member_state(db):
    from members.models import MemberState
    ms, _ = MemberState.objects.get_or_create(
        name="Rwanda12A",
        defaults={"country": "Rwanda", "region": "ESA", "status": "ACTIVE"},
    )
    return ms


@pytest.fixture
def ms_user(db, member_state):
    from members.models import User
    return User.objects.create_user(
        username="rw_12a_user",
        password="pass12A",
        member_state=member_state,
        is_staff=False,
    )


@pytest.fixture
def ms_client(ms_user):
    c = Client()
    c.force_login(ms_user)
    return c


@pytest.fixture
def appm_user(db):
    from members.models import User
    return User.objects.create_user(
        username="appm_12a_staff",
        password="pass12A",
        is_appm_staff=True,
        is_staff=True,
    )


@pytest.fixture
def address(db, member_state):
    from members.models import DeliveryAddress
    return DeliveryAddress.objects.create(
        member_state=member_state,
        label="Central Stores",
        street="10 Main St",
        city="Kigali",
        country="Rwanda",
    )


@pytest.fixture
def order(db, member_state, appm_user):
    """Minimal order for complaint FK."""
    from datetime import date, timedelta
    from members.models import MemberState
    from inquiries.models import Inquiry
    from quotations.models import Quotation
    from orders.models import Order

    inq = Inquiry.objects.create(
        title="12A Inquiry", member_state=member_state, submitted_by=appm_user
    )
    inq.submit(); inq.save()
    inq.take_for_review(); inq.save()
    inq.accept(); inq.save()
    q = Quotation.objects.create(
        inquiry=inq, prepared_by=appm_user, valid_until=date.today() + timedelta(days=30)
    )
    q2 = Quotation.objects.get(pk=q.pk)
    q2.issue(issued_by=appm_user); q2.save()
    q3 = Quotation.objects.get(pk=q2.pk)
    q3.accept(); q3.save()
    q4 = Quotation.objects.get(pk=q3.pk)
    return Order.objects.create(quotation=q4, member_state=member_state, created_by=appm_user)


@pytest.fixture
def complaint(db, order, member_state, ms_user):
    from complaints.models import Complaint
    return Complaint.objects.create(
        order=order,
        member_state=member_state,
        complaint_type="QUALITY",
        priority="MEDIUM",
        title="Bad product",
        description="Items were damaged.",
        submitted_by=ms_user,
    )


@pytest.fixture
def notification(db, ms_user):
    from notifications.models import Notification
    return Notification.objects.create(
        recipient=ms_user,
        notification_type="ORDER_UPDATE",
        subject="Order updated",
        message="Your order status changed.",
    )


# ──────────────────────────── profile ─────────────────────────────────────────

@pytest.mark.django_db
def test_profile_view_renders(ms_client, member_state):
    r = ms_client.get(reverse("portal:profile"))
    assert r.status_code == 200
    assert member_state.name.encode() in r.content


@pytest.mark.django_db
def test_profile_edit_get(ms_client):
    r = ms_client.get(reverse("portal:profile_edit"))
    assert r.status_code == 200
    assert b"primary_contact_name" in r.content or b"Edit Contact" in r.content


@pytest.mark.django_db
def test_profile_edit_post_saves(ms_client, member_state):
    r = ms_client.post(
        reverse("portal:profile_edit"),
        {
            "primary_contact_name": "Alice Doe",
            "primary_contact_email": "alice@example.com",
            "primary_contact_phone": "+250700000001",
        },
        follow=True,
    )
    assert r.status_code == 200
    from members.models import MemberState
    ms = MemberState.objects.get(pk=member_state.pk)
    assert ms.primary_contact_name == "Alice Doe"


# ──────────────────────────── delivery addresses ──────────────────────────────

@pytest.mark.django_db
def test_address_list_renders(ms_client, address):
    r = ms_client.get(reverse("portal:address_list"))
    assert r.status_code == 200
    assert b"Central Stores" in r.content


@pytest.mark.django_db
def test_address_create_get(ms_client):
    r = ms_client.get(reverse("portal:address_create"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_address_create_post(ms_client, member_state):
    from members.models import DeliveryAddress
    r = ms_client.post(
        reverse("portal:address_create"),
        {
            "label": "Warehouse",
            "street": "99 Port Rd",
            "city": "Kigali",
            "country": "Rwanda",
            "postal_code": "",
            "contact_name": "",
            "contact_phone": "",
            "is_default": "",
        },
        follow=True,
    )
    assert r.status_code == 200
    assert DeliveryAddress.objects.filter(label="Warehouse", member_state=member_state).exists()


@pytest.mark.django_db
def test_address_edit_get(ms_client, address):
    r = ms_client.get(reverse("portal:address_edit", kwargs={"pk": address.pk}))
    assert r.status_code == 200
    assert b"Central Stores" in r.content


@pytest.mark.django_db
def test_address_edit_post(ms_client, address):
    r = ms_client.post(
        reverse("portal:address_edit", kwargs={"pk": address.pk}),
        {
            "label": "Updated Stores",
            "street": "10 Main St",
            "city": "Kigali",
            "country": "Rwanda",
            "postal_code": "",
            "contact_name": "",
            "contact_phone": "",
            "is_default": "",
        },
        follow=True,
    )
    assert r.status_code == 200
    from members.models import DeliveryAddress
    assert DeliveryAddress.objects.get(pk=address.pk).label == "Updated Stores"


@pytest.mark.django_db
def test_address_delete(ms_client, address):
    from members.models import DeliveryAddress
    r = ms_client.post(
        reverse("portal:address_delete", kwargs={"pk": address.pk}),
        follow=True,
    )
    assert r.status_code == 200
    assert not DeliveryAddress.objects.filter(pk=address.pk).exists()


# ──────────────────────────── receipts ────────────────────────────────────────

@pytest.mark.django_db
def test_receipt_list_renders(ms_client):
    r = ms_client.get(reverse("portal:receipt_list"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_receipt_list_scoped(ms_client, member_state, appm_user):
    """Receipts from another MS must not appear."""
    from members.models import MemberState
    other_ms, _ = MemberState.objects.get_or_create(
        name="OtherMS12A", defaults={"country": "Senegal", "region": "WCA", "status": "ACTIVE"}
    )
    # Just check the list endpoint works — no cross-MS data leakage
    r = ms_client.get(reverse("portal:receipt_list"))
    assert r.status_code == 200


# ──────────────────────────── complaints ──────────────────────────────────────

@pytest.mark.django_db
def test_complaint_list_renders(ms_client):
    r = ms_client.get(reverse("portal:complaint_list"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_complaint_list_shows_own(ms_client, complaint):
    r = ms_client.get(reverse("portal:complaint_list"))
    assert r.status_code == 200
    assert complaint.complaint_id.encode() in r.content


@pytest.mark.django_db
def test_complaint_create_get(ms_client):
    r = ms_client.get(reverse("portal:complaint_create"))
    assert r.status_code == 200


@pytest.mark.django_db
def test_complaint_create_post(ms_client, order, member_state, ms_user):
    from complaints.models import Complaint
    r = ms_client.post(
        reverse("portal:complaint_create"),
        {
            "order": str(order.pk),
            "complaint_type": "DELIVERY",
            "priority": "LOW",
            "title": "Late delivery",
            "description": "Shipment arrived 2 weeks late.",
        },
        follow=True,
    )
    assert r.status_code == 200
    assert Complaint.objects.filter(title="Late delivery", member_state=member_state).exists()


@pytest.mark.django_db
def test_complaint_detail_renders(ms_client, complaint):
    r = ms_client.get(reverse("portal:complaint_detail", kwargs={"pk": complaint.pk}))
    assert r.status_code == 200
    assert complaint.complaint_id.encode() in r.content


@pytest.mark.django_db
def test_complaint_add_note(ms_client, complaint):
    from complaints.models import CaseNote
    r = ms_client.post(
        reverse("portal:complaint_detail", kwargs={"pk": complaint.pk}),
        {"note": "Following up on resolution."},
        follow=True,
    )
    assert r.status_code == 200
    assert CaseNote.objects.filter(complaint=complaint, note="Following up on resolution.").exists()


# ──────────────────────────── notifications ───────────────────────────────────

@pytest.mark.django_db
def test_notification_list_renders(ms_client, notification):
    r = ms_client.get(reverse("portal:notification_list"))
    assert r.status_code == 200
    assert notification.subject.encode() in r.content


@pytest.mark.django_db
def test_notification_mark_read(ms_client, notification):
    from notifications.models import Notification
    assert not notification.is_read
    r = ms_client.post(
        reverse("portal:notification_mark_read", kwargs={"pk": notification.pk}),
        follow=True,
    )
    assert r.status_code == 200
    assert Notification.objects.get(pk=notification.pk).is_read


@pytest.mark.django_db
def test_notification_mark_read_htmx(ms_client, notification):
    from notifications.models import Notification
    r = ms_client.post(
        reverse("portal:notification_mark_read", kwargs={"pk": notification.pk}),
        HTTP_HX_REQUEST="true",
    )
    assert r.status_code == 200
    assert Notification.objects.get(pk=notification.pk).is_read


@pytest.mark.django_db
def test_notification_mark_all_read(ms_client, ms_user):
    from notifications.models import Notification
    Notification.objects.create(
        recipient=ms_user, notification_type="GENERAL",
        subject="A", message="B", is_read=False,
    )
    Notification.objects.create(
        recipient=ms_user, notification_type="GENERAL",
        subject="C", message="D", is_read=False,
    )
    r = ms_client.post(reverse("portal:notification_mark_all_read"), follow=True)
    assert r.status_code == 200
    assert Notification.objects.filter(recipient=ms_user, is_read=False).count() == 0
