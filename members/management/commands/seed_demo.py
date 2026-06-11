"""
python manage.py seed_demo
---------------------------
Populates the database with realistic demo data for local exploration.
Safe to run after seed_groups. Idempotent.

Creates:
  - 5 Member States (Kenya, Nigeria, Ethiopia, Ghana, Senegal)
  - 2-3 Delivery Addresses per MS
  - 1 user per role per MS (7 MS roles × 5 MS = 35 MS users)
  - 6 APPM staff users (one per APPM role)
  - FX rates for USD/EUR/KES/NGN/ETB/GHS/XOF
  - 10 sample Notifications per MS procurement officer
  - 20 sample AuditLog entries showing a typical workflow trail
"""
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import date, timedelta
from decimal import Decimal

DEMO_PASS = "Demo@APPM2026"

MEMBER_STATES = [
    {
        "name": "Kenya",
        "country": "Kenya",
        "region": "East Africa",
        "base_currency": "USD",
        "status": "ACTIVE",
        "primary_contact_name": "Dr. Amina Odhiambo",
        "primary_contact_email": "a.odhiambo@health.go.ke",
        "primary_contact_phone": "+254 20 271 7077",
        "addresses": [
            {"label": "Kenya Medical Supplies Authority — Nairobi",
             "street": "Cove Court, 1st Ngong Avenue",
             "city": "Nairobi", "country": "Kenya", "postal_code": "00202",
             "contact_name": "Peter Kamau", "contact_phone": "+254 720 000001", "is_default": True},
            {"label": "Coast General Hospital Stores — Mombasa",
             "street": "Hospital Road", "city": "Mombasa", "country": "Kenya",
             "contact_name": "Fatuma Ali", "contact_phone": "+254 720 000002", "is_default": False},
        ],
        "users": [
            ("ke_proc_01",    "Grace",    "Wanjiku",   "ms_procurement"),
            ("ke_finance_01", "James",    "Otieno",    "ms_finance"),
            ("ke_consign_01", "Samuel",   "Mutua",     "ms_consignee"),
            ("ke_qa_01",      "Dr. Lena", "Njoroge",   "ms_inspection"),
            ("ke_it_01",      "Brian",    "Karanja",   "ms_it"),
            ("ke_auth_01",    "Prof. Alice","Mwangi",  "ms_authoriser"),
            ("ke_admin_01",   "Rose",     "Kimani",    "ms_admin"),
        ],
    },
    {
        "name": "Nigeria",
        "country": "Nigeria",
        "region": "West Africa",
        "base_currency": "USD",
        "status": "ACTIVE",
        "primary_contact_name": "Dr. Chukwuemeka Obi",
        "primary_contact_email": "c.obi@health.gov.ng",
        "primary_contact_phone": "+234 9 523 0010",
        "addresses": [
            {"label": "National Agency for Food & Drug Administration — Abuja",
             "street": "Plot 2032, Olusegun Obasanjo Way",
             "city": "Abuja", "country": "Nigeria", "postal_code": "900108",
             "contact_name": "Tunde Adeyemi", "contact_phone": "+234 803 000001", "is_default": True},
            {"label": "Lagos State Central Medical Stores",
             "street": "8 Harvey Road, Yaba",
             "city": "Lagos", "country": "Nigeria",
             "contact_name": "Ngozi Okafor", "contact_phone": "+234 803 000002", "is_default": False},
        ],
        "users": [
            ("ng_proc_01",    "Adaeze",   "Nwosu",     "ms_procurement"),
            ("ng_finance_01", "Emeka",    "Eze",       "ms_finance"),
            ("ng_consign_01", "Bola",     "Adesanya",  "ms_consignee"),
            ("ng_qa_01",      "Dr. Kemi", "Adeleke",   "ms_inspection"),
            ("ng_it_01",      "Seun",     "Oladipo",   "ms_it"),
            ("ng_auth_01",    "Prof. Ngozi","Uzoma",   "ms_authoriser"),
            ("ng_admin_01",   "Chioma",   "Ihejirika", "ms_admin"),
        ],
    },
    {
        "name": "Ethiopia",
        "country": "Ethiopia",
        "region": "East Africa",
        "base_currency": "USD",
        "status": "ACTIVE",
        "primary_contact_name": "Dr. Tigist Haile",
        "primary_contact_email": "t.haile@moh.gov.et",
        "primary_contact_phone": "+251 11 551 7011",
        "addresses": [
            {"label": "Ethiopian Pharmaceuticals Supply Service — Addis Ababa",
             "street": "Bole Sub-City, Woreda 3",
             "city": "Addis Ababa", "country": "Ethiopia",
             "contact_name": "Abebe Girma", "contact_phone": "+251 911 000001", "is_default": True},
        ],
        "users": [
            ("et_proc_01",    "Hiwot",    "Tadesse",   "ms_procurement"),
            ("et_finance_01", "Dawit",    "Bekele",    "ms_finance"),
            ("et_consign_01", "Meseret",  "Alemu",     "ms_consignee"),
            ("et_qa_01",      "Dr. Yonas","Tesfaye",   "ms_inspection"),
            ("et_it_01",      "Eyasu",    "Hailu",     "ms_it"),
            ("et_auth_01",    "Ato Girma","Wolde",     "ms_authoriser"),
            ("et_admin_01",   "Selamawit","Kebede",    "ms_admin"),
        ],
    },
    {
        "name": "Ghana",
        "country": "Ghana",
        "region": "West Africa",
        "base_currency": "USD",
        "status": "ACTIVE",
        "primary_contact_name": "Dr. Kwame Asante",
        "primary_contact_email": "k.asante@moh.gov.gh",
        "primary_contact_phone": "+233 30 266 5421",
        "addresses": [
            {"label": "Centre for Plant Medicine Research — Accra",
             "street": "Dodowa Road, Mampong-Akuapem",
             "city": "Accra", "country": "Ghana",
             "contact_name": "Ama Owusu", "contact_phone": "+233 244 000001", "is_default": True},
        ],
        "users": [
            ("gh_proc_01",    "Akosua",   "Mensah",    "ms_procurement"),
            ("gh_finance_01", "Kofi",     "Boateng",   "ms_finance"),
            ("gh_consign_01", "Abena",    "Amoah",     "ms_consignee"),
            ("gh_qa_01",      "Dr. Yaa",  "Asiedu",    "ms_inspection"),
            ("gh_it_01",      "Kweku",    "Ansah",     "ms_it"),
            ("gh_auth_01",    "Prof. Esi","Adjei",     "ms_authoriser"),
            ("gh_admin_01",   "Afua",     "Quaye",     "ms_admin"),
        ],
    },
    {
        "name": "Senegal",
        "country": "Senegal",
        "region": "West Africa",
        "base_currency": "USD",
        "status": "PENDING",
        "primary_contact_name": "Dr. Aminata Diallo",
        "primary_contact_email": "a.diallo@sante.gouv.sn",
        "primary_contact_phone": "+221 33 869 4500",
        "addresses": [
            {"label": "Pharmacie Nationale d'Approvisionnement — Dakar",
             "street": "Route des Brasseries, Zone Industrielle",
             "city": "Dakar", "country": "Senegal",
             "contact_name": "Moussa Diop", "contact_phone": "+221 77 000001", "is_default": True},
        ],
        "users": [
            ("sn_proc_01",    "Fatou",    "Ndiaye",    "ms_procurement"),
            ("sn_finance_01", "Ibrahima", "Fall",      "ms_finance"),
            ("sn_auth_01",    "Prof. Cheikh","Diagne", "ms_authoriser"),
            ("sn_admin_01",   "Mariama",  "Sow",       "ms_admin"),
        ],
    },
]

APPM_USERS = [
    ("appm_cs_demo",       "Sophie",    "Müller",   "appm_cs",          True),
    ("appm_proc_demo",     "Jean",      "Dupont",   "appm_procurement", True),
    ("appm_fin_demo",      "Olumide",   "Adeyemi",  "appm_finance",     True),
    ("appm_qa_demo",       "Dr. Priya", "Sharma",   "appm_qa",          True),
    ("appm_senior_demo",   "Dr. David", "Mwenda",   "appm_senior",      True),
    ("appm_admin_demo",    "Claire",    "Leblanc",  "appm_admin",       True),
]

FX_RATES = [
    # from_currency, to_currency, rate, effective_date_offset_days
    ("EUR", "USD", Decimal("1.0850"), 0),
    ("KES", "USD", Decimal("0.00775"), 0),
    ("NGN", "USD", Decimal("0.000653"), 0),
    ("ETB", "USD", Decimal("0.01780"), 0),
    ("GHS", "USD", Decimal("0.06520"), 0),
    ("XOF", "USD", Decimal("0.001650"), 0),
    ("USD", "EUR", Decimal("0.9217"), 0),
    ("USD", "KES", Decimal("129.03"), 0),
    ("USD", "NGN", Decimal("1531.00"), 0),
    # Historical rates (30 days ago) for FX history demo
    ("EUR", "USD", Decimal("1.0790"), -30),
    ("KES", "USD", Decimal("0.00770"), -30),
    ("NGN", "USD", Decimal("0.000640"), -30),
]

NOTIFICATION_TEMPLATES = [
    ("INQUIRY_ACKNOWLEDGED", "Inquiry INQ-2026-001 Acknowledged",
     "Your inquiry INQ-2026-001 for Amoxicillin 500mg has been acknowledged by APPM and is under review."),
    ("QUOTATION_ISSUED", "Quotation QUO-2026-001 Issued",
     "A quotation has been issued for your inquiry INQ-2026-001. Please review and respond within 30 days."),
    ("QUOTATION_EXPIRY_WARNING", "Quotation QUO-2026-001 Expires in 6 Days",
     "Your quotation QUO-2026-001 is due to expire on 16 June 2026. Please confirm acceptance before the deadline."),
    ("ORDER_STATUS_UPDATE", "Order ORD-2026-001 — PO Placed",
     "APPM has placed a purchase order with the supplier for ORD-2026-001. Estimated production lead time: 8 weeks."),
    ("SHIPMENT_DISPATCHED", "Shipment SHP-2026-001 Dispatched",
     "Your order ORD-2026-001 has been dispatched. AWB: ETH-2026-00445. ETA: 28 June 2026."),
    ("SHIPMENT_DELAY", "Shipment SHP-2026-001 — Delay Notification",
     "APPM has flagged a delay on shipment SHP-2026-001. New estimated delivery: 5 July 2026. Reason: Customs clearance."),
    ("AGREEMENT_NEW_VERSION", "New T&Cs Agreement Available — Action Required",
     "APPM has published a new version of the MoU/T&Cs (v2.1). You must accept the updated agreement before placing new inquiries."),
    ("COMPLAINT_UPDATE", "Complaint CMP-2026-001 — Resolution Proposed",
     "APPM has proposed a resolution for complaint CMP-2026-001 regarding ORD-2026-001. Please review and confirm."),
    ("FUNDING_LOW_BALANCE", "Funding Account — Low Balance Alert",
     "Your funding account balance (USD 48,200) is below the alert threshold. Please contact APPM Finance to arrange additional funding."),
    ("SYSTEM_WELCOME", "Welcome to the APPM Member-State Portal",
     "Your account has been activated. You can now browse the product catalogue, submit inquiries, and track your orders."),
]


class Command(BaseCommand):
    help = "Seed rich demo data for local exploration (idempotent)"

    def handle(self, *args, **options):
        from members.models import MemberState, DeliveryAddress, User
        from notifications.models import AuditLog, Notification
        from funding.models import FXRate
        from agreements.models import AgreementVersion, MSAgreementAcceptance
        from catalogue.models import ProductCategory, Product

        self.stdout.write(self.style.MIGRATE_HEADING("\n=== APPM Demo Data Seed ===\n"))

        # ── 1. Member States + Addresses ─────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("Member States & Addresses"))
        ms_map = {}
        for ms_data in MEMBER_STATES:
            addresses = ms_data.pop("addresses")
            users_data = ms_data.pop("users")
            ms, created = MemberState.objects.get_or_create(
                name=ms_data["name"], defaults=ms_data,
            )
            ms_map[ms_data["name"]] = (ms, users_data)
            tag = "✓ Created" if created else "  Exists "
            self.stdout.write(f"  {tag}  {ms.ms_id}  {ms.name} [{ms.status}]")

            for addr in addresses:
                DeliveryAddress.objects.get_or_create(
                    member_state=ms, label=addr["label"], defaults=addr,
                )

        # ── 2. APPM Staff Users ───────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nAPPM Staff Users"))
        appm_cs_user = None
        for username, fname, lname, group_name, is_appm in APPM_USERS:
            try:
                group = Group.objects.get(name=group_name)
            except Group.DoesNotExist:
                self.stderr.write(f"  WARN: group '{group_name}' not found — run seed_groups first")
                continue
            is_superuser = (group_name == "appm_admin")
            user, created = User.objects.get_or_create(
                username=username,
                defaults=dict(first_name=fname, last_name=lname,
                              is_appm_staff=is_appm, is_staff=is_appm,
                              is_superuser=is_superuser,
                              must_change_password=False,
                              is_active=True, email=f"{username}@appm.africacdc.org"),
            )
            if created:
                user.set_password(DEMO_PASS)
                user.save()
                user.groups.set([group])
            if group_name == "appm_cs":
                appm_cs_user = user
            tag = "✓ Created" if created else "  Exists "
            self.stdout.write(f"  {tag}  {username}  [{group_name}]  {fname} {lname}")

        # ── 3. MS Users ───────────────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nMember State Users"))
        proc_users = []
        for ms_name, (ms, users_data) in ms_map.items():
            for username, fname, lname, group_name in users_data:
                try:
                    group = Group.objects.get(name=group_name)
                except Group.DoesNotExist:
                    continue
                user, created = User.objects.get_or_create(
                    username=username,
                    defaults=dict(first_name=fname, last_name=lname,
                                  member_state=ms, is_appm_staff=False,
                                  must_change_password=False, is_active=True,
                                  email=f"{username}@{ms.country.lower().replace(' ','')}.demo"),
                )
                if created:
                    user.set_password(DEMO_PASS)
                    user.save()
                    user.groups.set([group])
                else:
                    # Idempotency: ensure member_state is always set on existing users
                    update_fields = []
                    if user.member_state_id != ms.pk:
                        user.member_state = ms
                        update_fields.append("member_state")
                    if not user.is_active:
                        user.is_active = True
                        update_fields.append("is_active")
                    if update_fields:
                        user.save(update_fields=update_fields)
                    if not user.groups.filter(name=group_name).exists():
                        user.groups.add(group)
                if group_name == "ms_procurement":
                    proc_users.append(user)
                tag = "✓ Created" if created else "  Updated"
                self.stdout.write(f"  {tag}  {username}  [{ms.ms_id}]  {fname} {lname}")

        # ── 4. FX Rates ───────────────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nFX Rates"))
        fx_user = User.objects.filter(groups__name="appm_finance").first()
        created_count = 0
        for from_cur, to_cur, rate, offset in FX_RATES:
            eff_date = date.today() + timedelta(days=offset)
            _, created = FXRate.objects.get_or_create(
                from_currency=from_cur, to_currency=to_cur, effective_date=eff_date,
                defaults=dict(rate=rate, entered_by=fx_user),
            )
            if created:
                created_count += 1
        self.stdout.write(f"  {created_count} FX rates created ({len(FX_RATES)} total entries)")

        # ── 5. Notifications ─────────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nNotifications"))
        notif_count = 0
        for proc_user in proc_users[:3]:   # Kenya, Nigeria, Ethiopia procurement officers
            for i, (ntype, subject, message) in enumerate(NOTIFICATION_TEMPLATES):
                _, created = Notification.objects.get_or_create(
                    recipient=proc_user,
                    notification_type=ntype,
                    defaults=dict(
                        subject=subject,
                        message=message,
                        entity_type="Inquiry" if "INQ" in message else
                                    "Quotation" if "QUO" in message else
                                    "Order" if "ORD" in message else
                                    "Shipment" if "SHP" in message else "System",
                        channel="BOTH",
                        is_read=(i > 4),   # first 5 unread, rest read
                    ),
                )
                if created:
                    notif_count += 1
        self.stdout.write(f"  {notif_count} notifications created")

        # ── 6. Audit Log trail ────────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nAudit Log (demo workflow trail)"))
        ke_ms = ms_map["Kenya"][0]
        ke_proc = User.objects.filter(username="ke_proc_01").first()
        ke_auth = User.objects.filter(username="ke_auth_01").first()
        appm_cs = appm_cs_user or User.objects.filter(is_appm_staff=True).first()

        trail = [
            (AuditLog.EventType.CREATE,  "MemberState", ke_ms.pk,    ke_ms.ms_id,    appm_cs,  "MS profile created"),
            (AuditLog.EventType.STATUS,  "MemberState", ke_ms.pk,    ke_ms.ms_id,    appm_cs,  "Status: PENDING → ACTIVE"),
            (AuditLog.EventType.INVITE,  "User",        1,           "ke_proc_01",   appm_cs,  "Login invite sent"),
            (AuditLog.EventType.LOGIN,   "User",        1,           "ke_proc_01",   ke_proc,  "First login"),
            (AuditLog.EventType.CREATE,  "Inquiry",     1,           "INQ-2026-001", ke_proc,  "Inquiry submitted: Amoxicillin 500mg ×50,000"),
            (AuditLog.EventType.UPLOAD,  "Inquiry",     1,           "INQ-2026-001", ke_proc,  "Procurement plan attached"),
            (AuditLog.EventType.STATUS,  "Inquiry",     1,           "INQ-2026-001", appm_cs,  "Status: SUBMITTED → ACKNOWLEDGED"),
            (AuditLog.EventType.STATUS,  "Inquiry",     1,           "INQ-2026-001", appm_cs,  "Status: ACKNOWLEDGED → UNDER REVIEW"),
            (AuditLog.EventType.CREATE,  "Quotation",   1,           "QUO-2026-001", appm_cs,  "Quotation drafted for INQ-2026-001"),
            (AuditLog.EventType.APPROVE, "Quotation",   1,           "QUO-2026-001", appm_cs,  "APPM-R05 internal approval granted"),
            (AuditLog.EventType.STATUS,  "Quotation",   1,           "QUO-2026-001", appm_cs,  "Status: DRAFT → ISSUED — email sent to MS"),
            (AuditLog.EventType.UPLOAD,  "Quotation",   1,           "QUO-2026-001", ke_auth,  "Signed acceptance letter uploaded"),
            (AuditLog.EventType.APPROVE, "Quotation",   1,           "QUO-2026-001", ke_auth,  "MS-R06 acceptance confirmed"),
            (AuditLog.EventType.CREATE,  "SupplyOrder", 1,           "ORD-2026-001", appm_cs,  "Supply order auto-created from quotation acceptance"),
            (AuditLog.EventType.STATUS,  "SupplyOrder", 1,           "ORD-2026-001", appm_cs,  "Status: CREATED → PO PLACED (PO#: APPM-2026-0071)"),
            (AuditLog.EventType.STATUS,  "SupplyOrder", 1,           "ORD-2026-001", appm_cs,  "Status: PO PLACED → SUPPLIER CONFIRMED"),
            (AuditLog.EventType.STATUS,  "SupplyOrder", 1,           "ORD-2026-001", appm_cs,  "Status: SUPPLIER CONFIRMED → IN PRODUCTION"),
            (AuditLog.EventType.CREATE,  "Shipment",    1,           "SHP-2026-001", appm_cs,  "Shipment created — AWB: ETH-2026-00445"),
            (AuditLog.EventType.STATUS,  "Shipment",    1,           "SHP-2026-001", appm_cs,  "Status: PREPARED → IN TRANSIT"),
            (AuditLog.EventType.STATUS,  "Shipment",    1,           "SHP-2026-001", appm_cs,  "Status: IN TRANSIT → DELAYED (Customs clearance)"),
        ]

        log_count = 0
        # Only create if audit log is still sparse
        if AuditLog.objects.count() < 5:
            for event_type, entity_type, entity_id, entity_ref, user, notes in trail:
                AuditLog.objects.create(
                    event_type=event_type,
                    entity_type=entity_type,
                    entity_id=str(entity_id),
                    entity_ref=entity_ref,
                    user=user,
                    notes=notes,
                )
                log_count += 1
        self.stdout.write(f"  {log_count} audit log entries created")

        # ── 7. Agreement Versions & Acceptances (one per active MS) ──
        self.stdout.write(self.style.MIGRATE_LABEL("\nAgreement Versions & Acceptances"))

        # MS short-code → username prefix mapping for auth users
        MS_SHORT = {
            "Kenya": "ke", "Nigeria": "ng",
            "Ethiopia": "et", "Ghana": "gh",
        }
        # Active MS that have already accepted (SN is PENDING — leave unaccepted)
        ACCEPTED_MS = {"Kenya", "Nigeria", "Ethiopia", "Ghana"}

        agr_count = 0
        acc_count = 0

        for ms_name, (ms_obj, _) in ms_map.items():
            if ms_obj.status not in ("ACTIVE", "PENDING"):
                continue

            ms_short = MS_SHORT.get(ms_name)
            ms_ref = ms_obj.ms_id

            version_id = f"AGR-{ms_ref}-v1.0-2026"
            agr_version, agr_created = AgreementVersion.objects.get_or_create(
                version_id=version_id,
                defaults=dict(
                    member_state=ms_obj,
                    title=f"APPM Platform Agreement 2026 — {ms_name}",
                    document="agreements/APPM-Platform-Agreement-2026.pdf",
                    summary_notes="Initial platform agreement for APPM startup phase.",
                    effective_date="2026-01-01",
                    is_current=True,
                    status="PUBLISHED",
                    published_at="2026-01-01 00:00:00+00:00",
                    published_by=appm_cs_user,
                    created_by=appm_cs_user,
                ),
            )
            tag = "+" if agr_created else "="
            self.stdout.write(f"  {tag}  {agr_version.version_id}  [{agr_version.status}]  {ms_name}")
            if agr_created:
                agr_count += 1

            # Create acceptance for active MS that have accepted
            if ms_name in ACCEPTED_MS and ms_short:
                auth_user = User.objects.filter(username=f"{ms_short}_auth_01").first()
                if auth_user and not MSAgreementAcceptance.objects.filter(
                    member_state=ms_obj, agreement_version=agr_version
                ).exists():
                    MSAgreementAcceptance.objects.create(
                        member_state=ms_obj,
                        agreement_version=agr_version,
                        accepted_by=auth_user,
                        accepted_ip="127.0.0.1",
                        document_viewed=True,
                    )
                    acc_count += 1

        self.stdout.write(f"  {agr_count} agreement versions created, {acc_count} acceptance records created")

        # ── 8. Product Catalogue ─────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nProduct Catalogue"))
        appm_proc = User.objects.filter(groups__name="appm_procurement").first() or appm_cs_user

        CATEGORIES = [
            ("CAT-001", "Essential Medicines",    "Core essential medicines list products"),
            ("CAT-002", "Vaccines",               "Vaccines and immunisation products"),
            ("CAT-003", "Medical Devices",        "Diagnostic and medical devices"),
            ("CAT-004", "Health Commodities",     "Reproductive health and nutrition commodities"),
        ]
        cat_map = {}
        for code, name, desc in CATEGORIES:
            cat, _ = ProductCategory.objects.get_or_create(
                code=code, defaults=dict(name=name, description=desc)
            )
            cat_map[code] = cat
        self.stdout.write(f"  {len(CATEGORIES)} categories")

        PRODUCTS = [
            # (product_id, name, cat_code, therapeutic_area, formulation, pack_size, uom, who_pq)
            ("PROD-001", "Amoxicillin 500mg",          "CAT-001", "Anti-bacterials",    "Capsule 500mg",              "1000 capsules/bottle",  "Capsule",  "PREQUALIFIED"),
            ("PROD-002", "Artemether/Lumefantrine",    "CAT-001", "Anti-malarials",     "Tablet 20mg/120mg",          "24 tablets/blister",    "Tablet",   "PREQUALIFIED"),
            ("PROD-003", "Cotrimoxazole 480mg",        "CAT-001", "Anti-bacterials",    "Tablet 480mg",               "1000 tablets/bottle",   "Tablet",   "PREQUALIFIED"),
            ("PROD-004", "Metronidazole 500mg",        "CAT-001", "Anti-protozoals",    "Tablet 500mg",               "500 tablets/bottle",    "Tablet",   "PREQUALIFIED"),
            ("PROD-005", "Paracetamol 500mg",          "CAT-001", "Analgesics",         "Tablet 500mg",               "1000 tablets/bottle",   "Tablet",   "NOT_APPLICABLE"),
            ("PROD-006", "Oral Rehydration Salts",     "CAT-001", "Electrolytes",       "Sachet 20.5g",               "200 sachets/box",       "Sachet",   "PREQUALIFIED"),
            ("PROD-007", "Zinc Sulfate 20mg",          "CAT-001", "Micronutrients",     "Tablet 20mg (dispersible)",  "100 tablets/bottle",    "Tablet",   "PREQUALIFIED"),
            ("PROD-008", "Tenofovir/Lamivudine/DTG",   "CAT-001", "HIV/AIDS",           "Tablet 300/300/50mg",        "30 tablets/bottle",     "Tablet",   "PREQUALIFIED"),
            ("PROD-009", "Rifampicin/Isoniazid combo", "CAT-001", "Tuberculosis",       "Tablet 150/75mg",            "168 tablets/bottle",    "Tablet",   "PREQUALIFIED"),
            ("PROD-010", "Magnesium Sulfate 500mg/ml", "CAT-001", "Obstetrics",         "Injection 500mg/ml",         "10 ampoules/box",       "Ampoule",  "PREQUALIFIED"),
            ("PROD-011", "Pentavalent Vaccine (DPT-HepB-Hib)", "CAT-002", "Vaccines",  "Injection 0.5ml",            "10 doses/vial",         "Vial",     "PREQUALIFIED"),
            ("PROD-012", "Measles-Rubella Vaccine",   "CAT-002", "Vaccines",           "Lyophilised injection",      "10 doses/vial",         "Vial",     "PREQUALIFIED"),
            ("PROD-013", "Yellow Fever Vaccine",      "CAT-002", "Vaccines",           "Lyophilised injection",      "10 doses/vial",         "Vial",     "PREQUALIFIED"),
            ("PROD-014", "Meningococcal A Vaccine",   "CAT-002", "Vaccines",           "Lyophilised injection",      "10 doses/vial",         "Vial",     "PREQUALIFIED"),
            ("PROD-015", "HPV Vaccine (quadrivalent)","CAT-002", "Vaccines",           "Injection 0.5ml",            "10 doses/vial",         "Vial",     "PREQUALIFIED"),
            ("PROD-016", "Rapid Diagnostic Test — Malaria (RDT)", "CAT-003", "Diagnostics", "Cassette test kit",    "25 tests/kit",          "Kit",      "PREQUALIFIED"),
            ("PROD-017", "HIV Rapid Test (1st/2nd line)", "CAT-003", "Diagnostics",    "Cassette test kit",          "30 tests/kit",          "Kit",      "PREQUALIFIED"),
            ("PROD-018", "Blood Glucose Meter",       "CAT-003", "Diagnostics",        "Device + 50 strips",         "1 unit/box",            "Unit",     "NOT_APPLICABLE"),
            ("PROD-019", "Male Condoms",              "CAT-004", "Reproductive Health", "Latex condom",              "144 condoms/box",        "Piece",    "NOT_APPLICABLE"),
            ("PROD-020", "Injectable Contraceptive (DMPA-SC)", "CAT-004", "Reproductive Health", "Injection 104mg/0.65ml", "1 prefilled syringe", "Syringe", "PREQUALIFIED"),
            ("PROD-021", "Micronutrient Powder (MNP)", "CAT-004", "Nutrition",         "Sachet 1g",                  "30 sachets/box",        "Sachet",   "PREQUALIFIED"),
            ("PROD-022", "Ready-to-Use Therapeutic Food (RUTF)", "CAT-004", "Nutrition", "Paste sachet 92g",         "150 sachets/box",       "Sachet",   "PREQUALIFIED"),
        ]

        prod_count = 0
        for pid, name, cat_code, ta, form, pack, uom, who_pq in PRODUCTS:
            prod, created = Product.objects.get_or_create(
                product_id=pid,
                defaults=dict(
                    name=name,
                    category=cat_map[cat_code],
                    therapeutic_area=ta,
                    formulation=form,
                    pack_size=pack,
                    unit_of_measure=uom,
                    who_pq_status=who_pq,
                    status="ACTIVE",
                    published_at="2026-01-15 00:00:00+00:00",
                    published_by=appm_proc,
                    created_by=appm_proc,
                ),
            )
            if created:
                prod_count += 1
        self.stdout.write(f"  {prod_count} products created ({len(PRODUCTS)} total in catalogue)")


        # ── 9. Inquiries & Quotations ─────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nInquiries & Quotations"))
        from inquiries.models import Inquiry, InquiryLineItem
        from quotations.models import Quotation, QuotationLineItem
        from decimal import Decimal

        # Look up key users and data
        ke_ms   = ms_map.get("Kenya", (None,))[0]
        ng_ms   = ms_map.get("Nigeria", (None,))[0]
        ke_proc = User.objects.filter(username="ke_proc_01").first()
        ng_proc = User.objects.filter(username="ng_proc_01").first()
        appm_cs_user  = User.objects.filter(username="appm_cs_demo").first()
        appm_proc_user = User.objects.filter(username="appm_proc_demo").first()
        ke_auth = User.objects.filter(username="ke_auth_01").first()

        # Products to reference
        prod1 = Product.objects.filter(product_id="PROD-001").first()
        prod2 = Product.objects.filter(product_id="PROD-002").first()
        prod3 = Product.objects.filter(product_id="PROD-005").first()
        prod4 = Product.objects.filter(product_id="PROD-010").first()

        inq_count = 0
        quo_count = 0

        if ke_ms and ke_proc and prod1 and prod2:
            # INQ-1: Kenya — ACCEPTED, with an ISSUED quotation
            inq1, created = Inquiry.objects.get_or_create(
                inquiry_id="INQ-2026-0001",
                defaults=dict(
                    member_state=ke_ms,
                    submitted_by=ke_proc,
                    title="Q1 2026 Essential Medicines Replenishment — Kenya",
                    description="Annual replenishment for Q1 programme needs across 47 counties.",
                    expected_delivery_date=date(2026, 3, 31),
                    status="ACCEPTED",
                    submitted_at="2026-01-10 09:00:00+00:00",
                    reviewed_by=appm_cs_user,
                    reviewed_at="2026-01-12 14:00:00+00:00",
                    review_notes="Verified against Kenya 2026 programme plan.",
                ),
            )
            if created:
                InquiryLineItem.objects.create(
                    inquiry=inq1, product=prod1,
                    quantity_requested=500000, unit_of_measure="Tablet",
                )
                InquiryLineItem.objects.create(
                    inquiry=inq1, product=prod2,
                    quantity_requested=200000, unit_of_measure="Tablet",
                )
                inq_count += 1

            # QUO-1: Quotation for INQ-2026-0001 — ISSUED (awaiting MS response)
            if appm_proc_user and not Quotation.objects.filter(quotation_id="QUO-2026-0001").exists():
                quo1 = Quotation.objects.create(
                    quotation_id="QUO-2026-0001",
                    inquiry=inq1,
                    version=1,
                    prepared_by=appm_proc_user,
                    issued_by=appm_cs_user,
                    issued_at="2026-01-15 10:00:00+00:00",
                    valid_until=date(2026, 2, 15),
                    currency="USD",
                    incoterms="CIF",
                    notes="Prices based on Q1 2026 framework contract rates.",
                    status="ISSUED",
                )
                if prod1:
                    QuotationLineItem.objects.create(
                        quotation=quo1, product=prod1,
                        quantity=500000, unit_price=Decimal("0.0420"),
                        lead_time_days=45,
                    )
                if prod2:
                    QuotationLineItem.objects.create(
                        quotation=quo1, product=prod2,
                        quantity=200000, unit_price=Decimal("0.1850"),
                        lead_time_days=60,
                    )
                quo1.recompute_total()
                quo_count += 1

            # INQ-2: Kenya — SUBMITTED (pending APPM review)
            inq2, created = Inquiry.objects.get_or_create(
                inquiry_id="INQ-2026-0002",
                defaults=dict(
                    member_state=ke_ms,
                    submitted_by=ke_proc,
                    title="Malaria Rapid Diagnostic Test Kits — Q2 2026",
                    description="RDT kits for malaria programme — Q2 2026 cycle.",
                    expected_delivery_date=date(2026, 6, 30),
                    status="SUBMITTED",
                    submitted_at="2026-01-20 08:30:00+00:00",
                ),
            )
            if created and prod3:
                InquiryLineItem.objects.create(
                    inquiry=inq2, product=prod3,
                    quantity_requested=150000, unit_of_measure="Test",
                )
                inq_count += 1

        if ng_ms and ng_proc and prod4:
            # INQ-3: Nigeria — DRAFT
            inq3, created = Inquiry.objects.get_or_create(
                inquiry_id="INQ-2026-0003",
                defaults=dict(
                    member_state=ng_ms,
                    submitted_by=ng_proc,
                    title="ARV Drug Procurement — Nigeria H1 2026",
                    description="HIV/AIDS ARV programme replenishment for H1 2026.",
                    expected_delivery_date=date(2026, 5, 31),
                    status="DRAFT",
                ),
            )
            if created and prod4:
                InquiryLineItem.objects.create(
                    inquiry=inq3, product=prod4,
                    quantity_requested=1000000, unit_of_measure="Tablet",
                )
                inq_count += 1

        self.stdout.write(f"  {inq_count} inquiries created, {quo_count} quotations created")

        # ── 10. Orders & Shipments ────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nOrders & Shipments"))
        from orders.models import Order, OrderLineItem
        from shipments.models import Shipment, ShipmentLineItem

        ord_count, shp_count = 0, 0

        # Demo Order: Kenya — from QUO-2026-0001 (ACCEPTED) — status CONFIRMED
        try:
            quo1 = Quotation.objects.get(quotation_id="QUO-2026-0001")
            ke_ms = quo1.inquiry.member_state
            appm_cs = User.objects.filter(username="appm_cs_demo").first()

            order1, created = Order.objects.get_or_create(
                order_id="ORD-2026-0001",
                defaults=dict(
                    quotation=quo1,
                    member_state=ke_ms,
                    expected_delivery_date=date(2026, 5, 30),
                    delivery_address="Kenya Medical Supplies Authority (KEMSA)\nLangata Road, Nairobi, Kenya",
                    confirmed_by=appm_cs,
                    confirmed_at="2026-02-10 10:00:00+00:00",
                    notes="Demo order for Kenya — Cotrimoxazole and Amoxicillin.",
                    created_by=appm_cs,
                    status="CONFIRMED",
                ),
            )
            if created:
                # Seed line items from quotation lines
                for qline in quo1.line_items.all():
                    OrderLineItem.objects.create(
                        order=order1,
                        quotation_line=qline,
                        product=qline.product,
                        quantity_ordered=qline.quantity,
                        unit_of_measure=qline.unit_of_measure,
                        unit_price=qline.unit_price,
                    )
                ord_count += 1

            # Demo Shipment: SHP-2026-0001 — IN_TRANSIT for ORD-2026-0001
            shp1, created = Shipment.objects.get_or_create(
                shipment_id="SHP-2026-0001",
                defaults=dict(
                    order=order1,
                    member_state=ke_ms,
                    carrier="DHL Global Forwarding",
                    tracking_reference="1234567890",
                    origin_country="India",
                    destination_port="Port of Mombasa, Kenya",
                    incoterms="CIF",
                    scheduled_dispatch_date=date(2026, 3, 1),
                    actual_dispatch_date=date(2026, 3, 3),
                    estimated_arrival=date(2026, 4, 20),
                    notes="Demo shipment — Cotrimoxazole batch A1 and Amoxicillin batch B2.",
                    created_by=appm_cs,
                    status="IN_TRANSIT",
                ),
            )
            if created:
                order1_lines = list(order1.line_items.all())
                if order1_lines:
                    ShipmentLineItem.objects.create(
                        shipment=shp1,
                        order_line=order1_lines[0],
                        product=order1_lines[0].product,
                        quantity_shipped=order1_lines[0].quantity_ordered,
                        batch_number="BATCH-COT-A1",
                        expiry_date=date(2028, 12, 31),
                    )
                if len(order1_lines) > 1:
                    ShipmentLineItem.objects.create(
                        shipment=shp1,
                        order_line=order1_lines[1],
                        product=order1_lines[1].product,
                        quantity_shipped=order1_lines[1].quantity_ordered,
                        batch_number="BATCH-AMX-B2",
                        expiry_date=date(2028, 6, 30),
                    )
                shp_count += 1

        except Quotation.DoesNotExist:
            self.stdout.write("  QUO-2026-0001 not found — skipping orders/shipments")

        self.stdout.write(f"  {ord_count} orders created, {shp_count} shipments created")

        # ── 11. Receipts, Inspections & Complaints ────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nReceipts, Inspections & Complaints"))
        from receipts.models import (
            ReceiptNote, ReceiptLineItem,
            InspectionReport, InspectionLineItem,
        )
        from complaints.models import Complaint, CaseNote

        rct_count, ins_count, cmp_count = 0, 0, 0

        try:
            shp1 = Shipment.objects.get(shipment_id="SHP-2026-0001")
            ke_ms = shp1.member_state
            ke_consignee = User.objects.filter(username="ke_consignee_01").first()
            ke_qa = User.objects.filter(username="ke_qa_01").first()
            appm_cs = User.objects.filter(username="appm_cs_demo").first()

            # Demo ReceiptNote — ACKNOWLEDGED
            rct1, created = ReceiptNote.objects.get_or_create(
                receipt_id="RCT-2026-0001",
                defaults=dict(
                    shipment=shp1,
                    member_state=ke_ms,
                    receipt_date=date(2026, 4, 16),
                    received_by=ke_consignee,
                    condition_notes="Goods received in good condition. Outer packaging intact.",
                    created_by=ke_consignee,
                    status="ACKNOWLEDGED",
                ),
            )
            if created:
                shp_lines = list(shp1.line_items.all())
                for sl in shp_lines:
                    ReceiptLineItem.objects.create(
                        receipt_note=rct1,
                        shipment_line=sl,
                        product=sl.product,
                        quantity_received=sl.quantity_shipped,
                        batch_number=sl.batch_number,
                        condition="GOOD",
                    )
                rct_count += 1

            # Demo InspectionReport — PASSED
            ins1, created = InspectionReport.objects.get_or_create(
                inspection_id="INS-2026-0001",
                defaults=dict(
                    receipt_note=rct1,
                    member_state=ke_ms,
                    inspection_date=date(2026, 4, 18),
                    inspector=ke_qa,
                    overall_result="PASS",
                    created_by=ke_qa,
                    reviewed_by=appm_cs,
                    status="PASSED",
                ),
            )
            if created:
                rct_lines = list(rct1.line_items.all())
                for rl in rct_lines:
                    InspectionLineItem.objects.create(
                        inspection_report=ins1,
                        receipt_line=rl,
                        product=rl.product,
                        batch_number=rl.batch_number,
                        quantity_inspected=rl.quantity_received,
                        result="PASS",
                    )
                ins_count += 1

            # Demo Complaint — OPEN (quality issue on second shipment line)
            order1 = Order.objects.get(order_id="ORD-2026-0001")
            cmp1, created = Complaint.objects.get_or_create(
                complaint_id="CMP-2026-0001",
                defaults=dict(
                    order=order1,
                    member_state=ke_ms,
                    complaint_type="QUALITY",
                    priority="MEDIUM",
                    title="Near-expiry product detected in Amoxicillin batch",
                    description=(
                        "Batch BATCH-AMX-B2 shows expiry date of June 2028 which is "
                        "within 24 months of delivery. Per programme policy, minimum "
                        "remaining shelf life must be 36 months at time of delivery."
                    ),
                    submitted_by=ke_qa,
                    status="OPEN",
                ),
            )
            if created:
                CaseNote.objects.create(
                    complaint=cmp1,
                    author=ke_qa,
                    note="Complaint raised based on inspection report INS-2026-0001.",
                    is_internal=False,
                )
                cmp_count += 1

        except (Shipment.DoesNotExist, Order.DoesNotExist):
            self.stdout.write("  SHP/ORD-2026-0001 not found — skipping receipts/complaints")

        self.stdout.write(
            f"  {rct_count} receipts, {ins_count} inspections, {cmp_count} complaints created"
        )

        # ── 12. Funding Sources & Allocations (M04) + UserInvites (M14) ──
        self.stdout.write(self.style.MIGRATE_LABEL("\nFunding & User Invites (Sprint 6)"))
        from funding.models import FundingSource, FundingAllocation
        from members.models import UserInvite

        fnd_count = 0
        alloc_count = 0
        invite_count = 0

        # FundingSource: WHO Grant
        appm_finance = User.objects.filter(username="appm_finance_demo").first()
        if appm_finance is None:
            appm_finance = User.objects.filter(is_appm_staff=True).first()

        if appm_finance:
            fnd1, created = FundingSource.objects.get_or_create(
                fund_id="FND-2026-0001",
                defaults=dict(
                    name="WHO Grant 2026 — East Africa",
                    donor="World Health Organization",
                    fund_type=FundingSource.FundType.GRANT,
                    currency="USD",
                    total_amount=Decimal("2000000.00"),
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 12, 31),
                    notes="WHO annual grant for essential medicines procurement — East Africa region.",
                    created_by=appm_finance,
                    status=FundingSource.Status.ACTIVE,
                ),
            )
            if created:
                fnd_count += 1

            # Allocation against ORD-2026-0001
            try:
                order1 = Order.objects.get(order_id="ORD-2026-0001")
                alloc1, created = FundingAllocation.objects.get_or_create(
                    funding_source=fnd1,
                    order=order1,
                    defaults=dict(
                        committed_amount=Decimal("250000.00"),
                        allocation_date=date(2026, 2, 10),
                        notes="Initial allocation for Kenya essential medicines order.",
                        allocated_by=appm_finance,
                    ),
                )
                if created:
                    alloc_count += 1
            except Order.DoesNotExist:
                self.stdout.write("  ORD-2026-0001 not found — skipping allocation")

        # UserInvite for ke_proc_01
        ke_proc = User.objects.filter(username="ke_proc_01").first()
        appm_admin_u = User.objects.filter(username="appm_admin_demo").first()
        if ke_proc and appm_admin_u:
            if not UserInvite.objects.filter(user=ke_proc).exists():
                UserInvite.objects.create(
                    user=ke_proc,
                    email=ke_proc.email or "ke_proc_01@ke.example.com",
                    created_by=appm_admin_u,
                )
                invite_count += 1

        self.stdout.write(
            f"  {fnd_count} funding sources, {alloc_count} allocations, "
            f"{invite_count} invites created"
        )

        # ── 13. Procurement Planning (M15) + WorkflowTasks ───────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nProcurement Planning & Workflow (Sprint 7)"))
        from planning.models import PlanningCycle, ProcurementPlan, ProcurementPlanItem
        from workflow.models import WorkflowTask

        plan_count = 0
        task_count = 0

        appm_cs = User.objects.filter(username="appm_cs_demo").first()
        ke_ms   = MemberState.objects.filter(name__icontains="Kenya").first()
        ke_proc = User.objects.filter(username="ke_proc_01").first()

        if appm_cs and ke_ms:
            # Planning cycle
            cyc, _ = PlanningCycle.objects.get_or_create(
                cycle_id="CYC-2026-0001",
                defaults=dict(
                    name="Annual Procurement Cycle 2026",
                    cycle_type=PlanningCycle.CycleType.ANNUAL,
                    year=2026,
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 12, 31),
                    submission_deadline=date(2026, 3, 31),
                    created_by=appm_cs,
                ),
            )

            # Demo procurement plan for Kenya — SUBMITTED status
            if not ProcurementPlan.objects.filter(
                member_state=ke_ms, cycle=cyc
            ).exists() and ke_proc:
                plan = ProcurementPlan.objects.create(
                    member_state=ke_ms,
                    cycle=cyc,
                    title="Kenya Essential Medicines Procurement Plan 2026",
                    description=(
                        "Annual procurement plan for essential medicines "
                        "covering vaccines, antibiotics, and ARVs."
                    ),
                    total_budget=Decimal("1200000.00"),
                    created_by=ke_proc,
                )
                # Add items (use first two products)
                products = list(Product.objects.filter(
                    status=Product.Status.ACTIVE)[:2])
                for i, prod in enumerate(products):
                    ProcurementPlanItem.objects.create(
                        plan=plan,
                        product=prod,
                        estimated_quantity=5000 * (i + 1),
                        estimated_budget=Decimal("100000.00") * (i + 1),
                        priority=ProcurementPlanItem.Priority.HIGH,
                        expected_delivery_date=date(2026, 6, 30),
                    )
                plan.submit()
                plan.save()
                plan_count += 1

                # WorkflowTask: APPM CS must approve the plan
                if appm_cs:
                    WorkflowTask.objects.create(
                        entity_type="ProcurementPlan",
                        entity_id=plan.plan_id,
                        entity_ref=plan.title,
                        task_type=WorkflowTask.TaskType.APPROVE,
                        title=f"Review and approve {plan.plan_id}",
                        description=(
                            f"Kenya submitted their 2026 procurement plan. "
                            f"Please review and approve or reject."
                        ),
                        priority=WorkflowTask.Priority.HIGH,
                        assignee=appm_cs,
                        due_date=date(2026, 4, 15),
                        created_by=ke_proc,
                    )
                    task_count += 1

        self.stdout.write(
            f"  {plan_count} procurement plan(s), {task_count} workflow task(s) created"
        )

        # ── 14. Reporting KPIs + Report Definitions (M17) ────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nReporting & KPIs (Sprint 8)"))
        from reporting.models import KPIDefinition, ReportDefinition

        KPI_CATALOG = [
            # Order & Fulfilment
            ("order_fulfilment_rate", "Order Fulfilment Rate",
             "ORDER", "PERCENT", "95.00", True,
             "Orders delivered / orders confirmed × 100."),
            ("inquiry_to_order_conversion_rate", "Inquiry-to-Order Conversion Rate",
             "ORDER", "PERCENT", "70.00", True,
             "Orders created / inquiries submitted × 100."),
            ("order_to_delivery_cycle_time", "Order-to-Delivery Cycle Time",
             "ORDER", "DAYS", "90.00", False,
             "Average days from order created to shipment arrived."),
            # Quality & Inspection
            ("inspection_pass_rate", "Inspection Pass Rate",
             "QUALITY", "PERCENT", "90.00", True,
             "PASSED inspections / total completed inspections × 100."),
            ("complaint_resolution_rate", "Complaint Resolution Rate",
             "QUALITY", "PERCENT", "80.00", True,
             "CLOSED complaints / total complaints × 100."),
            ("complaint_resolution_time", "Complaint Resolution Time",
             "QUALITY", "DAYS", "30.00", False,
             "Average days from complaint created to CLOSED."),
            # Shipment & Logistics
            ("shipment_on_time_rate", "Shipment On-Time Rate",
             "SHIPMENT", "PERCENT", "85.00", True,
             "Shipments arrived on or before expected date / total arrived × 100."),
            ("shipment_delay_rate", "Shipment Delay Rate",
             "SHIPMENT", "PERCENT", "10.00", False,
             "DELAYED shipments / total active shipments × 100."),
            ("average_transit_time", "Average Transit Time",
             "SHIPMENT", "DAYS", "21.00", False,
             "Average days from dispatched to arrived."),
            # Funding & Planning
            ("funding_utilisation_rate", "Funding Utilisation Rate",
             "FUNDING", "PERCENT", "60.00", True,
             "Committed / total amount of active funding sources × 100."),
            ("plan_to_inquiry_conversion_rate", "Plan-to-Inquiry Conversion Rate",
             "FUNDING", "PERCENT", "75.00", True,
             "Converted plan items / total plan items × 100."),
        ]

        kpi_count = 0
        for formula_key, name, cat, unit, target, higher_better, desc in KPI_CATALOG:
            _, created = KPIDefinition.objects.get_or_create(
                formula_key=formula_key,
                defaults=dict(
                    name=name, category=cat, unit=unit,
                    target_value=Decimal(target),
                    is_higher_better=higher_better,
                    description=desc,
                ),
            )
            if created:
                kpi_count += 1

        REPORT_CATALOG = [
            ("kpi_summary",     "KPI Summary Report",        "KPI_SUMMARY"),
            ("order_pipeline",  "Order Pipeline Report",     "ORDER_PIPELINE"),
            ("complaint_log",   "Complaint Log Report",      "COMPLAINT_LOG"),
            ("shipment_status", "Shipment Status Report",    "SHIPMENT_STATUS"),
            ("funding_status",  "Funding Status Report",     "FUNDING_STATUS"),
            ("plan_progress",   "Plan Progress Report",      "PLAN_PROGRESS"),
            ("inspection_log",  "Inspection Log Report",     "INSPECTION_LOG"),
        ]

        rpt_count = 0
        appm_cs = User.objects.filter(username="appm_cs_demo").first()
        for key, name, rtype in REPORT_CATALOG:
            _, created = ReportDefinition.objects.get_or_create(
                report_key=key,
                defaults=dict(name=name, report_type=rtype,
                              created_by=appm_cs),
            )
            if created:
                rpt_count += 1

        self.stdout.write(
            f"  {kpi_count} KPI definitions, {rpt_count} report definitions created"
        )

        # ── 15. Documents (M16) ───────────────────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nDocument Management (Sprint 9)"))
        from documents.models import Document, DocumentVersion, DocType, DocStatus

        ke_ms   = ms_map.get("Kenya", (None,))[0]
        ng_ms   = ms_map.get("Nigeria", (None,))[0]
        ke_proc = User.objects.filter(username="ke_proc_01").first()
        appm_cs = User.objects.filter(username="appm_cs_demo").first() \
                  or User.objects.filter(is_appm_staff=True).first()

        doc_count = 0
        ver_count = 0

        DEMO_DOCS = [
            {
                "title": "Kenya Q1 2026 Procurement Plan",
                "doc_type": DocType.PLAN,
                "member_state": ke_ms,
                "uploaded_by": ke_proc,
                "file_reference": "blobs/ke/plan_q1_2026.pdf",
                "file_name": "plan_q1_2026.pdf",
                "file_size_bytes": 512000,
                "mime_type": "application/pdf",
                "entity_type": "planning.ProcurementPlan",
                "entity_ref": "PLN-2026-0001",
                "do_submit": True,
                "do_verify": True,
                "is_confidential": False,
            },
            {
                "title": "Kenya-WHO Funding Letter 2026",
                "doc_type": DocType.FUNDING_LETTER,
                "member_state": ke_ms,
                "uploaded_by": ke_proc,
                "file_reference": "blobs/ke/funding_letter_who_2026.pdf",
                "file_name": "funding_letter_who_2026.pdf",
                "file_size_bytes": 204800,
                "mime_type": "application/pdf",
                "entity_type": "funding.FundingSource",
                "entity_ref": "FND-2026-0001",
                "do_submit": True,
                "do_verify": False,
                "is_confidential": False,
            },
            {
                "title": "Kenya Purchase Order ORD-2026-0001",
                "doc_type": DocType.PURCHASE_ORDER,
                "member_state": ke_ms,
                "uploaded_by": ke_proc,
                "file_reference": "blobs/ke/po_ord_2026_0001.pdf",
                "file_name": "po_ord_2026_0001.pdf",
                "file_size_bytes": 307200,
                "mime_type": "application/pdf",
                "entity_type": "orders.Order",
                "entity_ref": "ORD-2026-0001",
                "do_submit": True,
                "do_verify": True,
                "is_confidential": False,
            },
            {
                "title": "Kenya Inspection Certificate — INS-2026-0001",
                "doc_type": DocType.INSPECTION_CERT,
                "member_state": ke_ms,
                "uploaded_by": ke_proc,
                "file_reference": "blobs/ke/insp_cert_ins_2026_0001.pdf",
                "file_name": "insp_cert_ins_2026_0001.pdf",
                "file_size_bytes": 153600,
                "mime_type": "application/pdf",
                "entity_type": "receipts.InspectionReport",
                "entity_ref": "INS-2026-0001",
                "do_submit": False,
                "do_verify": False,
                "is_confidential": False,
            },
            {
                "title": "APPM Internal Audit Trail Q1 2026",
                "doc_type": DocType.OTHER,
                "member_state": None,
                "uploaded_by": appm_cs,
                "file_reference": "blobs/appm/audit_trail_q1_2026.xlsx",
                "file_name": "audit_trail_q1_2026.xlsx",
                "file_size_bytes": 819200,
                "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "entity_type": "",
                "entity_ref": "",
                "do_submit": False,
                "do_verify": False,
                "is_confidential": True,  # APPM-only
            },
        ]

        for spec in DEMO_DOCS:
            if spec["member_state"] is None and not spec.get("entity_type") == "":
                pass  # APPM-level doc, no MS scoping needed

            doc, created = Document.objects.get_or_create(
                title=spec["title"],
                defaults={
                    "doc_type":        spec["doc_type"],
                    "member_state":    spec.get("member_state"),
                    "uploaded_by":     spec.get("uploaded_by"),
                    "file_reference":  spec["file_reference"],
                    "file_name":       spec["file_name"],
                    "file_size_bytes": spec.get("file_size_bytes"),
                    "mime_type":       spec.get("mime_type", ""),
                    "entity_type":     spec.get("entity_type", ""),
                    "entity_ref":      spec.get("entity_ref", ""),
                    "is_confidential": spec.get("is_confidential", False),
                },
            )
            if created:
                doc_count += 1
                # Add v1 version record
                if doc.file_reference:
                    DocumentVersion.objects.create(
                        document=doc,
                        version_number=1,
                        file_reference=doc.file_reference,
                        file_name=doc.file_name,
                        file_size_bytes=doc.file_size_bytes,
                        mime_type=doc.mime_type,
                        uploaded_by=doc.uploaded_by,
                        notes="Initial upload (seed_demo)",
                    )
                    ver_count += 1

                # Apply FSM transitions
                if spec.get("do_submit"):
                    doc = Document.objects.get(pk=doc.pk)
                    doc.submit()
                    doc.save()
                if spec.get("do_verify"):
                    doc = Document.objects.get(pk=doc.pk)
                    doc.verify()
                    doc.save()

        self.stdout.write(
            f"  {doc_count} documents created, {ver_count} version records"
        )

        # ── 16. REST API tokens (Sprint 10) ──────────────────────
        self.stdout.write(self.style.MIGRATE_LABEL("\nREST API tokens (Sprint 10)"))
        from rest_framework.authtoken.models import Token
        token_count = 0
        for u in User.objects.all():
            _, created = Token.objects.get_or_create(user=u)
            if created:
                token_count += 1
        self.stdout.write(f"  {token_count} API tokens created (1 per user)")

        # ── Summary ───────────────────────────────────────────────
        from members.models import MemberState, User
        self.stdout.write("\n" + "─" * 50)
        self.stdout.write(self.style.SUCCESS(
            f"  Demo data ready!\n"
            f"  Member States   : {MemberState.objects.count()}\n"
            f"  Users           : {User.objects.count()}\n"
            f"  FX Rates        : {FXRate.objects.count()}\n"
            f"  Notifications   : {Notification.objects.count()}\n"
            f"  Audit entries   : {AuditLog.objects.count()}\n"
            f"  Agreement vers  : {AgreementVersion.objects.count()}\n"
            f"  Products        : {Product.objects.count()}\n"
            f"  Inquiries       : {Inquiry.objects.count()}\n"
            f"  Quotations      : {Quotation.objects.count()}\n"
            f"  Orders          : {Order.objects.count()}\n"
            f"  Shipments       : {Shipment.objects.count()}\n"
            f"  Receipt Notes   : {ReceiptNote.objects.count()}\n"
            f"  Inspections     : {InspectionReport.objects.count()}\n"
            f"  Complaints      : {Complaint.objects.count()}\n"
            f"  Funding Sources : {FundingSource.objects.count()}\n"
            f"  Allocations     : {FundingAllocation.objects.count()}\n"
            f"  User Invites    : {UserInvite.objects.count()}\n"
            f"  Proc. Plans     : {ProcurementPlan.objects.count()}\n"
            f"  Workflow Tasks  : {WorkflowTask.objects.count()}\n"
            f"  KPI Definitions : {KPIDefinition.objects.count()}\n"
            f"  Report Defs     : {ReportDefinition.objects.count()}\n"
            f"  Documents       : {Document.objects.count()}\n"
            f"  Doc Versions    : {DocumentVersion.objects.count()}\n"
            f"\n  Password for all demo accounts: {DEMO_PASS}\n"
        ))
        self.stdout.write(self.style.MIGRATE_LABEL(
            "  APPM Back-Office : http://localhost:8000/admin/\n"
            "  MS Portal        : http://localhost:8000/portal/\n"
            "  Login as APPM    : appm_cs_demo / appm_admin_demo / etc.\n"
            "  Login as MS-KE   : ke_proc_01 / ke_admin_01 / etc.\n"
        ))
