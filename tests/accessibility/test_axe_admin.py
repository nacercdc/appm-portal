"""
tests/accessibility/test_axe_admin.py
--------------------------------------
WCAG 2.1 AA accessibility checks on key APPM portal pages using axe-core.
Satisfies NFR-ACC-001 (mature phase) — run in Sprint 8 and regression suite.

Requires:
    pip install selenium axe-selenium-python webdriver-manager
    ChromeDriver matching installed Chrome version (webdriver-manager handles this).
"""
import os
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from axe_selenium_python import Axe

BASE_URL   = os.getenv("AXE_BASE_URL",   "http://localhost:8000")
PORTAL_URL = os.getenv("AXE_PORTAL_URL", "http://localhost:8000/portal")
MS_USER    = os.getenv("AXE_MS_USER",    "ms_proc_ke_test")
MS_PASS    = os.getenv("AXE_MS_PASS",    "TestPass123!")


@pytest.fixture(scope="module")
def driver():
    opts = Options()
    opts.add_argument("--headless")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    service = Service(ChromeDriverManager().install())
    d = webdriver.Chrome(service=service, options=opts)
    yield d
    d.quit()


def login_portal(driver, username, password):
    driver.get(f"{PORTAL_URL}/login/")
    driver.find_element("id", "id_username").send_keys(username)
    driver.find_element("id", "id_password").send_keys(password)
    driver.find_element("xpath", "//input[@type='submit']").click()


def run_axe(driver, url: str, context: str = None) -> dict:
    """Navigate to url, inject axe-core, run analysis, return results."""
    driver.get(url)
    axe = Axe(driver)
    axe.inject()
    return axe.run(context=context)


def assert_no_critical_violations(results: dict, page_name: str):
    """Fail test if any critical or serious axe violations found."""
    violations = [
        v for v in results.get("violations", [])
        if v["impact"] in ("critical", "serious")
    ]
    if violations:
        report = "\n".join(
            f"  [{v['impact'].upper()}] {v['id']}: {v['description']}\n"
            f"    Nodes: {[n['html'][:80] for n in v['nodes'][:2]]}"
            for v in violations
        )
        pytest.fail(
            f"{page_name}: {len(violations)} critical/serious axe violation(s):\n{report}"
        )


class TestPortalAccessibility:

    def test_portal_login_page(self, driver):
        results = run_axe(driver, f"{PORTAL_URL}/login/")
        assert_no_critical_violations(results, "Portal Login")

    def test_portal_dashboard(self, driver):
        login_portal(driver, MS_USER, MS_PASS)
        results = run_axe(driver, f"{PORTAL_URL}/")
        assert_no_critical_violations(results, "Portal Dashboard")

    def test_catalogue_list(self, driver):
        results = run_axe(driver, f"{PORTAL_URL}/catalogue/product/")
        assert_no_critical_violations(results, "Catalogue List")

    def test_inquiry_list(self, driver):
        results = run_axe(driver, f"{PORTAL_URL}/inquiries/inquiry/")
        assert_no_critical_violations(results, "Inquiry List")

    def test_notification_list(self, driver):
        results = run_axe(driver, f"{PORTAL_URL}/notifications/notification/")
        assert_no_critical_violations(results, "Notifications")
