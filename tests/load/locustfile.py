"""
tests/load/locustfile.py
------------------------
Locust load test scenarios for the APPM application.
Run:  locust -f tests/load/locustfile.py --host http://localhost:8000

Scenarios:
  APPMStaffUser  — back-office usage pattern (APPM-R01)
  MSProcurementUser — portal usage pattern (MS-R01)

NFR targets (NFR-PER-001 to NFR-PER-003):
  - List views: p95 < 2s under 50 concurrent users
  - Form saves: p95 < 3s
  - Dashboard: p95 < 3s
"""
import os
from locust import HttpUser, task, between, events
from locust.exception import StopUser


APPM_USER = os.getenv("LOAD_APPM_USER", "appm_cs_test")
APPM_PASS = os.getenv("LOAD_APPM_PASS", "TestPass123!")
MS_USER   = os.getenv("LOAD_MS_USER",   "ms_proc_ke_test")
MS_PASS   = os.getenv("LOAD_MS_PASS",   "TestPass123!")


class APPMStaffUser(HttpUser):
    """
    Simulates an APPM Client Services Officer browsing the back-office.
    Typical weight: 1 APPM user per 5 MS users.
    """
    weight       = 1
    wait_time    = between(2, 8)
    host         = os.getenv("LOAD_HOST", "http://localhost:8000")

    def on_start(self):
        """Login before task execution."""
        resp = self.client.get("/admin/login/")
        csrf = self._get_csrf(resp)
        resp = self.client.post("/admin/login/", data={
            "username": APPM_USER,
            "password": APPM_PASS,
            "csrfmiddlewaretoken": csrf,
            "next": "/admin/",
        }, headers={"Referer": f"{self.host}/admin/login/"})
        if resp.status_code not in (200, 302):
            raise StopUser()

    @task(3)
    def view_inquiry_list(self):
        self.client.get("/admin/inquiries/inquiry/", name="/admin/inquiries/inquiry/ [list]")

    @task(2)
    def view_quotation_list(self):
        self.client.get("/admin/quotations/quotation/", name="/admin/quotations/quotation/ [list]")

    @task(2)
    def view_order_list(self):
        self.client.get("/admin/orders/supplyorder/", name="/admin/orders/supplyorder/ [list]")

    @task(1)
    def view_member_state_list(self):
        self.client.get("/admin/members/memberstate/", name="/admin/members/memberstate/ [list]")

    @task(1)
    def view_admin_dashboard(self):
        self.client.get("/admin/", name="/admin/ [dashboard]")

    @staticmethod
    def _get_csrf(response) -> str:
        from http.cookiejar import CookieJar
        for cookie in response.cookies:
            if cookie.name == "csrftoken":
                return cookie.value
        return ""


class MSProcurementUser(HttpUser):
    """
    Simulates an MS Procurement Officer using the portal.
    Typical weight: 5 MS users per 1 APPM user.
    """
    weight       = 5
    wait_time    = between(3, 12)
    host         = os.getenv("LOAD_HOST", "http://localhost:8000")

    def on_start(self):
        resp = self.client.get("/portal/login/")
        csrf = APPMStaffUser._get_csrf(resp)
        resp = self.client.post("/portal/login/", data={
            "username": MS_USER,
            "password": MS_PASS,
            "csrfmiddlewaretoken": csrf,
            "next": "/portal/",
        }, headers={"Referer": f"{self.host}/portal/login/"})
        if resp.status_code not in (200, 302):
            raise StopUser()

    @task(4)
    def view_portal_dashboard(self):
        self.client.get("/portal/", name="/portal/ [dashboard]")

    @task(3)
    def browse_catalogue(self):
        self.client.get("/portal/catalogue/product/", name="/portal/catalogue/product/ [list]")

    @task(3)
    def view_inquiry_list(self):
        self.client.get("/portal/inquiries/inquiry/", name="/portal/inquiries/inquiry/ [list]")

    @task(2)
    def view_quotation_list(self):
        self.client.get("/portal/quotations/quotation/", name="/portal/quotations/quotation/ [list]")

    @task(1)
    def view_shipment_list(self):
        self.client.get("/portal/shipments/shipment/", name="/portal/shipments/shipment/ [list]")

    @task(1)
    def view_notification_list(self):
        self.client.get("/portal/notifications/notification/", name="/portal/notifications/ [list]")


@events.quitting.add_listener
def check_nfr_thresholds(environment, **kwargs):
    """
    Fail the load test if NFR-PER-001 thresholds are breached.
    p95 response time > 2000ms or error rate > 1% = FAIL.
    """
    stats = environment.runner.stats.total
    if stats.fail_ratio > 0.01:
        print(f"FAIL: Error rate {stats.fail_ratio:.1%} exceeds 1% threshold (NFR-PER-001)")
        environment.process_exit_code = 1
    if stats.get_response_time_percentile(0.95) > 2000:
        print(f"FAIL: p95 response time {stats.get_response_time_percentile(0.95):.0f}ms > 2000ms (NFR-PER-001)")
        environment.process_exit_code = 1
