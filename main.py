"""
Auto Apply Bot — main entry point.
Scrapes multiple job keywords, applies to all fresh jobs,
then generates an ATS skills report.
"""
from core.browser import get_driver
from core.session import load_cookies, save_login
from modules.scraper import scrape_jobs
from modules.apply import apply_jobs
from utils.report_generator import generate_report
import config.settings as cfg


def run_bot():
    driver = get_driver(cfg.HEADLESS)

    # ── Login ──────────────────────────────────────────────
    ok = load_cookies(driver)
    if not ok:
        ok = save_login(driver)
        if not ok:
            print("❌ Login failed. Exiting.")
            driver.quit()
            return

    # ── Scrape all keywords ────────────────────────────────
    jobs = scrape_jobs(driver, max_pages=cfg.MAX_PAGES,
                       job_searches=cfg.JOB_SEARCHES)

    if not jobs:
        print("⚠️  No fresh jobs found across all keywords.")
        driver.quit()
        generate_report()
        return

    # ── Apply ──────────────────────────────────────────────
    apply_jobs(driver, jobs, max_apply=cfg.MAX_APPLY)
    driver.quit()

    # ── Generate ATS report ────────────────────────────────
    print("\n📊 Generating ATS skills report...")
    path = generate_report()
    print(f"📄 Report: {path}")


if __name__ == "__main__":
    run_bot()
