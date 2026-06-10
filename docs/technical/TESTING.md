# Testing Guide

**Audience:** Developers and QA engineers
**Covers:** All 5 testing layers: unit, E2E, load, security, accessibility

---

## 1. Quick Reference

```bash
make test                   # unit + integration (pytest)
make test-e2e               # Robot Framework smoke suite
make test-e2e-full          # all Robot suites
make test-load              # Locust 20-user 60s baseline
make test-security-static   # Bandit + Safety
make test-security-dast     # OWASP ZAP (requires running server)
make test-accessibility     # axe-core via Selenium
make test-all               # unit + static security + E2E smoke
```

---

## 2. Unit and Integration Tests (pytest-django)

**Location:** `[app]/tests/test_*.py`
**Config:** `pytest.ini`, `appm/settings/test.py`

```bash
# All tests
pytest --tb=short -q

# Specific app
pytest members/tests/ -v

# Specific tag/marker
pytest -m "isolation"

# With coverage report
coverage run -m pytest && coverage report --fail-under=70
```

### Writing tests

```python
# Use pytest fixtures — not Django TestCase
import pytest
from members.models import MemberState, User

@pytest.fixture
def ms_ke(db):
    return MemberState.objects.create(name="Kenya", country="Kenya", region="East Africa")

class TestMSIsolation:
    def test_portal_admin_filters_to_own_ms(self, db, ms_ke, ms_ng):
        from members.admin import MemberStateMSAdmin
        from appm.admin_sites import ms_portal
        admin = MemberStateMSAdmin(MemberState, ms_portal)
        # ...
```

**Test coverage target:** 70% minimum (enforced in CI). New models should aim for 90%+.

**Mandatory test types per model:**
- Model creation + `__str__`
- Status transitions (valid and invalid)
- MS isolation (portal `get_queryset` filters correctly)
- Permission boundaries (`has_add_permission`, `has_change_permission`)

---

## 3. E2E Tests (Robot Framework + SeleniumLibrary)

**Location:** `tests/e2e/`
**Browser:** Headless Chrome (CI) / Chrome (local)

### Running locally

```bash
# Requires: Chrome installed + app running on localhost:8000 + demo data loaded
make demo          # if not already done
make test-e2e      # smoke tests only (~5 min)
make test-e2e-full # all suites (~20 min)
```

### Suite inventory

| Suite | Tags | FRs covered |
|---|---|---|
| `01_auth.robot` | auth, smoke | Login, cross-site prevention |
| `02_ms_profile.robot` | m01, sprint1 | MS profile CRUD, isolation |
| `03_ms_data_isolation.robot` | isolation, critical | Cross-MS data access prevention |
| `04_user_management.robot` | m13, sprint1 | User CRUD, invite, role management |

### Writing a new suite

```robot
*** Settings ***
Resource    ../keywords/appm_keywords.robot
Resource    ../resources/test_data.robot
Suite Setup    Open APPM Browser
Suite Teardown    Close APPM Browser

*** Test Cases ***
Feature Works As Expected
    [Tags]    m02    sprint2    functional
    Log In As APPM User    ${APPM_CS_USER}    ${APPM_CS_PASS}
    Go To Admin Module    agreements    agreementtemplate
    # ... assertions
```

**Tagging convention:**
- `smoke` — run on every PR
- `functional` — feature behaviour
- `isolation` — MS data isolation
- `critical` — must never fail in production
- `security` — access control
- `sprint[n]` — which sprint introduced the test

### CI behaviour
- PRs: `--include smoke` only (fast)
- Main branch: full suite
- Results uploaded as GitHub Actions artifact (`robot-results/`)

---

## 4. Load Testing (Locust)

**Location:** `tests/load/locustfile.py`

### Running locally

```bash
# Headless (script mode)
make test-load   # 20 users, 60s, exits with code 1 if NFR-PER-001 breached

# Interactive UI (browser at http://localhost:8089)
locust -f tests/load/locustfile.py --host http://localhost:8000
```

### NFR thresholds (auto-checked)

| Metric | Threshold | Source |
|---|---|---|
| p95 response time | < 2000ms | NFR-PER-001 |
| Error rate | < 1% | NFR-PER-001 |

The `@events.quitting` hook in `locustfile.py` sets exit code 1 if either threshold is breached. CI fails the load test job on exit code 1.

### User scenarios

| Class | Weight | Simulates |
|---|---|---|
| `APPMStaffUser` | 1 | APPM-R01 browsing inquiries, quotations, orders, MS list |
| `MSProcurementUser` | 5 | MS-R01 browsing dashboard, catalogue, inquiries, shipments |

Ratio 1:5 reflects expected real-world usage pattern.

### CI behaviour
Load test runs **on `main` branch only** (not PRs). 20 users, 30s ramp, 30s run.

---

## 5. Static Security Analysis

### Bandit (Python code scanning)

```bash
make test-security-static   # runs bandit + safety together

# Or separately:
bandit -c bandit.toml -r . -q
```

Config: `bandit.toml`
- Fails on Medium+ severity + Medium+ confidence
- Excludes: `tests/`, `*/migrations/*`
- Skips: B101 (assert_used), B311 (pseudo-random)

### Safety (dependency CVE scanning)

```bash
safety check --policy-file .safety-policy.yml -r requirements.txt
```

Config: `.safety-policy.yml`
- Ignores CVSS < 4.0 (Low severity)
- Fails on any Medium+ vulnerability in pinned dependencies

**Both run on every PR** in the `static` CI job (fast, < 30s).

---

## 6. DAST — OWASP ZAP

### Via Docker Compose (local)
```bash
# Requires app to be running
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py seed_groups
docker compose run --rm web python manage.py seed_demo
docker compose up -d web

# Run ZAP scan (outputs HTML report to tests/security/zap-report.html)
make test-security-dast
```

### Rule overrides
`tests/security/zap-rules.tsv` suppresses known Django admin false-positives:
- 10015 (Cache-control header) — Django admin sets this correctly
- 10027 (Suspicious comments) — dev-only
- 10096 (Unix timestamps) — intentional

### CI behaviour
ZAP runs **nightly only** (01:00 UTC schedule) on the `main` branch. Report uploaded as artifact `zap-report`.

---

## 7. Accessibility Testing (axe-core)

**Location:** `tests/accessibility/test_axe_admin.py`
**Standard:** WCAG 2.1 AA (NFR-ACC-001)

```bash
# Requires: Chrome + app running + demo data loaded
make test-accessibility
```

Pages tested:
- Portal login
- Portal dashboard
- Catalogue list
- Inquiry list
- Notifications list

**Failure threshold:** Any `critical` or `serious` axe violation fails the test. Moderate/minor violations are reported but do not fail.

---

## 8. CI Pipeline Summary

```
Push / PR
├── static    ruff lint + bandit + safety          ← every PR, ~30s
├── test      pytest + coverage ≥70%               ← every PR, ~2min
└── e2e       Robot Framework --include smoke      ← every PR, ~5min

Push to main
├── load      Locust 20 users 30s (NFR-PER-001)    ← main only
└── zap       OWASP ZAP baseline                   ← nightly schedule

Nightly (01:00 UTC)
├── e2e full  All Robot suites                     ← nightly
└── zap       OWASP ZAP                            ← nightly
```

Results artifacts retained for 7 days in GitHub Actions.
