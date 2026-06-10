# APPM Member-State Portal — Documentation Index

**African Pooled Procurement Mechanism — Client Application**
Version: Sprint 1 (June 2026) | Django 5.x

---

## Documentation Map

| Audience | Document | Description |
|---|---|---|
| All | [Demo Data Guide](developer/DEMO_DATA.md) | Get the app running and explore demo accounts |
| MS Portal Users | [Portal User Guide](user/PORTAL_USER_GUIDE.md) | All 7 MS roles: what each can do in the portal |
| APPM Staff | [Back-Office Guide](user/BACKOFFICE_USER_GUIDE.md) | All 6 APPM roles: back-office operations |
| System Admins | [Admin Guide](admin/ADMIN_GUIDE.md) | User management, access reviews, audit log, config |
| Developers | [Developer Guide](developer/DEVELOPER_GUIDE.md) | Setup, architecture, coding conventions, adding features |
| Developers | [Testing Guide](technical/TESTING.md) | Unit, E2E, load, security, accessibility testing |
| Architects | [Architecture Reference](technical/ARCHITECTURE.md) | System design, data model, decisions log |

---

## Quick Start (3 commands)

```bash
cp .env.example .env
docker compose up -d && docker compose run --rm web python manage.py migrate
make demo
```

Then open http://localhost:8000/admin/ — log in as `appm_admin_demo` / `Demo@APPM2026`

---

## Current Sprint Status

| Sprint | Weeks | Status | Modules |
|---|---|---|---|
| S0 — Foundation | Wk 1 | ✅ Complete | Project skeleton, 2 admin sites, full CI/CD |
| S1 — Profiles & Users | Wk 2–3 | ✅ Complete | M01 MS Profiles, M13 User Admin |
| S2 — Agreements & Catalogue | Wk 4–5 | 🔜 Next | M02 MoU/T&Cs, M03 Product Catalogue |
| S3 — Planning & Inquiries | Wk 6–7 | Planned | M04, M05a |
| S4 — Quotations & Funding | Wk 8–9 | Planned | M06, M07 |
| S5 — Orders & Shipments | Wk 10–11 | Planned | M08, M09 |
| S6 — Receipt & Complaints | Wk 12–13 | Planned | M10, M11 |
| S7 — Documents & Dashboards | Wk 14–15 | Planned | M12, M13 |
| S8 — NFR Hardening + UAT | Wk 16–17 | Planned | Security, accessibility, UAT pack |
