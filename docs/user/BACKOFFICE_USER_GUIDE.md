# APPM Back-Office Guide

**Audience:** APPM staff (all 6 APPM roles)
**URL:** http://your-appm-instance/admin/

---

## 1. Access

APPM-R06 (Administrator) creates your back-office account and assigns your role group. You receive an invite email with a password-set link (valid 72 hours). 2FA (TOTP) is required for all APPM staff — set it up on first login.

---

## 2. Role Reference

### APPM-R01 — Client Services Officer
Central operational role. Primary contact for all Member States.

**Responsibilities:**
- Create and maintain Member State profiles (MS-ID auto-assigned)
- Receive and process MS inquiries (acknowledge, review, request cost estimate from R02)
- Draft and issue quotations (requires R05 approval before issuance)
- Manage order records and track vendor PO references
- Handle complaints and document responses
- Upload and manage documents (MoU templates, CoA, product specs)
- Send portal invite emails to new MS users

**Key workflow:** Inquiry received → Acknowledge → Route to R02 for costing → Draft quotation → R05 approves → Issue to MS → MS accepts (R06) → Supply order auto-created.

### APPM-R02 — Procurement Officer
Manages the supply side of orders and shipments.

**Responsibilities:**
- Prepare cost estimates for inquiries (fed into quotation by R01)
- Update order status (PO Placed, Supplier Confirmed, In Production, etc.)
- Log vendor PO reference numbers and supplier confirmations
- Create and update shipment records (carrier, AWB/BoL, ETA, milestones)
- Log shipment delays and reason codes
- View funding accounts (read-only)

**SoD constraint:** Cannot be the same person as R05. R02 prepares cost estimates; R05 approves the resulting quotation.

### APPM-R03 — Finance Officer
Controls all funding-related data.

**Responsibilities:**
- Create and manage MS funding accounts (base currency, credit limit)
- Post funding entries (credits, drawdowns, reversals)
- Maintain FX rate table — enter current exchange rates with effective dates
- Monitor funding balances; trigger low-balance alerts
- View procurement records (read-only)

**FX rate maintenance:** Rates must be current before any quotation is issued. Enter rates as: `1 [from_currency] = [rate] [to_currency]`. History is retained — never delete old rates.

### APPM-R04 — QA Officer
Oversees quality assurance across the supply chain.

**Responsibilities:**
- Review all MS inspection reports submitted by R04 (MS)
- Raise non-conformances for failed or partial-pass inspections
- Manage product QA status in the catalogue
- Upload and manage Certificates of Analysis (CoA) and product specifications
- Coordinate with R02 on vendor remediation for non-conformances

### APPM-R05 — Senior Officer
Approval authority for financial commitments.

**Responsibilities:**
- Review and approve quotations before issuance to MS (mandatory)
- Review escalated complaints and make resolution decisions
- Monitor pipeline dashboards across all MS
- Cannot edit procurement records directly (oversight role)

**Approval workflow:** R01 submits quotation for approval → R05 reviews cost estimate vs. benchmark prices → Approves or returns with comments → R01 issues to MS.

### APPM-R06 — Administrator
System administration — no procurement record access (SoD).

**Responsibilities:**
- Create and manage all user accounts (APPM and MS)
- Assign and modify role groups
- Send login invite emails
- Manage notification rules (which events trigger which notifications)
- Run quarterly access reviews
- Configure SLA thresholds
- View audit log (read-only, immutable)
- Cannot create/edit/view procurement records (inquiries, quotations, orders, etc.)

---

## 3. Common Back-Office Tasks

### Creating a new Member State
1. Admin → Members → Member States → Add Member State
2. Fill in: name, country, region, base currency (default USD), primary contact
3. Save — MS-ID is auto-assigned (MS-001, MS-002, etc.)
4. Add delivery addresses via the inline form
5. Set status to Active once T&Cs are signed (Sprint 2+)

### Creating a new user account
1. Admin → Members → Users → Add User
2. Set username (suggest: `[ms_code]_[role]_[seq]`, e.g. `ke_proc_02`)
3. Set temporary password (user will be prompted to change)
4. On the next screen, assign: Member State, Role Group, first/last name, email
5. Tick "Must change password"
6. Save → use **Actions → Send login invite email** to dispatch the invite

### Issuing a quotation (summary)
1. Confirm FX rates are current (R03 must update if stale)
2. Check MS funding account has sufficient balance — system fund-gate will block if not
3. Draft quotation lines (product, quantity, unit price in quoted currency, delivery date)
4. Submit for R05 internal approval
5. Once approved: Actions → Issue — system generates PDF and emails MS
6. Set quotation validity date (default: 30 days)

### Posting an audit log entry
The audit log is written automatically by the system for all workflow events. You cannot manually add entries. To find a specific record: Admin → Notifications → Audit Log → filter by entity type or reference.

---

## 4. Audit Log

The audit log is **immutable and append-only**. No entry can be updated or deleted — this is enforced at the model level. Every workflow transition, data change, login event, and document upload is recorded automatically.

Fields captured per entry:
- Timestamp (UTC), Event type, Entity type + reference, User, IP address, Old/new values, Notes

Use the audit log to: answer MS queries about transaction history, investigate disputes, support compliance reviews, and prepare evidence for audits.
