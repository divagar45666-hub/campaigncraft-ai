"""Capture the application screenshots used in the documentation.

Start the app first (python app.py), then:  python tools/capture_screenshots.py
Requires Playwright + Chrome.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5000"
OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

# Use system Chrome when present, otherwise Playwright's bundled Chromium (`playwright install chromium`).
_CHROME = next((p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser")
                if Path(p).exists()), None)
CHROME_KW = {"executable_path": _CHROME} if _CHROME else {}


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(**CHROME_KW, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)

        def shot(name, full=False, clip_sel=None):
            path = OUT / name
            if clip_sel:
                page.locator(clip_sel).first.screenshot(path=str(path))
            else:
                page.screenshot(path=str(path), full_page=full)
            print("saved", name, path.stat().st_size // 1024, "KB")

        # 1-2 dashboard
        page.goto(BASE + "/"); page.wait_for_selector("#heat .c"); page.wait_for_timeout(400)
        shot("01_dashboard.png")
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)"); page.wait_for_timeout(300)
        shot("02_dashboard_insights.png")

        # 3 campaign form, 4-5 results
        page.goto(BASE + "/campaign"); page.wait_for_timeout(300)
        shot("03_campaign_form.png")
        page.click("#go"); page.wait_for_selector(".ring"); page.wait_for_timeout(900)
        page.evaluate("window.scrollTo(0, document.querySelector('.ring').getBoundingClientRect().top + scrollY - 20)"); page.wait_for_timeout(300)
        shot("04_campaign_strategy.png")
        page.evaluate("window.scrollTo(0, document.querySelector('.ch-card').getBoundingClientRect().top + scrollY - 90)"); page.wait_for_timeout(300)
        shot("05_campaign_channels.png")

        # 6 planner
        page.goto(BASE + "/planner"); page.wait_for_selector(".cal .post"); page.wait_for_timeout(500)
        page.evaluate("window.scrollTo(0, 150)"); page.wait_for_timeout(200)
        shot("06_content_planner.png")

        # 7 predictor
        page.goto(BASE + "/predictor"); page.wait_for_selector(".sug"); page.wait_for_timeout(300)
        shot("07_engagement_predictor.png")

        # 8 history
        page.goto(BASE + "/history"); page.wait_for_selector("tr.click"); page.wait_for_timeout(300)
        shot("08_saved_campaigns.png")

        browser.close()
        if errors:
            print("CONSOLE ERRORS:", errors)
            sys.exit(1)
        print("No console errors.")


if __name__ == "__main__":
    main()
