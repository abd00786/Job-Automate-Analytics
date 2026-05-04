"""
Core bot loop:
  For each search page (1 → max_pages):
    1. Collect all job links on this page
    2. For each link (skip if already processed):
       a. Open job page
       b. If external apply → skip, go back
       c. If no apply button → skip, go back
       d. Click Apply → fill questions → submit
       e. Mark result → go back to search results
    3. Navigate to next search page
"""

import re
import time

from selenium.webdriver.common.by import By
from selenium.common.exceptions import InvalidSessionIdException, WebDriverException

from modules.apply import (
    extract_company, should_skip_external_apply,
    click_apply_button, close_extra_windows,
    check_application_complete, check_already_applied,
    is_session_alive,
)
from utils.storage import normalize_link, is_applied, mark_applied, mark_skipped
from utils.logger import log


# ─────────────────────────────────────────────────────────────────────────────
# Page-by-page URL builder
# ─────────────────────────────────────────────────────────────────────────────

def build_page_url(base_url: str, page: int) -> str:
    """
    Naukri search page URL pattern:
      page 1 → https://www.naukri.com/react-developer-jobs
      page 2 → https://www.naukri.com/react-developer-jobs-2
      page 3 → https://www.naukri.com/react-developer-jobs-3
    """
    clean = base_url.split("?")[0].rstrip("/")
    # Strip any existing page suffix (-2, -3, …)
    clean = re.sub(r"-\d+$", "", clean)
    if page == 1:
        return clean
    return f"{clean}-{page}"


# ─────────────────────────────────────────────────────────────────────────────
# Collect job links from current search results page
# ─────────────────────────────────────────────────────────────────────────────

def collect_links_on_page(driver) -> list:
    """Return unique, valid job-listing URLs visible on the current page."""
    seen = set()
    links = []

    primary_selectors = [
        "article.jobTuple a.title",
        "article[data-job-id] a.title",
        ".srp-jobtuple-wrapper .title",
        ".jobTupleHeader a",
        "a.job-title",
        "[class*='jobTuple'] a[href*='job-listings']",
    ]

    for sel in primary_selectors:
        try:
            for el in driver.find_elements(By.CSS_SELECTOR, sel):
                href = el.get_attribute("href") or ""
                if "job-listings" not in href:
                    continue
                if any(x in href for x in ["mnjuser", "resume.naukri", "login", "register"]):
                    continue
                canon = normalize_link(href)
                if canon not in seen:
                    seen.add(canon)
                    links.append(href)
        except Exception:
            continue

    # Fallback
    if not links:
        try:
            for el in driver.find_elements(By.CSS_SELECTOR, "a[href*='job-listings']"):
                href = el.get_attribute("href") or ""
                if any(x in href for x in ["mnjuser", "resume.naukri", "login", "register"]):
                    continue
                canon = normalize_link(href)
                if canon not in seen:
                    seen.add(canon)
                    links.append(href)
        except Exception:
            pass

    return links


# ─────────────────────────────────────────────────────────────────────────────
# Main bot loop
# ─────────────────────────────────────────────────────────────────────────────

def run_search_and_apply(driver, base_url: str, max_pages: int, max_apply: int):
    applied_count = 0
    # Track every URL we've seen this session (applied + skipped) to avoid revisits
    session_seen = set()

    for page in range(1, max_pages + 1):

        if applied_count >= max_apply:
            log(f"✅ Reached max apply limit ({max_apply}). Stopping.")
            break

        if not is_session_alive(driver):
            log("💀 Browser session died. Stopping.")
            break

        # ── Navigate to search page ───────────────────────────────────────
        page_url = build_page_url(base_url, page)
        log(f"\n📄 Loading search page {page}: {page_url}")
        try:
            driver.get(page_url)
            time.sleep(5)
        except Exception as e:
            log(f"❌ Failed to load page {page}: {e}")
            break

        # Verify we actually got a results page
        if "naukri.com" not in driver.current_url:
            log(f"⚠️ Unexpected URL after navigation: {driver.current_url}")
            break

        log(f"   Title: {driver.title}")

        # ── Collect links on this page ────────────────────────────────────
        links = collect_links_on_page(driver)
        log(f"   Found {len(links)} job links on page {page}")

        if not links:
            log("   No jobs found on this page — stopping.")
            break

        # ── Process each job ──────────────────────────────────────────────
        for idx, link in enumerate(links):
            if applied_count >= max_apply:
                break

            if not is_session_alive(driver):
                log("💀 Session died mid-page. Stopping.")
                return

            canon = normalize_link(link)

            # Skip if already processed this session or in storage
            if canon in session_seen:
                log(f"⏭️ Already seen this session: {link[:70]}")
                continue
            if is_applied(link):
                log(f"⏭️ Already in records: {link[:70]}")
                session_seen.add(canon)
                continue

            log(f"\n🔍 Job {idx+1}/{len(links)} (applied {applied_count}/{max_apply}): {link[:80]}")

            try:
                # ── Open job page ─────────────────────────────────────────
                driver.get(link)
                close_extra_windows(driver)
                time.sleep(4)

                company = extract_company(driver)
                log(f"   Company: {company}")

                # ── External apply? → skip ────────────────────────────────
                if should_skip_external_apply(driver):
                    log(f"   ⏭️ External apply — skipping")
                    mark_skipped(link, company, reason="external")
                    session_seen.add(canon)
                    # Go back to search results
                    _go_back_to_search(driver, page_url)
                    continue

                # ── Click Apply ───────────────────────────────────────────
                applied = click_apply_button(driver, link, company)
                close_extra_windows(driver)

                if applied:
                    mark_applied(link, company)
                    log(f"   ✅ Applied: {company}")
                    applied_count += 1
                else:
                    mark_skipped(link, company, reason="no_apply_button")
                    log(f"   ❌ No apply button: {company}")

                session_seen.add(canon)

            except (InvalidSessionIdException, WebDriverException) as e:
                msg = str(e)
                if any(x in msg for x in ["invalid session id", "target frame detached", "disconnected"]):
                    log(f"💀 Session crashed — stopping.")
                    return
                log(f"   ❌ WebDriver error: {msg[:100]}")
                session_seen.add(canon)
                close_extra_windows(driver)

            except Exception as e:
                log(f"   ❌ Error: {e}")
                session_seen.add(canon)
                close_extra_windows(driver)

            # ── Go back to search results before next job ─────────────────
            _go_back_to_search(driver, page_url)
            time.sleep(2)

        log(f"\n📄 Page {page} done. Applied so far: {applied_count}/{max_apply}")

    log(f"\n🏁 Bot finished. Total applied: {applied_count}")


# ─────────────────────────────────────────────────────────────────────────────
# Return to search results page
# ─────────────────────────────────────────────────────────────────────────────

def _go_back_to_search(driver, page_url: str):
    """
    Navigate back to the search results page.
    Uses browser back if still on same domain, otherwise reloads the URL.
    """
    try:
        current = driver.current_url
        # If we're already on the search page (e.g. apply opened a modal), do nothing
        if normalize_link(current) == normalize_link(page_url):
            return
        # Try browser back first (faster, preserves scroll position)
        driver.back()
        time.sleep(3)
        # Verify we're back on search results
        if "job-listings" in driver.current_url or "naukri.com" not in driver.current_url:
            # Back went to wrong place — reload search URL directly
            driver.get(page_url)
            time.sleep(4)
    except Exception:
        try:
            driver.get(page_url)
            time.sleep(4)
        except Exception:
            pass
