"""
APPM MS Portal — Demo Recording Script
=======================================
Records a headed Playwright session demonstrating the full workflow:
  1. APPM publishes a new agreement  →  Kenya MS agreement_status → PENDING
  2. ke_auth_01  — login, view + accept the agreement
  3. ke_auth_01  — accept the pending quotation (QUO-2026-0001)
  4. ke_proc_01  — login, browse dashboard, inquiries, order, shipment
  5. ke_consign_01 — login, submit the receipt note (RCT-2026-0001)

Prerequisites
-------------
  docker compose up -d          # web + db + redis + azurite must be running
  make reset-demo               # fresh demo data in place
  pip install playwright        # in your local venv
  playwright install chromium

Run
---
  python demo/record_demo.py

Output
------
  demo/video/<timestamp>.webm   (Playwright WebM — open in Chrome/VLC)

Configuration
-------------
  BASE_URL   — change if Django runs on a different port
  SLOW_MO    — milliseconds between actions (increase to slow down recording)
  HEADLESS   — set True to record without a visible window
"""

import asyncio
import shutil
import subprocess
import sys
from pathlib import Path

from playwright.async_api import async_playwright, expect

# ── Config ────────────────────────────────────────────────────────────────────
BASE_URL   = "http://localhost:8000"
PORTAL     = f"{BASE_URL}/ms"
SLOW_MO    = 700          # ms between every action — tune for your recording pace
HEADLESS   = False        # True = no window; False = visible browser for recording
VIDEO_DIR  = Path(__file__).parent / "video"
VIEWPORT   = {"width": 1440, "height": 900}

PASS = "Demo@APPM2026"

# ── Demo accounts ────────────────────────────────────────────────────────────
AUTHORISER   = "ke_auth_01"    # MS-R06  — accepts agreement + quotation
PROCUREMENT  = "ke_proc_01"    # MS-R01  — views inquiries / orders / shipments
CONSIGNEE    = "ke_consign_01" # MS-R03  — submits receipt


# ── Helpers ───────────────────────────────────────────────────────────────────

def reset_demo_state() -> None:
    """
    Reset Kenya to a clean demo-ready state using docker compose exec.
    Safe to run repeatedly — makes the script fully idempotent.
    """
    print("▶  Resetting demo state via Docker …")
    code = ";".join([
        # 1. Kenya agreement_status → PENDING so acceptance workflow can be shown
        "from members.models import MemberState; "
        "MemberState.objects.filter(name='Kenya').update(agreement_status='PENDING')",

        # 2. Delete existing Kenya acceptance records so the acceptance scene
        #    can run again. QuerySet.delete() bypasses the model-level guard.
        "from agreements.models import MSAgreementAcceptance; "
        "MSAgreementAcceptance.objects.filter(member_state__name='Kenya').delete()",

        # 3. Clear document field so the simple 'Mark as Viewed' button shows
        #    (avoids needing to handle a PDF popup during recording)
        "from agreements.models import AgreementVersion; "
        "[setattr(a, 'document', '') or a.save(update_fields=['document']) "
        " for a in AgreementVersion.objects.filter(is_current=True, member_state__name='Kenya')]",

        # 4. Reset INQ-2026-0002 → DRAFT so the inquiry submission scene can run
        "from inquiries.models import Inquiry; "
        "Inquiry.objects.filter(inquiry_id='INQ-2026-0002').update(status='DRAFT')",

        # 5. Reset quotation back to ISSUED so the Accept Quotation button appears
        "from quotations.models import Quotation; "
        "Quotation.objects.filter(quotation_id='QUO-2026-0001').update(status='ISSUED')",

        # 6. Reset receipt back to DRAFT so submission can be shown
        "from receipts.models import ReceiptNote; "
        "ReceiptNote.objects.filter(receipt_id='RCT-2026-0001').update(status='DRAFT')",
    ])
    result = subprocess.run(
        ["docker", "compose", "exec", "web", "python", "manage.py", "shell", "-c", code],
        cwd=Path(__file__).resolve().parent.parent,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("  ERROR:", result.stderr)
        sys.exit(1)
    print("  ✓ Demo state reset complete\n")


async def login(page, username: str, pause_after: float = 1.5) -> None:
    """Navigate to /portal/login/, fill credentials, submit."""
    await page.goto(f"{PORTAL}/login/")
    await page.wait_for_load_state("domcontentloaded")
    await page.fill('input[name="username"]', username)
    await page.fill('input[name="password"]', PASS)
    await page.click('button[type="submit"]')
    await page.wait_for_url(f"{PORTAL}/")
    await page.wait_for_timeout(int(pause_after * 1000))


async def logout(page, pause_after: float = 1.0) -> None:
    """Click the logout button in the navbar."""
    await page.click('button[title="Sign out"]')
    await page.wait_for_url(f"{PORTAL}/login/")
    await page.wait_for_timeout(int(pause_after * 1000))


async def scene_banner(page, text: str) -> None:
    """Inject a brief on-screen scene title overlay for the recording."""
    await page.evaluate(f"""
        (() => {{
            const el = document.createElement('div');
            el.id = '__demo_scene__';
            el.style.cssText = `
                position: fixed; top: 20px; left: 50%; transform: translateX(-50%);
                background: rgba(0,0,0,.75); color: #fff; padding: 10px 28px;
                border-radius: 6px; font-size: 15px; font-weight: 600;
                z-index: 99999; letter-spacing: .03em; pointer-events: none;
            `;
            el.textContent = {repr(text)};
            document.body.appendChild(el);
            setTimeout(() => el.remove(), 3000);
        }})();
    """)
    await page.wait_for_timeout(2500)


# ── Scenes ────────────────────────────────────────────────────────────────────

async def scene_1_agreement(page) -> None:
    """ke_auth_01 views and accepts the platform agreement."""
    await scene_banner(page, "Scene 1 — Agreement Acceptance (ke_auth_01)")

    # Dashboard — agreement warning banner is visible
    await page.wait_for_timeout(2000)

    # Click Agreement in sidebar
    await page.click('a[href*="agreement"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Click "Mark Document as Viewed" (HTMX button — no document file in demo)
    await page.click('button:has-text("Mark Document as Viewed")')

    # Wait for HTMX to swap in the Accept form
    await page.wait_for_selector('button:has-text("Accept Agreement")', timeout=8000)
    await page.wait_for_timeout(1500)

    # Submit the acceptance
    await page.click('button:has-text("Accept Agreement")')
    await page.wait_for_load_state("domcontentloaded")

    # Success — badge should now read "Agreement Accepted"
    # Use fs-6 class to distinguish from the agreement's own PUBLISHED status badge
    await expect(page.locator('span.badge.bg-success.fs-6')).to_contain_text("Agreement Accepted")
    await page.wait_for_timeout(2500)


async def scene_2_inquiry(page) -> None:
    """ke_proc_01 opens draft inquiry INQ-2026-0002 and submits it."""
    await scene_banner(page, "Scene 2 — Inquiry Submission (ke_proc_01)")

    # Dashboard — show KPI cards (active inquiries, etc.)
    await page.wait_for_timeout(2000)

    # Inquiries list
    await page.click('a[href*="inquiries"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Open INQ-2026-0002 (DRAFT — reset in setup)
    await page.locator('tr').filter(has_text='INQ-2026-0002').locator('a.btn').click()
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(2000)

    # Submit the inquiry — HTMX button (button text is "Submit for Review")
    await page.click('button:has-text("Submit for Review")')

    # Wait for status badge to update
    await page.wait_for_selector('#inquiry-status-badge', timeout=8000)
    await page.wait_for_timeout(2500)


async def scene_3_quotation(page) -> None:
    """ke_auth_01 accepts the issued quotation QUO-2026-0001."""
    await scene_banner(page, "Scene 3 — Quotation Acceptance (ke_auth_01)")

    # Quotations list
    await page.click('a[href*="quotations"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Open QUO-2026-0001 — the ID is plain <code> text; the row's View button is the link
    await page.locator('tr').filter(has_text='QUO-2026-0001').locator('a.btn').click()
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(2000)

    # Accept — HTMX button updates the status badge inline
    await page.click('button:has-text("Accept Quotation")')

    # Wait for HTMX swap — badge text changes to ACCEPTED
    await page.locator('#quotation-status-badge').wait_for(timeout=8000)
    await page.wait_for_timeout(2500)


async def scene_4_procurement(page) -> None:
    """ke_proc_01 reviews the accepted inquiry, confirmed order and in-transit shipment."""
    await scene_banner(page, "Scene 4 — Order & Shipment Tracking (ke_proc_01)")

    # Dashboard
    await page.wait_for_timeout(2000)

    # Inquiries list
    await page.click('a[href*="inquiries"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Open INQ-2026-0001 — ID is <code> text; click the row's View button
    await page.locator('tr').filter(has_text='INQ-2026-0001').locator('a.btn').click()
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(2000)

    # Navigate to Orders
    await page.click('a[href*="/orders/"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Open ORD-2026-0001 — same pattern
    await page.locator('tr').filter(has_text='ORD-2026-0001').locator('a.btn').click()
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(2000)

    # Navigate to Shipments
    await page.click('a[href*="/shipments/"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Open SHP-2026-0001 — same pattern
    await page.locator('tr').filter(has_text='SHP-2026-0001').locator('a.btn').click()
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(2500)


async def scene_5_receipt(page) -> None:
    """ke_consign_01 submits the receipt note RCT-2026-0001."""
    await scene_banner(page, "Scene 5 — Receipt Confirmation (ke_consign_01)")

    # Dashboard
    await page.wait_for_timeout(1500)

    # Receipts list
    await page.click('a[href*="receipts"]')
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(1500)

    # Open RCT-2026-0001 — same pattern
    await page.locator('tr').filter(has_text='RCT-2026-0001').locator('a.btn').click()
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(2000)

    # Submit receipt — standard form POST
    await page.click('button:has-text("Submit Receipt")')
    await page.wait_for_load_state("domcontentloaded")

    # Status should now show SUBMITTED
    await page.wait_for_timeout(2500)


# ── Main ──────────────────────────────────────────────────────────────────────

async def run() -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=HEADLESS,
            slow_mo=SLOW_MO,
            args=["--start-maximized", "--window-size=1920,1080"],
        )
        context = await browser.new_context(
            no_viewport=True,          # let --start-maximized set the window size
            record_video_dir=str(VIDEO_DIR),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = await context.new_page()

        try:
            # ── Scene 1: Authoriser — agreement acceptance ───────────────────
            print("▶  Scene 1 — Agreement acceptance (ke_auth_01)")
            await login(page, AUTHORISER)
            await scene_1_agreement(page)
            await logout(page)

            # ── Scene 2: Procurement Officer — inquiry submission ─────────────
            print("▶  Scene 2 — Inquiry submission (ke_proc_01)")
            await login(page, PROCUREMENT)
            await scene_2_inquiry(page)
            await logout(page)

            # ── Scene 3: Authoriser — quotation acceptance ───────────────────
            print("▶  Scene 3 — Quotation acceptance (ke_auth_01)")
            await login(page, AUTHORISER)
            await scene_3_quotation(page)
            await logout(page)

            # ── Scene 4: Procurement Officer — order & shipment tracking ──────
            print("▶  Scene 4 — Order & shipment tracking (ke_proc_01)")
            await login(page, PROCUREMENT)
            await scene_4_procurement(page)
            await logout(page)

            # ── Scene 5: Consignee — receipt submission ──────────────────────
            print("▶  Scene 5 — Receipt submission (ke_consign_01)")
            await login(page, CONSIGNEE)
            await scene_5_receipt(page)
            await logout(page)

            print("\n✓  All scenes complete.")

        except Exception as exc:
            print(f"\n✗  Demo failed: {exc}")
            raise
        finally:
            await context.close()   # finalises the .webm recording
            await browser.close()

    # Playwright writes the video only after context.close()
    videos = sorted(VIDEO_DIR.glob("*.webm"))
    if not videos:
        print("\n⚠  No video file found in demo/video/")
        return

    latest = videos[-1]
    print(f"\n📽  WebM saved: {latest.resolve()}")

    # Convert to MP4 (H.264 + AAC, web-optimised)
    mp4_path = VIDEO_DIR / "appm_demo.mp4"
    ffmpeg = (
        shutil.which("ffmpeg")
        or next(
            (p for p in ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"] if Path(p).exists()),
            None,
        )
    )
    if not ffmpeg:
        print("⚠  ffmpeg not found — keeping WebM. Install with: brew install ffmpeg")
        return
    print("🔄  Converting to MP4 …")
    result = subprocess.run(
        [
            ffmpeg, "-i", str(latest),
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            "-y", str(mp4_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        size_mb = mp4_path.stat().st_size / 1_048_576
        print(f"✓  MP4 saved ({size_mb:.1f} MB): {mp4_path.resolve()}")
        print(f"   Open with: open {mp4_path}")
    else:
        print("⚠  ffmpeg conversion failed — keeping WebM")
        print(result.stderr[-500:])


if __name__ == "__main__":
    reset_demo_state()
    asyncio.run(run())
