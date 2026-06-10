# APPM Member-State Portal — User Guide

**Audience:** MS Portal users (all 7 MS roles)
**URL:** http://your-appm-instance/portal/

---

## 1. Getting Access

Your account is created by the APPM Client Services Officer (APPM-R01). You will receive an email with a link to set your password. The link is valid for **72 hours**. If it expires, contact your MS Administrator or APPM Client Services.

**First login checklist:**
1. Click the set-password link in your email
2. Choose a password (minimum 12 characters)
3. Log in at `/portal/login/`
4. Confirm your contact details with your MS Administrator

---

## 2. Navigation

After login you land on the portal home page. The left sidebar lists the modules your role can access. Only modules relevant to your role are shown.

### What each role can access

| Module | R01 Procurement | R02 Finance | R03 Consignee | R04 QA | R05 IT | R06 Authoriser | R07 Admin |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| MS Profile | View | — | — | — | View | — | Edit contacts |
| Product Catalogue | Browse | — | — | View docs | — | — | — |
| Inquiries | Create/Track | — | — | — | — | — | — |
| Quotations | View | — | — | — | — | **Accept** | — |
| Funding | — | **View** | — | — | — | — | — |
| Orders | View | — | View | — | — | Approve amend. | — |
| Shipments | View | — | **View docs** | — | — | — | — |
| Goods Receipt | — | — | **Create** | — | — | — | — |
| Inspection | — | — | — | **Create** | — | — | — |
| Complaints | Create/Track | — | — | — | — | — | — |
| Documents | View | — | View | View | — | — | — |
| Notifications | View | View | View | View | View | View | View |
| Users | — | — | — | — | — | — | **Manage** |

---

## 3. Role Descriptions

### R01 — Procurement Officer
Primary point of contact for all procurement activities.

**Daily tasks:**
- Browse the product catalogue to find medicines and health supplies
- Submit procurement inquiries with quantities and required delivery dates
- Track inquiry status (Submitted → Acknowledged → Under Review → Quotation Issued)
- Review issued quotations and pass to the Authorising Officer for acceptance
- Monitor order status and shipment tracking
- Submit complaints for delivery issues or non-conformances

**Important:** You cannot accept a quotation yourself. This must be done by R06 (Authorising Officer). Notify R06 when a quotation is issued.

### R02 — Finance Officer
Read-only visibility into the MS funding position.

**Daily tasks:**
- View the funding account balance (available, committed, drawn)
- Monitor low-balance alerts in the notification inbox
- Provide balance confirmations to the Authorising Officer before quotation acceptance

**Note:** Funding entries are posted by APPM Finance (APPM-R03). You cannot edit balances.

### R03 — Consignee / Warehouse Officer
Responsible for receiving and confirming delivery of goods.

**At delivery:**
1. Go to Shipments → find your shipment by order reference
2. Download the packing list and Bill of Lading from the shipment record
3. Inspect goods against the packing list
4. Go to Goods Receipt → Add → complete the receipt form
5. Record any discrepancies (short delivery, damaged goods, wrong product)
6. Upload the signed GRN (Goods Received Note)
7. Submit — this triggers an inspection task for R04

### R04 — Inspection / QA Focal Point
Responsible for quality verification of received goods.

**After receipt confirmation:**
1. Go to Inspection Reports — a task is auto-created when R03 confirms receipt
2. Open the inspection task and review:
   - Product against CoA (Certificate of Analysis) in Documents
   - Physical condition against the discrepancy record
3. Complete the inspection checklist
4. Set result: Pass / Pass with Observations / Fail
5. Upload the signed inspection report
6. Submit — APPM QA (APPM-R04) reviews the result

**If you select Fail:** A non-conformance is flagged to APPM for resolution. Document all findings clearly.

### R05 — IT Coordinator
View-only role for profile and system oversight.

**Tasks:**
- Verify MS profile contact information is up to date
- Coordinate with MS Administrator (R07) on user access issues
- Report technical problems with the portal to APPM

### R06 — Senior Authorising Officer
Approves financial commitments on behalf of the Member State.

**Quotation acceptance (critical workflow):**
1. Receive notification that a quotation has been issued
2. Go to Quotations → review the quotation (products, quantities, prices, delivery dates)
3. Confirm funding availability with R02
4. Download the quotation PDF
5. Obtain internal MS authorisation (outside the system)
6. In the portal: click **Accept** → tick "I confirm acceptance" → Submit
7. The system records your acceptance with timestamp and IP address

**This action commits the MS funding. Only accept if you have confirmed funding availability.**

**Order amendments/cancellations:** R01 submits the request; you approve it before it goes to APPM.

### R07 — MS Administrator
Manages portal user accounts for your Member State only.

**User management tasks:**
- Go to Members → Users → see your MS's user list only
- **Activate/Deactivate:** click a user → tick/untick "Active" → Save
- **Change role:** click a user → update Groups → Save (e.g. move someone from R01 to R06)
- **Update profile:** name, email, phone, preferred language
- **Cannot create new users** — new accounts must be requested from APPM Client Services (APPM-R01)

**Access review:** APPM runs a quarterly access review. You will receive a notification to confirm that all active users in your MS still require their current access level.

---

## 4. Notifications

All workflow events generate notifications in your inbox. Check notifications at:
**Portal home → Notifications → Notification**

| Notification type | Means you should... |
|---|---|
| Inquiry Acknowledged | No action needed — APPM is reviewing |
| Quotation Issued | Notify R06 to review and accept |
| Quotation Expiry Warning | Urgently remind R06 to accept before deadline |
| Order Status Update | No action — for information only |
| Shipment Dispatched | Notify R03 of ETA and share documents |
| Shipment Delay | Inform internal stakeholders of revised ETA |
| New T&Cs Available | R06 must accept updated agreement before new inquiries |
| Complaint Update | Review proposed resolution and confirm |
| Funding Low Balance | Notify R02 and inform APPM Finance |

---

## 5. Session and Security

- Sessions expire after **30 minutes** of inactivity. Save any work before stepping away.
- After 5 failed login attempts your account is locked for 1 hour. Contact your MS Administrator or APPM if locked.
- Never share your password. Each user must have their own account.
- If you suspect your account has been compromised, contact your MS Administrator immediately to deactivate it.
