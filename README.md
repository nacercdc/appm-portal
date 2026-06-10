# APPM Member-State Portal — Local Development Setup

## Prerequisites

- Docker Desktop (macOS / Linux)
- Git

---

## 1. First-time setup

```bash
# Clone the repo (or open the project folder)
cd /path/to/APPM

# Copy environment config
cp .env.example .env

# Start all services (Django + PostgreSQL + Redis + Azurite)
docker compose up -d

# Run database migrations
docker compose run --rm web python manage.py migrate

# Seed role groups (13 Django Groups)
docker compose run --rm web python manage.py seed_groups

# Load demo data (5 MS, 41 users, FX rates, notifications, audit trail)
docker compose run --rm web python manage.py seed_demo
```

---

## 2. Access the application

| Interface | URL | Purpose |
|---|---|---|
| **APPM Back-Office** | http://localhost:8000/admin/ | APPM staff (6 roles) |
| **MS Portal** | http://localhost:8000/portal/ | Member State users (7 roles) |

**All demo accounts use the same password: `Demo@APPM2026`**

---

## 3. Demo accounts

### APPM Staff (Back-Office at `/admin/`)

| Username | Role | What you can see |
|---|---|---|
| `appm_admin_demo` | APPM Administrator | User management, system config, audit log |
| `appm_cs_demo` | Client Services Officer | Inquiries, quotations, orders, complaints, MS profiles |
| `appm_proc_demo` | Procurement Officer | Orders, shipments, FX rates |
| `appm_fin_demo` | Finance Officer | Funding accounts, FX rates |
| `appm_qa_demo` | QA Officer | Inspection reports |
| `appm_senior_demo` | Senior Officer | Quotation approvals, dashboards |

### Member State — Kenya (`/portal/`) — Active MS

| Username | Role | What you can see |
|---|---|---|
| `ke_proc_01` | Procurement Officer | Inquiries, quotations, orders, shipments, notifications |
| `ke_finance_01` | Finance Officer | Funding balances (read-only) |
| `ke_consign_01` | Consignee/Warehouse | Shipments, receipt confirmation |
| `ke_qa_01` | Inspection/QA | Inspection reports |
| `ke_it_01` | IT Coordinator | Own profile view |
| `ke_auth_01` | Senior Auth. Officer | Quotation acceptance, order approvals |
| `ke_admin_01` | MS Administrator | User management for Kenya users only |

### Other Member States (same role structure)

| MS | Username prefix | Status |
|---|---|---|
| Nigeria | `ng_*` | Active |
| Ethiopia | `et_*` | Active |
| Ghana | `gh_*` | Active |
| Senegal | `sn_*` | Pending (limited access — no T&Cs signed yet) |

---

## 4. What to explore

### Data isolation (key architectural guarantee)
Log in as `ke_proc_01` → browse any list → you only see Kenya data.
Log in as `ng_proc_01` → browse the same list → you only see Nigeria data.
Neither can see the other's records.

### Audit trail
Log in as `appm_admin_demo` → Admin → Audit Log → see the 20-entry
workflow trail from MS onboarding through to shipment delay.

### Notifications
Log in as `ke_proc_01` → Portal → Notifications → 5 unread + 5 read
notifications covering the full lifecycle.

### FX Rates
Log in as `appm_fin_demo` → Admin → Funding → FX Rates →
current and 30-day-old rates for USD/EUR/KES/NGN/ETB/GHS/XOF.

### Role segregation
Log in as `ke_admin_01` → Portal → Users → can only see Kenya users,
cannot add new users (APPM-R06 creates, MS-R07 manages).

---

## 5. Useful commands

```bash
# Stop all services
docker compose down

# Reset everything (delete DB + start fresh)
docker compose down -v
docker compose up -d
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py seed_groups
docker compose run --rm web python manage.py seed_demo

# Run unit tests
docker compose run --rm web pytest --tb=short -q

# Open a Django shell
docker compose run --rm web python manage.py shell

# View logs
docker compose logs -f web
docker compose logs -f worker
```

---

## 6. Sprint status

| Sprint | Status | Modules |
|---|---|---|
| S0 — Foundation | ✅ Done | Project skeleton, 2 admin sites, CI/CD |
| S1 — Profiles & Users | ✅ Done | M01 MS Profiles, M13 User Admin |
| S2 — Agreements & Catalogue | 🔜 Next | M02 MoU/T&Cs, M03 Product Catalogue |
| S3–S8 | Planned | Full procurement lifecycle |

---

## 7. Architecture quick reference

```
/admin/   → APPMAdminSite  (APPM-R01 through APPM-R06)
/portal/  → MSPortalSite   (MS-R01 through MS-R07)

Every MS-facing ModelAdmin extends MSIsolationMixin
→ get_queryset() filters by request.user.member_state

AUTH_USER_MODEL = members.User
All 13 roles = Django Groups
```
