"""
python manage.py seed_e2e_users
--------------------------------
Creates test user accounts for E2E (Robot Framework) and load (Locust) tests.
Idempotent — safe to run multiple times.
Creates 2 Member States (Kenya MS-001, Nigeria MS-002) and one user per role.
"""
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand


TEST_PASS = "TestPass123!"

MS_STATES = [
    {"name": "Kenya", "country": "Kenya", "region": "East Africa",  "base_currency": "USD"},
    {"name": "Nigeria", "country": "Nigeria", "region": "West Africa", "base_currency": "USD"},
]

# (username, first_name, last_name, group_name, ms_name, is_appm_staff)
USERS = [
    # APPM users (no member_state)
    ("appm_admin_test",   "APPM",  "Admin",    "appm_admin",    None,     True),
    ("appm_cs_test",      "APPM",  "CS",       "appm_cs",       None,     True),
    ("appm_proc_test",    "APPM",  "Proc",     "appm_procurement", None,  True),
    ("appm_fin_test",     "APPM",  "Finance",  "appm_finance",  None,     True),
    ("appm_qa_test",      "APPM",  "QA",       "appm_qa",       None,     True),
    ("appm_senior_test",  "APPM",  "Senior",   "appm_senior",   None,     True),
    # Kenya MS users
    ("ms_admin_ke_test",  "MS-KE", "Admin",    "ms_admin",      "Kenya",  False),
    ("ms_proc_ke_test",   "MS-KE", "Proc",     "ms_procurement","Kenya",  False),
    ("ms_fin_ke_test",    "MS-KE", "Finance",  "ms_finance",    "Kenya",  False),
    ("ms_consignee_ke",   "MS-KE", "Consign",  "ms_consignee",  "Kenya",  False),
    ("ms_qa_ke_test",     "MS-KE", "QA",       "ms_inspection", "Kenya",  False),
    ("ms_it_ke_test",     "MS-KE", "IT",       "ms_it",         "Kenya",  False),
    ("ms_auth_ke_test",   "MS-KE", "Auth",     "ms_authoriser", "Kenya",  False),
    # Nigeria MS users (for isolation tests)
    ("ms_admin_ng_test",  "MS-NG", "Admin",    "ms_admin",      "Nigeria",False),
    ("ms_proc_ng_test",   "MS-NG", "Proc",     "ms_procurement","Nigeria",False),
    ("ms_fin_ng_test",    "MS-NG", "Finance",  "ms_finance",    "Nigeria",False),
]


class Command(BaseCommand):
    help = "Seed E2E / load test user accounts (idempotent)"

    def handle(self, *args, **options):
        from members.models import MemberState, User

        # Create member states
        ms_map = {}
        for ms_data in MS_STATES:
            ms, created = MemberState.objects.get_or_create(
                name=ms_data["name"],
                defaults={k: v for k, v in ms_data.items() if k != "name"},
            )
            ms_map[ms_data["name"]] = ms
            status = "Created" if created else "Exists "
            self.stdout.write(f"  {status} MemberState: {ms.ms_id} {ms.name}")

        # Create users
        created_count = 0
        for username, fname, lname, group_name, ms_name, is_appm in USERS:
            ms = ms_map.get(ms_name) if ms_name else None
            try:
                group = Group.objects.get(name=group_name)
            except Group.DoesNotExist:
                self.stderr.write(f"  WARN: group '{group_name}' not found — run seed_groups first")
                continue

            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": fname,
                    "last_name": lname,
                    "member_state": ms,
                    "is_appm_staff": is_appm,
                    "is_staff": is_appm,
                    "must_change_password": False,
                    "is_active": True,
                },
            )
            if created:
                user.set_password(TEST_PASS)
                user.save()
                user.groups.set([group])
                created_count += 1
                self.stdout.write(f"  Created user: {username} [{group_name}]")
            else:
                self.stdout.write(f"  Exists  user: {username}")

        self.stdout.write(self.style.SUCCESS(
            f"\nDone — {created_count} user(s) created."
        ))
