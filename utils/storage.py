import json
import os
from datetime import datetime
from openpyxl import Workbook
from urllib.parse import urlparse, urlunparse

FILE = "data/applied_jobs.json"


def ensure_data_dir():
    os.makedirs(os.path.dirname(FILE), exist_ok=True)


def normalize_link(link):
    """Normalize a URL by stripping trailing slashes and query/fragment."""
    if not link:
        return link
    parsed = urlparse(link)
    path = parsed.path.rstrip("/")
    return urlunparse((parsed.scheme, parsed.netloc, path, "", "", ""))


def load_data():
    if not os.path.exists(FILE):
        return []
    try:
        with open(FILE, "r", encoding="utf-8") as fh:
            content = fh.read().strip()
            if not content:
                return []
            data = json.loads(content)
    except Exception:
        return []

    # Deduplicate by canonical link (keep latest entry)
    seen = {}
    for job in data:
        canonical = normalize_link(job.get("link", ""))
        seen[canonical] = job  # later entries overwrite earlier ones

    return list(seen.values())


def save_data(data):
    ensure_data_dir()
    with open(FILE, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)


def is_applied(link):
    """
    Returns True for: applied, external, no_apply_button.
    Returns False for: flow_failed  ← these get ONE retry, then permanently skipped.
    """
    data = load_data()
    normalized = normalize_link(link)
    for job in data:
        if normalize_link(job.get("link", "")) == normalized:
            status = job.get("status", "")
            if status in ("applied", "external", "no_apply_button", "flow_failed_permanent"):
                return True
    return False


def is_processed(link):
    """
    Returns True if this link has been processed at all (applied, skipped, external, etc.).
    Use this to avoid re-visiting any job.
    """
    data = load_data()
    normalized = normalize_link(link)
    return any(normalize_link(job.get("link", "")) == normalized for job in data)


def mark_applied(link, company="Unknown"):
    data = load_data()
    normalized = normalize_link(link)

    # Remove any existing entry for this link (e.g. previously skipped)
    data = [j for j in data if normalize_link(j.get("link", "")) != normalized]

    entry = {
        "company": company,
        "link": link,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "time": datetime.now().strftime("%H:%M:%S"),
        "status": "applied"
    }
    data.append(entry)
    save_data(data)


def mark_skipped(link, company="Unknown", reason="skipped"):
    data = load_data()
    normalized = normalize_link(link)

    # Don't overwrite an existing "applied" entry
    for job in data:
        if normalize_link(job.get("link", "")) == normalized and job.get("status") == "applied":
            return  # Already applied, don't downgrade to skipped

    # Remove existing skipped entry if any
    data = [j for j in data if normalize_link(j.get("link", "")) != normalized]

    entry = {
        "company": company,
        "link": link,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "time": datetime.now().strftime("%H:%M:%S"),
        "status": reason
    }
    data.append(entry)
    save_data(data)


def save_data_to_excel(data, filepath="data/applied_jobs.xlsx"):
    ensure_data_dir()
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Applied Jobs"

    headers = ["Company", "Link", "Date", "Time", "Status"]
    sheet.append(headers)

    for job in data:
        sheet.append([
            job.get("company", ""),
            job.get("link", ""),
            job.get("date", ""),
            job.get("time", ""),
            job.get("status", "applied")
        ])

    workbook.save(filepath)
    return filepath
