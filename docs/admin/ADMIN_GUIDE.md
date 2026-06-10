# System Administration Guide

**Audience:** APPM-R06 (Administrator) and DevOps
**Covers:** User management, access reviews, audit log, configuration, backup

---

## 1. User Lifecycle

### Creating accounts
Only APPM-R06 can create user accounts. MS Administrators (MS-R07) manage existing accounts within their own MS but cannot create new ones.

```
Admin → Members → Users → Add User
```

**Checklist:**
- [ ] Username follows convention: `[ms_code]_[role]_[seq]` or `appm_[role]_[seq]`
- [ ] Member State set (null only for APPM staff)
- [ ] `is_appm_staff` ticked for APPM users (grants back-office access)
- [ ] `must_change_password` ticked
- [ ] Role Group assigned (exactly one group per user)
- [ ] Email address set (required for invite + notifications)
- [ ] Invite email sent via Actions → Send login invite email

### Modifying accounts
```
Admin → Members → Users → [select user]
```
- **Deactivate:** untick `Active` → Save. User cannot log in. Recommended over deletion.
- **Change role:** update Groups field. Effective immediately.
- **Reset password:** Actions → Send login invite email (generates new set-password link)
- **Never delete** user accounts — this breaks audit log FK references. Deactivate instead.

### Role Groups (13 groups)

| Group name | Role | Site |
|---|---|---|
| `ms_procurement` | MS-R01 | Portal |
| `ms_finance` | MS-R02 | Portal |
| `ms_consignee` | MS-R03 | Portal |
| `ms_inspection` | MS-R04 | Portal |
| `ms_it` | MS-R05 | Portal |
| `ms_authoriser` | MS-R06 | Portal |
| `ms_admin` | MS-R07 | Portal |
| `appm_cs` | APPM-R01 | Back-office |
| `appm_procurement` | APPM-R02 | Back-office |
| `appm_finance` | APPM-R03 | Back-office |
| `appm_qa` | APPM-R04 | Back-office |
| `appm_senior` | APPM-R05 | Back-office |
| `appm_admin` | APPM-R06 | Back-office |

To re-seed groups after DB reset: `python manage.py seed_groups`

---

## 2. Quarterly Access Review (WF-ADM-003)

Run every quarter (or when a staff member leaves).

**APPM staff review:**
1. Admin → Members → Users → filter `is_appm_staff=True`, `is_active=True`
2. For each user: confirm role group is still appropriate
3. Deactivate any users who have left or changed function
4. Log completion in Audit Log (Notes: "Q[n] [year] APPM access review complete")

**MS user review:**
1. Contact each MS Administrator (R07) to review their user list
2. MS-R07 can deactivate users in the portal themselves
3. Confirm with MS Administrator that the review is complete
4. Log completion: Admin → Notifications → Audit Log → verify R07 activity

---

## 3. Audit Log

**Location:** Admin → Notifications → Audit Log

The audit log is **immutable** — no entry can be edited or deleted (enforced at model level). Every workflow event, data change, login, document upload, and export is recorded automatically.

**Searching the log:**
- Filter by `event_type` (STATUS, APPROVE, UPLOAD, etc.)
- Filter by `entity_type` (Inquiry, Quotation, MemberState, etc.)
- Search by `entity_ref` (e.g. "INQ-2026-001")
- Filter by `user` username

**Exporting:** Use Admin list view → select all → Export (Sprint 7 feature). For now, use Django shell:
```python
from notifications.models import AuditLog
import csv
qs = AuditLog.objects.filter(entity_type="Inquiry")
# write to CSV...
```

---

## 4. Notification Rules

**Location:** Admin → Notifications → Notification Rules (Sprint 7)

Until Sprint 7, all notification rules are hardcoded in `notifications/tasks.py`. To change which events generate emails vs. in-app notifications, edit the relevant Celery task.

---

## 5. FX Rate Maintenance

**Who:** APPM-R03 (Finance Officer) maintains rates. APPM-R06 has read access.

**Frequency:** Update at least weekly, or before any quotation issuance.

**Location:** Admin → Funding → FX Rates → Add FX Rate

Rates are date-stamped and historical entries are retained. The system uses the most recent rate at or before the quotation issuance date.

---

## 6. Production Operations

### Deployment
```bash
# Pull latest image
docker compose pull

# Run migrations (always before restarting web)
docker compose run --rm web python manage.py migrate

# Collect static files
docker compose run --rm web python manage.py collectstatic --noinput

# Restart services
docker compose up -d
```

### Database backup
```bash
# Manual backup
docker compose exec db pg_dump -U appm appm > backup_$(date +%Y%m%d).sql

# Restore
cat backup_20260610.sql | docker compose exec -T db psql -U appm appm
```

Automated daily backups are configured in `docker-compose.prod.yml` (Sprint 8).

### Viewing logs
```bash
docker compose logs -f web      # Django application
docker compose logs -f worker   # Celery worker (notifications, SLA timers)
docker compose logs -f beat     # Celery beat (scheduled tasks)
```

### Checking Celery workers
```bash
# Worker status
docker compose exec worker celery -A appm.celery inspect active

# Queue length
docker compose exec worker celery -A appm.celery inspect reserved
```

### Brute-force lockout management (django-axes)
```bash
# List locked accounts
docker compose run --rm web python manage.py axes_list_attempts

# Unlock a specific user
docker compose run --rm web python manage.py axes_reset_user --username [username]

# Reset all lockouts
docker compose run --rm web python manage.py axes_reset
```

---

## 7. Security Checklist

Run before each production deployment (Sprint 8 will automate this):

```bash
docker compose run --rm web python manage.py check --deploy
bandit -c bandit.toml -r . -q
safety check -r requirements.txt
```

Key settings to verify in `appm/settings/prod.py`:
- `DEBUG = False`
- `SECRET_KEY` loaded from environment (not hardcoded)
- `SECURE_SSL_REDIRECT = True`
- `SESSION_COOKIE_SECURE = True`
- `CSRF_COOKIE_SECURE = True`
- `ALLOWED_HOSTS` set to production domain only
