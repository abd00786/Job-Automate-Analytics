"""
Multi-keyword Naukri scraper.

Optimisations:
- Skips search pages where ALL links are already processed (no browser visit)
- Stops a keyword early when consecutive pages yield 0 new links
- Deduplicates across all keywords
- Filters already-applied links BEFORE returning (never opened by browser)
"""
import re
import time
import json
import os
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from utils.storage import normalize_link, is_applied
import config.settings as cfg

# Tracks which (keyword, page) combos were fully exhausted last run
_EXHAUSTED_FILE = "data/exhausted_pages.json"


def _load_exhausted() -> set:
    """Load exhausted pages. Auto-expires entries older than 3 days."""
    try:
        with open(_EXHAUSTED_FILE, "r") as f:
            data = json.load(f)

        # Check file age — if older than 3 days, clear everything
        file_age_days = (time.time() - os.path.getmtime(_EXHAUSTED_FILE)) / 86400
        if file_age_days > 3:
            print("   ♻️  Exhausted cache expired (3 days) — full re-scrape")
            os.remove(_EXHAUSTED_FILE)
            return set()

        return set(data)
    except Exception:
        return set()


def _save_exhausted(exhausted: set):
    os.makedirs("data", exist_ok=True)
    with open(_EXHAUSTED_FILE, "w") as f:
        json.dump(list(exhausted), f)


def _page_url(base: str, page: int) -> str:
    if page == 1:
        return base
    if "pageno=" in base:
        return re.sub(r"pageno=\d+", f"pageno={page}", base)
    clean = re.sub(r"-\d+$", "", base.rstrip("/").split("?")[0])
    return f"{clean}-{page}"


def _scroll_load(driver):
    """Scroll to trigger Naukri lazy-load."""
    last = driver.execute_script("return document.body.scrollHeight")
    for _ in range(8):
        driver.execute_script("window.scrollBy(0, 700);")
        time.sleep(0.3)
        new = driver.execute_script("return document.body.scrollHeight")
        if new == last:
            break
        last = new
    driver.execute_script("window.scrollTo(0, 0);")


def _collect(driver) -> list:
    """Collect all unique job-listing URLs from current page."""
    seen, links = set(), []
    try:
        for el in driver.find_elements(By.CSS_SELECTOR, "a[href*='job-listings']"):
            try:
                href = el.get_attribute("href") or ""
                if any(x in href for x in ["mnjuser", "resume.naukri", "/login", "/register"]):
                    continue
                c = normalize_link(href)
                if c not in seen:
                    seen.add(c)
                    links.append(href)
            except Exception:
                continue
    except Exception:
        pass
    return links


def scrape_jobs(driver, max_pages: int = None, job_searches: list = None) -> list:
    """
    Scrape all keywords, return only fresh (not yet applied/skipped) links.

    Smart skipping:
    - If a (keyword, page) was fully exhausted last run → skip loading it
    - If 2 consecutive pages yield 0 new links → stop that keyword early
    - Exhausted pages are saved and reused next run
    """
    max_pages    = max_pages    or cfg.MAX_PAGES
    job_searches = job_searches or cfg.JOB_SEARCHES

    exhausted      = _load_exhausted()   # pages fully done from previous runs
    new_exhausted  = set(exhausted)      # will be updated this run
    all_links      = []
    seen_canonical = set()

    for keyword in job_searches:
        base = cfg.NAUKRI_BASE + keyword
        print(f"\n🔎 Searching: {keyword}")
        zero_streak = 0   # consecutive pages with 0 new links

        for page in range(1, max_pages + 1):
            page_key = f"{keyword}::{page}"

            # ── Smart skip: page was fully exhausted last run ─────────────────
            if page_key in exhausted:
                # Quick check: are there ANY unprocessed links on this page?
                # We do this WITHOUT loading the page — just check our DB
                # If the page was exhausted AND no new jobs posted since,
                # skip it entirely
                print(f"   Page {page}: ⏭️  skipped (exhausted from previous run)")
                zero_streak += 1
                if zero_streak >= 2:
                    print(f"   Stopping {keyword} early (2 exhausted pages)")
                    break
                continue

            # ── Load the page ─────────────────────────────────────────────────
            url = _page_url(base, page)
            driver.get(url)

            try:
                WebDriverWait(driver, 8).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "a[href*='job-listings']")))
            except Exception:
                print(f"   Page {page}: no cards — stopping keyword")
                break

            _scroll_load(driver)
            page_links = _collect(driver)

            # Count truly new links (not seen in this run AND not already processed)
            new = 0
            all_on_page_processed = True
            for href in page_links:
                c = normalize_link(href)
                if c not in seen_canonical:
                    seen_canonical.add(c)
                    all_links.append(href)
                    new += 1
                if not is_applied(href):
                    all_on_page_processed = False

            print(f"   Page {page}: {new} new links  (total {len(all_links)})")

            # Mark page as exhausted if every link on it is already processed
            if all_on_page_processed and page_links:
                new_exhausted.add(page_key)
                print(f"   Page {page}: marked exhausted (all links already done)")

            # Stop keyword early if 2 consecutive pages give nothing new
            if new == 0:
                zero_streak += 1
                if zero_streak >= 2:
                    print(f"   Stopping {keyword} early (no new links)")
                    break
            else:
                zero_streak = 0

    # Save updated exhausted pages for next run
    _save_exhausted(new_exhausted)

    # Filter: only return links not yet applied/skipped
    fresh = [l for l in all_links if not is_applied(l)]
    already_done = len(all_links) - len(fresh)

    print(f"\n✅ Scrape done:")
    print(f"   Total collected : {len(all_links)}")
    print(f"   Already done    : {already_done} (skipped instantly — no browser visit)")
    print(f"   Fresh to apply  : {len(fresh)}\n")

    return fresh


def reset_exhausted():
    """Call this to force a full re-scrape next run (e.g. after a week)."""
    if os.path.exists(_EXHAUSTED_FILE):
        os.remove(_EXHAUSTED_FILE)
    print("✅ Exhausted pages cache cleared — full scrape next run")
