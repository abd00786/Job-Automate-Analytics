# 🤖 Naukri Auto Apply Bot

A Python-based automated job application system for [Naukri.com](https://www.naukri.com) that scrapes job listings, applies automatically, handles recruiter questions, and generates an ATS resume intelligence report.

---

## ✨ Features

- **Multi-keyword job search** — Searches React, Frontend, Full Stack, Node.js, Next.js, MERN, Backend, Web Developer, and JavaScript roles simultaneously
- **Auto-apply** — Clicks Apply, fills recruiter chatbot questions automatically
- **Human takeover** — When bot can't answer a question, it pauses and waits for you to answer manually, then continues
- **Smart scraping** — Skips already-processed pages, always checks page 1 for new jobs
- **Anti-detection** — Human-like typing, random delays, mouse movement simulation, no automation fingerprints
- **Session crash recovery** — Detects Chrome session crashes and stops cleanly
- **ATS Resume Report** — Generates a PDF showing which technologies recruiters demand most, skills gap analysis, and per-company breakdown
- **Application tracking** — Saves every application with company, date, time, and status to JSON
- **Excel export** — Export application history to `.xlsx`
- **Auto-backup** — Backs up `applied_jobs.json` before every run
- **GUI** — Desktop interface to start bot, view history, filter by date, export to Excel

---

## 📁 Project Structure

```
auto_apply_bot/
├── main.py                    # Entry point — runs the full pipeline
├── gui.py                     # CustomTkinter desktop GUI
├── requirements.txt
│
├── config/
│   └── settings.py            # All user configuration (CTC, experience, keywords, etc.)
│
├── core/
│   ├── browser.py             # Chrome driver setup with anti-detection
│   ├── session.py             # Cookie-based login and session management
│   └── scheduler.py           # (Reserved for scheduling)
│
├── modules/
│   ├── scraper.py             # Multi-keyword Naukri scraper with smart page caching
│   ├── apply.py               # Apply button detection, chatbot handler, human pause
│   └── filter.py              # Keyword-based URL filtering
│
├── utils/
│   ├── storage.py             # JSON persistence, deduplication, Excel export
│   ├── logger.py              # Timestamped console + file logging
│   ├── helpers.py             # Random delay utilities
│   ├── skills_tracker.py      # Extracts tech skills from JDs and chatbot questions
│   └── report_generator.py    # Generates ATS PDF report
│
└── data/
    ├── applied_jobs.json       # Application history
    ├── skills_data.json        # Global skill frequency counts
    ├── jd_skills.json          # Per-job skill breakdown
    ├── exhausted_pages.json    # Scraper page cache (auto-expires in 3 days)
    ├── logs.txt                # Full run logs
    ├── cookies.pkl             # Saved login session
    └── backups/                # Auto-backups of applied_jobs.json
```

---

## ⚙️ Configuration

Edit `config/settings.py` before running:

```python
EMAIL              = "your@email.com"
PASSWORD           = "yourpassword"

CURRENT_CTC        = "3"           # Your current salary in LPA
EXPECTED_CTC       = "6"           # Your expected salary in LPA
TOTAL_EXPERIENCE   = "1"           # Years of experience
NOTICE_PERIOD      = "30 days"     # Notice period
PREFERRED_LOCATION = "Bangalore, Pune"
IMMEDIATE_JOINER   = "yes"

MAX_APPLY  = 20    # Max applications per run (keep low to avoid detection)
MAX_PAGES  = 3     # Pages per keyword (run frequently for new jobs)
HEADLESS   = False # Set True to run browser in background

JOB_SEARCHES = [
    "react-developer-jobs",
    "frontend-developer-jobs",
    "full-stack-developer-jobs",
    "nodejs-developer-jobs",
    "nextjs-developer-jobs",
    "mern-stack-developer-jobs",
    "backend-developer-jobs",
    "web-developer-jobs",
    "javascript-developer-jobs",
]
```

---

## 🚀 Installation

```bash
# Clone the repo
git clone https://github.com/yourusername/auto_apply_bot.git
cd auto_apply_bot

# Install dependencies
pip install -r requirements.txt
```

**Requirements:**
- Python 3.10+
- Google Chrome installed
- ChromeDriver (auto-managed by `webdriver-manager`)

---

## ▶️ Usage

### Run the bot (terminal)
```bash
python main.py
```

### Run the GUI
```bash
python gui.py
```

### Generate ATS report manually
```bash
python -c "from utils.report_generator import generate_report; generate_report()"
```

### Reset scraper cache (force full re-scrape)
```bash
python -c "from modules.scraper import reset_exhausted; reset_exhausted()"
```

---

## 🤖 How It Works

### Phase 1 — Scraping
1. Logs in via saved cookies (or auto-login if cookies expired)
2. Visits each keyword's search pages (page 1 always, deeper pages cached)
3. Collects all unique job listing URLs
4. Filters out already-applied/skipped jobs instantly (no browser visit)

### Phase 2 — Applying
For each fresh job link:
1. Opens the job page
2. Extracts job description → tracks skills for ATS report
3. Checks if external apply → skips if "Apply on Company Site"
4. Clicks the Apply button
5. Handles Naukri's chatbot questionnaire:
   - Answers known questions automatically (CTC, experience, notice period, location, Yes/No)
   - **Pauses and waits for you** if it can't answer — you answer in browser, press Enter to continue
6. Detects success via URL (`/myapply/saveApply`) or page text
7. Saves result to `applied_jobs.json`

### Phase 3 — Report
After all applications, generates `data/ATS_Report_*.pdf` with:
- Application statistics
- Top 30 skills demanded across all job descriptions
- Skills gap analysis (what you have vs what's needed)
- Per-company technology breakdown
- Resume optimization tips

---

## 🤚 Human Takeover Mode

When the bot encounters a question it can't answer automatically:

```
================================================================
🤚  BOT PAUSED — ANSWER THIS YOURSELF
   Company : XYZ Technologies
   Question: What is your last working day?
================================================================
👉  Answer in the browser, then press Enter here...
```

- Bot does **nothing** while waiting
- You answer in the browser
- Press **Enter** in terminal → bot continues to next job
- Works for every job independently — each job gets its own pause if needed

---

## 📊 ATS Report

The PDF report (auto-generated after each run) includes:

| Section | Description |
|---------|-------------|
| Application Stats | Applied, external, failed counts |
| Top Skills | Technologies most demanded across all JDs |
| Skills Gap | What you're missing vs what you have |
| Per-Company | Which technologies each company uses |
| Resume Tips | ATS optimization recommendations |

---

## 🛡️ Anti-Detection Measures

- Human-like typing (random 40-150ms between keystrokes)
- Mouse movement with random offset before clicking
- Random 2-5s delay between jobs
- 20-45s break every 5-7 applications
- Max 20 applications per session
- Correct Chrome user agent (matches installed version)
- CDP script removes `navigator.webdriver` fingerprint
- No `--disable-images` flag (causes Chrome crashes)

---

## ⚠️ Disclaimer

This tool is for **educational purposes**. Automating job applications may violate Naukri's Terms of Service. Use responsibly:
- Keep `MAX_APPLY` at 20 or less per session
- Run 2-3 times per day maximum
- Don't run overnight or unattended for long periods

---

## 📝 Logs

All activity is logged to `data/logs.txt` with timestamps:
```
[03:20:04] 🔍 [1/20] https://www.naukri.com/job-listings-...
[03:20:08]    🏢 Nextupgrad Web Solutions
[03:20:09]    Clicked Apply
[03:20:11]    💬 Q: 'How many years of experience in React?'
[03:20:11]    ✏️  '1'
[03:20:15]    ✅ Applied: Nextupgrad Web Solutions
```

---

## 🔧 Troubleshooting

| Issue | Fix |
|-------|-----|
| `invalid session id` | Chrome crashed — restart bot |
| All jobs marked external | Run `python debug_apply_modal.py` to inspect |
| Cookie login fails | Delete `data/cookies.pkl`, bot will re-login |
| No jobs found | Check `MAX_PAGES` setting, try increasing to 5 |
| Bot not answering questions | Check `config/settings.py` values are correct |

---

## 📦 Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| selenium | 4.43.0 | Browser automation |
| webdriver-manager | 4.0.2 | Auto ChromeDriver management |
| customtkinter | 5.2.2 | Desktop GUI |
| openpyxl | 3.1.5 | Excel export |
| reportlab | 4.5.0 | PDF report generation |
| python-docx | 1.2.0 | DOCX support |
