# Developer Guide

**Audience:** Engineers building and extending the APPM application
**Stack:** Django 5.x · PostgreSQL 16 · Redis · Celery · Azure Blob · Robot Framework

---

## 1. Local Setup

### Prerequisites
- Docker Desktop
- Python 3.12+ (for running tools outside Docker)
- Git

### First-time setup
```bash
git clone [repo-url] && cd APPM
cp .env.example .env          # edit if needed — defaults work for local dev
docker compose up -d
docker compose run --rm web python manage.py migrate
make demo                     # seed_groups + seed_demo
```

### Daily workflow
```bash
make dev           # start all services
make shell         # Django shell
make test          # pytest suite
make lint          # ruff
make test-e2e      # Robot Framework smoke suite
```

### Stopping / resetting
```bash
docker compose down          # stop services, keep DB
make reset-demo              # wipe DB + reload fresh demo data
```

---

## 2. Project Structure

```
APPM/
├── appm/                    # Django project package
│   ├── admin_sites.py       # APPMAdminSite (/admin/) + MSPortalSite (/portal/)
│   ├── celery.py            # Celery app
│   ├── settings/
│   │   ├── base.py          # Shared settings (AUTH_USER_MODEL here)
│   │   ├── dev.py           # Local dev (console email, eager Celery, FileStorage)
│   │   ├── test.py          # pytest (MD5 passwords, locmem email)
│   │   └── prod.py          # Production (HTTPS, Azure, strict security)
│   └── urls.py              # /admin/ → APPMAdminSite, /portal/ → MSPortalSite
│
├── members/                 # M01 + M13: User, MemberState, DeliveryAddress
├── agreements/              # M02: AgreementTemplate, AgreementAcceptance
├── catalogue/               # M03: Product, Category, BenchmarkPrice
├── planning/                # M04: ProcurementPlan
├── inquiries/               # M05: Inquiry, InquiryLine, InquiryDocument
├── quotations/              # M06: Quotation, QuotationLine, AcceptanceLetter
├── funding/                 # M07: FundingAccount, FundingEntry, FXRate
├── orders/                  # M08: SupplyOrder, OrderLine, OrderAmendment
├── shipments/               # M09: Shipment, ShipmentMilestone, ShipmentDocument
├── receipts/                # M10: GoodsReceipt, DiscrepancyRecord, InspectionReport
├── complaints/              # M11: Complaint, ComplaintResponse, Escalation
├── documents/               # M12: APPMDocument, DocumentVersion
├── notifications/           # M13: Notification, AuditLog, audit.py helper
│
├── tests/
│   ├── e2e/                 # Robot Framework suites
│   ├── load/                # Locust scenarios
│   ├── accessibility/       # axe-core via Selenium
│   └── security/            # OWASP ZAP rules
│
├── templates/
│   ├── admin/base_site.html # Africa CDC branding — back-office
│   └── ms_portal/           # Africa CDC branding — portal
│
└── docs/                    # This documentation
```

---

## 3. Architecture Patterns

### Two admin sites
```python
# appm/admin_sites.py
appm_admin = APPMAdminSite(name="appm_admin")   # /admin/
ms_portal  = MSPortalSite(name="ms_portal")     # /portal/

# Register a model on one site only:
@appm_admin.register(Quotation)
class QuotationAPPMAdmin(admin.ModelAdmin): ...

@ms_portal.register(Quotation)
class QuotationMSAdmin(admin.ModelAdmin): ...
```

### MS data isolation (required on every portal ModelAdmin)
```python
from members.admin import MSIsolationMixin

@ms_portal.register(Inquiry)
class InquiryMSAdmin(MSIsolationMixin, admin.ModelAdmin):
    # get_queryset() automatically filters by request.user.member_state
    ...
```

**Never skip MSIsolationMixin** on a portal admin. There is an automated test that verifies isolation for all registered portal ModelAdmins — it will fail the CI if a new admin is missing it.

### Audit logging
```python
from notifications.audit import log_event

# In a ModelAdmin save_model() or a Celery task:
log_event(
    request,
    event_type="STATUS",
    entity_type="Inquiry",
    entity_id=inquiry.pk,
    entity_ref=inquiry.reference,
    old_value={"status": old_status},
    new_value={"status": inquiry.status},
)
```

Log every status transition, approval, rejection, upload, and data modification. The audit log is immutable — never try to update or delete entries.

### State machines (django-fsm)
```python
from django_fsm import FSMField, transition

class Inquiry(models.Model):
    status = FSMField(default="DRAFT", protected=True)

    @transition(field=status, source="DRAFT", target="SUBMITTED")
    def submit(self):
        log_event(...)   # always log inside the transition

    @transition(field=status, source="SUBMITTED", target="ACKNOWLEDGED",
                permission=lambda instance, user: user.is_appm_staff)
    def acknowledge(self):
        ...
```

Protected FSMField means `.status = "SUBMITTED"` directly will raise an exception — transitions must go through the decorated methods.

### Async tasks (Celery)
```python
# notifications/tasks.py
from celery import shared_task
from django.utils import timezone

@shared_task
def send_inquiry_acknowledged_notification(inquiry_id):
    from inquiries.models import Inquiry
    from notifications.models import Notification
    inquiry = Inquiry.objects.get(pk=inquiry_id)
    Notification.objects.create(
        recipient=inquiry.member_state.users.filter(
            groups__name="ms_procurement").first(),
        notification_type="INQUIRY_ACKNOWLEDGED",
        subject=f"Inquiry {inquiry.reference} Acknowledged",
        message=f"Your inquiry {inquiry.reference} has been acknowledged.",
        entity_type="Inquiry", entity_ref=inquiry.reference,
    )

# Call from inside a django-fsm transition:
send_inquiry_acknowledged_notification.delay(self.pk)
```

In dev, `CELERY_TASK_ALWAYS_EAGER = True` — tasks run synchronously.

### FX conversion (ADL-030)
```python
from funding.models import FXRate

# Convert quotation amount to MS base currency for fund-gate check:
rate = FXRate.get_rate(
    from_currency=quotation.quoted_currency,
    to_currency=ms.base_currency,
    on_date=quotation.issued_date,
)
base_amount = quotation.total_local * rate
```

---

## 4. Adding a New Sprint Feature

Checklist for adding a new model + admin (e.g. `agreements.AgreementTemplate`):

1. **Model** (`agreements/models.py`)
   - Use `BigAutoField` PK
   - Add `member_state` FK where the model is MS-scoped
   - Add status field with `FSMField` if it has a lifecycle
   - Add `created_at = DateTimeField(auto_now_add=True)`

2. **Migration** (`python manage.py makemigrations agreements`)

3. **Admin — back-office** (`agreements/admin.py`)
   - Register on `appm_admin`
   - Set `list_display`, `list_filter`, `search_fields`
   - `readonly_fields` for auto-generated fields

4. **Admin — portal** (if MS-facing)
   - Register on `ms_portal`
   - **Apply `MSIsolationMixin`** — mandatory
   - Restrict `has_add_permission` / `has_delete_permission` as per roles

5. **Audit logging**
   - Override `save_model()` in ModelAdmin: call `log_event()`
   - Override state transitions: call `log_event()` inside each `@transition`

6. **Tests**
   - `[app]/tests/test_[feature].py`
   - Test: model creation, status transitions, MS isolation, permission boundaries
   - Minimum: one test per FR acceptance criterion

7. **E2E suite**
   - `tests/e2e/suites/[nn]_[feature].robot`
   - Tag: `sprint[n]`, `functional`, `smoke` (for critical paths), `isolation` (for MS tests)

8. **Demo data** (optional)
   - Extend `seed_demo.py` `handle()` with sample records for the new model

9. **Documentation**
   - Update `docs/user/PORTAL_USER_GUIDE.md` or `BACKOFFICE_USER_GUIDE.md`
   - Update `docs/index.md` sprint status table

---

## 5. Coding Conventions

- **Line length:** 100 (ruff enforced)
- **Imports:** stdlib → django → third-party → local (ruff `I` rules)
- **Model str:** `f"{self.reference} — {self.member_state.ms_id}"` pattern
- **No raw SQL** — use Django ORM. `select_related()` / `prefetch_related()` on list views.
- **No direct `request.user.member_state` comparisons in templates** — enforce in `get_queryset()`
- **Decimal for money** — never `float` for amounts, prices, or rates
- **UTC everywhere** — store all datetimes as UTC (`USE_TZ = True`); convert to local in templates
- **Secret management** — all secrets via `os.environ.get()`. Never hardcode in settings files.

---

## 6. Environment Variables

See `.env.example` for the full list. Key variables:

| Variable | Dev default | Description |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | `appm.settings.dev` | Settings module |
| `DJANGO_SECRET_KEY` | `dev-insecure-key` | Change in production |
| `DB_HOST` | `db` | PostgreSQL host |
| `REDIS_URL` | `redis://redis:6379/0` | Celery broker |
| `AZURE_ACCOUNT_NAME` | `devstoreaccount1` | Azurite local emulator |
| `AZURE_CUSTOM_DOMAIN` | `127.0.0.1:10000/devstoreaccount1` | Azurite endpoint |
| `EMAIL_BACKEND` | `console` in dev | Console prints emails to stdout |
