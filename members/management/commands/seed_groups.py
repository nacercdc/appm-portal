"""
python manage.py seed_groups
-----------------------------
Creates the 13 Django Groups with correct permissions for all APPM roles.
Safe to run multiple times (idempotent).
"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


GROUPS = {
    # MS roles
    "ms_procurement": {
        "description": "MS-R01 — MS Procurement Officer",
        "permissions": [],  # defined per-app in Sprint 1+
    },
    "ms_finance": {
        "description": "MS-R02 — MS Finance Officer",
        "permissions": [],
    },
    "ms_consignee": {
        "description": "MS-R03 — MS Consignee / Warehouse Officer",
        "permissions": [],
    },
    "ms_inspection": {
        "description": "MS-R04 — MS Inspection / QA Focal Point",
        "permissions": [],
    },
    "ms_it": {
        "description": "MS-R05 — MS IT Coordinator",
        "permissions": [],
    },
    "ms_authoriser": {
        "description": "MS-R06 — MS Senior Authorising Officer",
        "permissions": [],
    },
    "ms_admin": {
        "description": "MS-R07 — MS Administrator",
        "permissions": [],
    },
    # APPM roles
    "appm_cs": {
        "description": "APPM-R01 — APPM Client Services Officer",
        "permissions": [],
    },
    "appm_procurement": {
        "description": "APPM-R02 — APPM Procurement Officer",
        "permissions": [],
    },
    "appm_finance": {
        "description": "APPM-R03 — APPM Finance Officer",
        "permissions": [],
    },
    "appm_qa": {
        "description": "APPM-R04 — APPM QA Officer",
        "permissions": [],
    },
    "appm_senior": {
        "description": "APPM-R05 — APPM Senior Officer",
        "permissions": [],
    },
    "appm_admin": {
        "description": "APPM-R06 — APPM Administrator",
        "permissions": [],
    },
}


class Command(BaseCommand):
    help = "Seed the 13 APPM role Groups (idempotent)"

    def handle(self, *args, **options):
        created_count = 0
        for name, config in GROUPS.items():
            group, created = Group.objects.get_or_create(name=name)
            if created:
                created_count += 1
                self.stdout.write(f"  Created group: {name}  ({config['description']})")
            else:
                self.stdout.write(f"  Exists:        {name}")

        self.stdout.write(
            self.style.SUCCESS(
                f"\nDone — {created_count} group(s) created, "
                f"{len(GROUPS) - created_count} already existed."
            )
        )
