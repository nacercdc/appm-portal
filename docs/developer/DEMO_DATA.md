# Demo Data Guide

## Overview

The `seed_demo` command populates a complete, realistic dataset for local development and exploration. It is **idempotent** — safe to run multiple times.

## Setup

```bash
# First time
cp .env.example .env
docker compose up -d
docker compose run --rm web python manage.py migrate
make demo          # runs seed_groups + seed_demo

# Reset to clean state
make reset-demo    # wipes DB, re-migrates, re-seeds
```

## What gets created

| Entity | Count | Details |
|---|---|---|
| Member States | 5 | Kenya, Nigeria, Ethiopia, Ghana (Active); Senegal (Pending) |
| Delivery Addresses | 9 | 1–2 per MS |
| Users | 41 | 6 APPM staff + 35 MS users (all roles) |
| FX Rates | 13 | USD/EUR/KES/NGN/ETB/GHS/XOF — current + 30-day history |
| Notifications | 30 | 10 per Kenya/Nigeria/Ethiopia procurement officer |
| Audit Log entries | 20 | Full workflow trail: onboarding → shipment delay |

**Password for all demo accounts: `Demo@APPM2026`**

---

## Account Reference

### APPM Back-Office — http://localhost:8000/admin/

| Username | Role | Key capabilities |
|---|---|---|
| `appm_admin_demo` | APPM Administrator (R06) | User management, audit log, system config, group assignments |
| `appm_cs_demo` | Client Services Officer (R01) | MS profiles, inquiries, quotations, orders, complaints, documents |
| `appm_proc_demo` | Procurement Officer (R02) | Orders, shipments, PO references, FX rates view |
| `appm_fin_demo` | Finance Officer (R03) | Funding accounts, FX rates (edit), balance entries |
| `appm_qa_demo` | QA Officer (R04) | Inspection reports, non-conformance, CoA documents |
| `appm_senior_demo` | Senior Officer (R05) | Quotation internal approval, escalation decisions |

### MS Portal — http://localhost:8000/portal/

#### Kenya (MS-001) — Active

| Username | Role | Key capabilities |
|---|---|---|
| `ke_proc_01` | Procurement Officer (R01) | Submit inquiries, view quotations/orders/shipments, complaints |
| `ke_finance_01` | Finance Officer (R02) | Read-only: funding balance, FX rates |
| `ke_consign_01` | Consignee/Warehouse (R03) | Confirm receipt, record discrepancies, view shipment docs |
| `ke_qa_01` | Inspection/QA (R04) | Submit inspection reports, view product documents |
| `ke_it_01` | IT Coordinator (R05) | View-only: own profile |
| `ke_auth_01` | Senior Auth. Officer (R06) | Accept quotations, approve order amendments/cancellations |
| `ke_admin_01` | MS Administrator (R07) | Manage Kenya users (activate/deactivate, assign roles) |

#### Other Member States (same role structure)

| Prefix | MS | Status | Notes |
|---|---|---|---|
| `ng_*` | Nigeria (MS-002) | Active | Full data, use for isolation testing |
| `et_*` | Ethiopia (MS-003) | Active | Notifications seeded |
| `gh_*` | Ghana (MS-004) | Active | Minimal data |
| `sn_*` | Senegal (MS-005) | Pending | No T&Cs signed — procurement blocked in Sprint 2+ |

---

## Suggested Exploration Scenarios

### 1. Data Isolation (TD-007)
Demonstrates the core MS data isolation guarantee.

```
Log in as ke_proc_01  → Portal → any list → see Kenya data only
Log in as ng_proc_01  → Portal → same list → see Nigeria data only
```

No cross-MS data visible at any point. Enforced by `MSIsolationMixin.get_queryset()`.

### 2. Audit Trail
```
Log in as appm_admin_demo → Admin → Notifications → Audit Log
```
Shows 20 entries tracing a full workflow: MS onboarding → inquiry → quotation → order → shipment delay.

### 3. Notification Inbox
```
Log in as ke_proc_01 → Portal → Notifications → Notification
```
5 unread notifications (bold) + 5 read, covering inquiry acknowledgement, quotation issuance, order updates, shipment delay, and funding alert.

### 4. Role Segregation (MS-R07 vs APPM-R06)
```
Log in as ke_admin_01 → Portal → Members → Users
```
- Sees exactly 7 users (Kenya only)
- "Add user" button is absent (FR-M13-003: only APPM-R06 creates accounts)
- Can activate/deactivate and update role groups for Kenya users

### 5. FX Rates (ADL-030)
```
Log in as appm_fin_demo → Admin → Funding → FX Rates
```
Current and 30-day-old rates for 7 currency pairs. `appm_fin_demo` can add new rates; history is retained.

### 6. Pending MS (Senegal)
```
Log in as sn_proc_01 → Portal
```
Senegal is in Pending status. In Sprint 2, the T&Cs acceptance gate will block procurement actions until `sn_auth_01` accepts the agreement.

### 7. Invite Flow (ADL-027)
```
Log in as appm_admin_demo → Admin → Members → Users
Select any user → Action: "Send login invite email"
```
Dispatches a set-password email (printed to console in dev mode).

---

## Adding More Demo Data

To add data for a specific sprint as it is built, extend `seed_demo.py`:

```python
# At the end of the handle() method, add sprint-specific seeding:
from agreements.models import AgreementTemplate
AgreementTemplate.objects.get_or_create(
    version="1.0",
    defaults={"body": "...", "effective_date": date.today(), "published": True},
)
```

The command is designed to be extended sprint-by-sprint.
