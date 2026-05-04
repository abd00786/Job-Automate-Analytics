"""
Skills tracker — extracts technologies from:
  1. Job descriptions (scraped from each job page)
  2. Recruiter chatbot questions

Saves two files:
  data/skills_data.json     — global skill frequency counts
  data/jd_skills.json       — per-company/job skill breakdown
"""
import json
import os
import re

SKILLS_FILE = "data/skills_data.json"
JD_FILE     = "data/jd_skills.json"

# ── Comprehensive tech skill patterns ────────────────────────────────────────
# Ordered longest-first to avoid partial matches (e.g. "next.js" before "next")
SKILLS = [
    # Frontend frameworks
    "react.js", "react native", "reactjs", "react",
    "next.js", "nextjs", "next",
    "vue.js", "vuejs", "vue",
    "angular",
    "svelte",
    # JS / TS
    "typescript", "javascript", "es6", "es2015",
    # Backend
    "node.js", "nodejs", "node",
    "express.js", "expressjs", "express",
    "nest.js", "nestjs",
    "django", "flask", "fastapi",
    "spring boot", "springboot", "spring",
    "laravel", "php",
    "ruby on rails", "rails", "ruby",
    "asp.net", ".net core", ".net", "c#",
    # Databases
    "postgresql", "postgres",
    "mongodb", "mongoose",
    "mysql", "mariadb",
    "sqlite",
    "redis",
    "elasticsearch",
    "firebase",
    "dynamodb",
    "cassandra",
    "graphql",
    "sql", "nosql",
    # State management
    "redux toolkit", "redux",
    "zustand", "mobx", "recoil", "jotai",
    "context api",
    # Styling
    "tailwind css", "tailwind",
    "material ui", "material-ui", "mui",
    "styled components",
    "sass", "scss", "less",
    "bootstrap",
    "chakra ui",
    "ant design",
    # Build tools
    "webpack", "vite", "parcel", "rollup", "babel",
    "turbopack",
    # Testing
    "jest", "vitest", "mocha", "chai",
    "cypress", "playwright",
    "react testing library",
    "selenium",
    # Cloud / DevOps
    "aws", "amazon web services",
    "azure", "microsoft azure",
    "gcp", "google cloud",
    "docker", "kubernetes", "k8s",
    "ci/cd", "jenkins", "github actions", "gitlab ci",
    "terraform", "ansible",
    "nginx", "apache",
    "linux", "unix",
    # Version control
    "git", "github", "gitlab", "bitbucket",
    # APIs
    "rest api", "restful", "rest",
    "graphql",
    "websocket", "socket.io",
    "grpc",
    # Mobile
    "react native",
    "flutter", "dart",
    "swift", "kotlin",
    # Other languages
    "python", "java", "golang", "go", "rust", "c++",
    # Tools / practices
    "microservices", "devops",
    "agile", "scrum", "jira",
    "figma", "adobe xd",
    "storybook",
    "nx", "monorepo",
    "pwa",
    "seo",
    # Data / AI
    "machine learning", "deep learning",
    "tensorflow", "pytorch",
    "pandas", "numpy",
    "power bi", "tableau",
    "kafka", "rabbitmq",
    "celery",
]

# Deduplicate while preserving order
_seen = set()
_SKILLS_ORDERED = []
for s in SKILLS:
    if s not in _seen:
        _seen.add(s)
        _SKILLS_ORDERED.append(s)


def _load(path):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(path, data):
    os.makedirs("data", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _extract_skills(text: str) -> list:
    """Extract all matching skills from a text string."""
    t = (text or "").lower()
    found = []
    for skill in _SKILLS_ORDERED:
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, t):
            found.append(skill)
    return found


def track_question(question: str):
    """Track skills mentioned in a recruiter chatbot question."""
    if not question:
        return
    skills = _extract_skills(question)
    if not skills:
        return
    data = _load(SKILLS_FILE)
    for skill in skills:
        data[skill] = data.get(skill, 0) + 1
    _save(SKILLS_FILE, data)


def track_job_description(company: str, job_url: str, jd_text: str):
    """
    Extract skills from a full job description and save:
    - Global frequency count (skills_data.json)
    - Per-job breakdown (jd_skills.json)
    """
    if not jd_text:
        return

    skills = _extract_skills(jd_text)
    if not skills:
        return

    # Update global counts
    global_data = _load(SKILLS_FILE)
    for skill in skills:
        global_data[skill] = global_data.get(skill, 0) + 1
    _save(SKILLS_FILE, global_data)

    # Save per-job entry
    jd_data = _load(JD_FILE)
    # Use URL as key (normalized)
    key = job_url.split("?")[0].rstrip("/")
    jd_data[key] = {
        "company": company,
        "url":     job_url,
        "skills":  skills,
    }
    _save(JD_FILE, jd_data)


def get_skills_data() -> dict:
    return _load(SKILLS_FILE)


def get_jd_data() -> dict:
    return _load(JD_FILE)


def get_company_skills() -> dict:
    """
    Returns {company_name: {skill: count}} aggregated from all JD entries.
    """
    jd_data = _load(JD_FILE)
    company_map = {}
    for entry in jd_data.values():
        company = entry.get("company", "Unknown")
        if company not in company_map:
            company_map[company] = {}
        for skill in entry.get("skills", []):
            company_map[company][skill] = company_map[company].get(skill, 0) + 1
    return company_map
