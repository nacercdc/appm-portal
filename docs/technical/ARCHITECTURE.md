# Technical Architecture Reference

**Document:** APPM-ARCH-001 | **Version:** Sprint 1 | **Date:** June 2026

---

## 1. System Overview

The APPM Member-State Client Application is a Django 5.x web application providing two separate interfaces:

- **APPM Back-Office** (`/admin/`) — for 6 APPM staff roles
- **MS Portal** (`/portal/`) — for 7 Member State roles

Both interfaces are built on Django's admin framework, customised per role. The application manages the full pharmaceutical procurement lifecycle from MS inquiry submission through to goods receipt and inspection.

```
┌─────────────────────────────────────────────────────────┐
│                      nginx (reverse proxy)               │
│                  TLS termination / static files          │
└────────────────┬────────────────────────────────────────┘
                 │
    ┌────────────▼─────────────┐
    │     gunicorn / Django    │
    │  /admin/   APPMAdminSite │
    │  /portal/  MSPortalSite  │
    └──┬──────────────┬────────┘
       │              │
  ┌────▼────┐   ┌─────▼──────┐
  │PostgreSQL│   │   Redis     │
  │   (DB)  │   │  (broker)   │
  └─────────┘   └─────┬───────┘
                      │
               ┌──────▼──────┐
               │Celery workers│
               │(notifications│
               │ SLA timers) │
               └─────────────┘
                      │
               ┌──────▼──────┐
               │ Azure Blob  │
               │  Storage    │
               │ (documents) │
               └─────────────┘
```

---

## 2. Django App Inventory

| App | Module | Models (Sprint delivered) |
|---|---|---|
| `members` | M01 + M13 | User, MemberState, DeliveryAddress ✅ |
| `agreements` | M02 | AgreementTemplate, AgreementAcceptance 🔜 S2 |
| `catalogue` | M03 | Product, Category, BenchmarkPrice 🔜 S2 |
| `planning` | M04 | ProcurementPlan 🔜 S3 |
| `inquiries` | M05a | Inquiry, InquiryLine, InquiryDocument 🔜 S3 |
| `quotations` | M06 | Quotation, QuotationLine, AcceptanceLetter 🔜 S4 |
| `funding` | M07 | FundingAccount, FundingEntry, FXRate ✅ |
| `orders` | M08 | SupplyOrder, OrderLine, OrderAmendment 🔜 S5 |
| `shipments` | M09 | Shipment, ShipmentMilestone, ShipmentDocument 🔜 S5 |
| `receipts` | M10 | GoodsReceipt, DiscrepancyRecord, InspectionReport 🔜 S6 |
| `complaints` | M11 | Complaint, ComplaintResponse, Escalation 🔜 S6 |
| `documents` | M12 | APPMDocument, DocumentVersion 🔜 S7 |
| `notifications` | M13 | Notification, AuditLog ✅ |

---

## 3. Data Model — Sprint 0/1 Models

### members.MemberState
```
MemberState
├── ms_id          CharField  auto-generated MS-001, MS-002... (immutable)
├── name           CharField
├── country        CharField
├── region         CharField
├── status         CharField  PENDING | ACTIVE | SUSPENDED | CLOSED
├── base_currency  CharField  ISO 4217 (default USD, ADL-030)
├── primary_contact_*  CharField (name, email, phone)
├── created_at     DateTimeField  auto_now_add
└── updated_at     DateTimeField  auto_now
```

### members.User (AUTH_USER_MODEL)
```
User (extends AbstractUser)
├── member_state   FK → MemberState  (null for APPM staff)
├── is_appm_staff  BooleanField       (grants back-office access)
├── preferred_language  CharField     en | fr | pt
├── phone          CharField
├── must_change_password  BooleanField  (true on creation, ADL-027)
└── created_by     FK → User (self)
```

### members.DeliveryAddress
```
DeliveryAddress
├── member_state  FK → MemberState
├── label         CharField  (e.g. "Central Medical Stores — Nairobi")
├── street/city/country/postal_code  CharField
├── contact_name/phone  CharField
└── is_default    BooleanField
```

### funding.FXRate
```
FXRate  (ADL-030 — multi-currency)
├── from_currency  CharField (ISO 4217)
├── to_currency    CharField (ISO 4217)
├── rate           DecimalField (8dp)
├── effective_date DateField
├── entered_by     FK → User (APPM-R03)
└── created_at     DateTimeField auto_now_add
```

`FXRate.get_rate(from, to, on_date)` — class method returns the most recent rate at or before `on_date`.

### notifications.AuditLog
```
AuditLog  (immutable — save() raises PermissionError on UPDATE)
├── event_type   CharField  CREATE|UPDATE|DELETE|STATUS|LOGIN|APPROVE|...
├── entity_type  CharField  e.g. "Inquiry"
├── entity_id    CharField  PK of the entity
├── entity_ref   CharField  Human ref e.g. "INQ-2026-001"
├── user         FK → User (nullable)
├── ip_address   GenericIPAddressField
├── user_agent   TextField
├── old_value    JSONField
├── new_value    JSONField
├── notes        TextField
└── timestamp    DateTimeField  auto_now_add  (indexed)
```

---

## 4. Key Architectural Decisions

| ID | Decision | Rationale |
|---|---|---|
| ADL-012 | 13-role architecture (7 MS + 6 APPM) | Derived from APPM-RPM-001 requirements |
| TD-001 | Two admin sites (APPMAdminSite + MSPortalSite) | Structural separation; independent branding and permission sets |
| TD-002 | Custom User model from Sprint 0 | Cannot change `AUTH_USER_MODEL` after first migration |
| TD-003 | django-fsm for workflow state machines | Pre/post conditions prevent invalid transitions at model level |
| TD-004 | Immutable audit log | Satisfies NFR-AUD-001/002; enforced in `save()` override |
| TD-005 | Celery + Redis | Async notifications, SLA timers, PDF generation |
| TD-006 | Azure Blob Storage (django-storages) | Production file storage; Azurite emulator for local dev |
| TD-007 | MSIsolationMixin on all portal ModelAdmins | Row-level MS data isolation; tested in CI |
| TD-008 | weasyprint for PDF | Server-side PDF generation (quotations, reports); no external service |
| ADL-027 | Email invite + temp password | Standard Django PasswordResetView; no SSO dependency at MVP |
| ADL-028 | In-system checkbox acceptance for MoU | Timestamp + IP recorded; legally defensible without file upload |
| ADL-029 | Azure hosting | Azure PostgreSQL, Redis, Blob, ACS email |
| ADL-030 | Multi-currency with stored FX rates | APPM-R03 enters rates; fund-gate converts to MS base currency |

---

## 5. Security Controls

| Control | Implementation | NFR |
|---|---|---|
| Brute-force lockout | django-axes (5 attempts, 1h cooloff) | NFR-SEC-003 |
| Session timeout | `SESSION_COOKIE_AGE = 1800` (30 min) | NFR-SEC-006 |
| CSRF protection | Django middleware (all forms) | NFR-SEC-004 |
| 2FA (APPM staff) | django-otp TOTP (Sprint 8) | NFR-SEC-002 |
| HTTPS | `SECURE_SSL_REDIRECT = True` in prod | NFR-SEC-001 |
| Immutable audit log | `save()` raises PermissionError on UPDATE | NFR-AUD-001 |
| SoD enforcement | `clean()` validation on Quotation model | NFR-SEC-007 |
| MS data isolation | `MSIsolationMixin.get_queryset()` | ADL-012 |
| Secret management | All secrets via `os.environ.get()` | NFR-SEC-005 |
| Signed file URLs | Azure Blob signed URLs (15 min expiry) | NFR-SEC-008 |

---

## 6. Deployment Topology (Production)

```
Azure Container Apps / App Service
├── web   (gunicorn, 2-4 workers)
├── worker (celery worker, 2 instances)
└── beat  (celery beat, 1 instance)

Azure Database for PostgreSQL Flexible Server (v16)
Azure Cache for Redis
Azure Blob Storage (container: appm-media)
Azure Communication Services (SMTP relay)
```

Environment variables injected via Azure Key Vault references in Container Apps.
