import os
from dotenv import load_dotenv

load_dotenv()  # loads .env file

EMAIL    = os.getenv("NAUKRI_EMAIL", "")
PASSWORD = os.getenv("NAUKRI_PASSWORD", "")

# ── Profile ───────────────────────────────────────────────
CURRENT_CTC        = "3"          # 3 LPA
EXPECTED_CTC       = "6"          # 6 LPA
TOTAL_EXPERIENCE   = "1"          # 1 year
NOTICE_PERIOD      = "30 days"    # used in chatbot text answers
PREFERRED_LOCATION = "Bangalore, Pune"
IMMEDIATE_JOINER   = "yes"        # yes / no

# ── Job search keywords (bot cycles through all of these) ─
JOB_SEARCHES = [
    "react-developer-jobs",
    "frontend-developer-jobs",
    "full-stack-developer-jobs",
    "fullstack-developer-jobs",
    "nodejs-developer-jobs",
    "nextjs-developer-jobs",
    "mern-stack-developer-jobs",
    "backend-developer-jobs",
    "web-developer-jobs",
    "javascript-developer-jobs",
]

# Base Naukri URL — scraper appends the keyword
NAUKRI_BASE = "https://www.naukri.com/"

# Legacy single URL (used if JOB_SEARCHES is empty)
JOB_URL = "https://www.naukri.com/react-developer-jobs"

MAX_APPLY  = 20     # keep low per session to avoid detection (run multiple times)
MAX_PAGES  = 3      # new jobs always on pages 1-3, run bot frequently
HEADLESS   = False
