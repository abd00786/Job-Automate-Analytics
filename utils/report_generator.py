"""
ATS Resume Intelligence Report Generator.
Reads from:
  - data/skills_data.json  (global skill frequency)
  - data/jd_skills.json    (per-job skill breakdown)
  - data/applied_jobs.json (application history)

Generates a PDF with:
  1. Application statistics
  2. Top skills across ALL job descriptions
  3. Per-company technology breakdown
  4. Skills you're missing (gap analysis)
  5. Resume recommendations
"""
import os
from datetime import datetime
from collections import defaultdict
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from utils.skills_tracker import get_skills_data, get_jd_data, get_company_skills
from utils.storage import load_data

# ── Colours ───────────────────────────────────────────────────────────────────
C_BLUE   = colors.HexColor("#1a73e8")
C_GREEN  = colors.HexColor("#0f9d58")
C_ORANGE = colors.HexColor("#f4511e")
C_DARK   = colors.HexColor("#1a1a2e")
C_GREY   = colors.HexColor("#5f6368")
C_LIGHT  = colors.HexColor("#f0f4ff")
C_YELLOW = colors.HexColor("#fbbc04")
C_RED    = colors.HexColor("#ea4335")

# ── Your current skills (update this list as you learn) ───────────────────────
YOUR_SKILLS = {
    "react", "reactjs", "react.js", "javascript", "typescript",
    "html", "css", "git", "github", "node.js", "nodejs", "express",
    "mongodb", "rest api", "restful", "redux",
}


def _style(name, **kwargs):
    base = getSampleStyleSheet()["Normal"]
    return ParagraphStyle(name, parent=base, **kwargs)


def generate_report(output_path: str = None) -> str:
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"data/ATS_Report_{ts}.pdf"

    os.makedirs("data", exist_ok=True)

    # ── Load data ─────────────────────────────────────────────────────────────
    skills_data    = get_skills_data()          # {skill: count}
    jd_data        = get_jd_data()              # {url: {company, skills}}
    company_skills = get_company_skills()       # {company: {skill: count}}
    all_jobs       = load_data()
    today          = datetime.now().strftime("%Y-%m-%d")

    applied   = [j for j in all_jobs if j.get("status") == "applied"]
    external  = [j for j in all_jobs if j.get("status") == "external"]
    failed    = [j for j in all_jobs if j.get("status") == "flow_failed"]
    today_app = [j for j in applied  if j.get("date") == today]

    sorted_skills = sorted(skills_data.items(), key=lambda x: x[1], reverse=True)
    top30 = sorted_skills[:30]

    # ── PDF setup ─────────────────────────────────────────────────────────────
    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        rightMargin=1.8*cm, leftMargin=1.8*cm,
        topMargin=1.8*cm,   bottomMargin=1.8*cm
    )
    story = []

    # ── Styles ────────────────────────────────────────────────────────────────
    s_title    = _style("T",  fontSize=20, textColor=C_BLUE,  alignment=TA_CENTER, fontName="Helvetica-Bold", spaceAfter=4)
    s_sub      = _style("S",  fontSize=10, textColor=C_GREY,  alignment=TA_CENTER, spaceAfter=14)
    s_h2       = _style("H2", fontSize=13, textColor=C_DARK,  fontName="Helvetica-Bold", spaceBefore=14, spaceAfter=6)
    s_body     = _style("B",  fontSize=9,  textColor=C_DARK,  spaceAfter=3, leading=13)
    s_rec      = _style("R",  fontSize=9,  textColor=colors.HexColor("#1a5276"), spaceAfter=3, leading=13, leftIndent=12)
    s_footer   = _style("F",  fontSize=8,  textColor=C_GREY,  alignment=TA_CENTER, spaceBefore=8)
    s_missing  = _style("M",  fontSize=9,  textColor=C_RED,   spaceAfter=3, leading=13, leftIndent=12)
    s_have     = _style("V",  fontSize=9,  textColor=C_GREEN, spaceAfter=3, leading=13, leftIndent=12)

    def tbl(data, col_widths, header_color=C_BLUE):
        t = Table(data, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0), header_color),
            ("TEXTCOLOR",     (0,0), (-1,0), colors.white),
            ("FONTNAME",      (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_LIGHT, colors.white]),
            ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#d0d0d0")),
            ("TOPPADDING",    (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
            ("LEFTPADDING",   (0,0), (-1,-1), 7),
            ("ALIGN",         (0,0), (-1,-1), "LEFT"),
        ]))
        return t

    # ═══════════════════════════════════════════════════════════════════════════
    # PAGE 1 — Header + Stats + Top Skills
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("ATS Resume Intelligence Report", s_title))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')}  |  "
        f"Abdul Ahad Siddiqui  |  React / Full Stack Developer",
        s_sub))
    story.append(HRFlowable(width="100%", thickness=2, color=C_BLUE))
    story.append(Spacer(1, 10))

    # Stats
    story.append(Paragraph("Application Statistics", s_h2))
    stats = [
        ["Metric", "Count"],
        ["Successfully Applied",    str(len(applied))],
        ["Applied Today",           str(len(today_app))],
        ["External (skipped)",      str(len(external))],
        ["Flow Failed",             str(len(failed))],
        ["Total Jobs Analysed (JD)",str(len(jd_data))],
        ["Total Processed",         str(len(all_jobs))],
    ]
    story.append(tbl(stats, [11*cm, 4*cm]))
    story.append(Spacer(1, 14))

    # Top skills
    story.append(Paragraph("Top Skills Demanded Across All Job Descriptions", s_h2))
    story.append(Paragraph(
        "Extracted from job descriptions of every company visited. "
        "Higher count = more companies want this skill.", s_body))
    story.append(Spacer(1, 6))

    if top30:
        rows = [["#", "Skill / Technology", "Companies Asking", "You Have?"]]
        for i, (skill, cnt) in enumerate(top30, 1):
            have = "✅ Yes" if skill.lower() in YOUR_SKILLS else "❌ No"
            rows.append([str(i), skill.title(), str(cnt), have])
        t = Table(rows, colWidths=[1*cm, 8*cm, 4*cm, 2.5*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND",    (0,0), (-1,0), C_GREEN),
            ("TEXTCOLOR",     (0,0), (-1,0), colors.white),
            ("FONTNAME",      (0,0), (-1,0), "Helvetica-Bold"),
            ("FONTSIZE",      (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS",(0,1), (-1,-1), [C_LIGHT, colors.white]),
            ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#d0d0d0")),
            ("TOPPADDING",    (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
            ("LEFTPADDING",   (0,0), (-1,-1), 7),
            ("ALIGN",         (0,0), (0,-1), "CENTER"),
            ("ALIGN",         (2,0), (2,-1), "CENTER"),
            ("ALIGN",         (3,0), (3,-1), "CENTER"),
        ]))
        story.append(t)
    else:
        story.append(Paragraph("No JD data yet — run the bot to collect job descriptions.", s_body))

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # PAGE 2 — Skills Gap Analysis
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("Skills Gap Analysis", s_h2))
    story.append(HRFlowable(width="100%", thickness=1, color=C_LIGHT))
    story.append(Spacer(1, 6))

    demanded = {s for s, _ in sorted_skills}
    missing  = [s for s in demanded if s.lower() not in YOUR_SKILLS]
    have     = [s for s in demanded if s.lower() in YOUR_SKILLS]

    # Priority missing skills (asked 3+ times)
    priority_missing = [(s, c) for s, c in sorted_skills
                        if s.lower() not in YOUR_SKILLS and c >= 3]
    if priority_missing:
        story.append(Paragraph(
            "LEARN THESE FIRST — High demand, you don't have them yet:", s_body))
        for skill, cnt in priority_missing[:15]:
            story.append(Paragraph(
                f"  ✗  <b>{skill.title()}</b>  — asked by {cnt} companies", s_missing))
        story.append(Spacer(1, 10))

    # Skills you already have
    have_demanded = [(s, c) for s, c in sorted_skills if s.lower() in YOUR_SKILLS]
    if have_demanded:
        story.append(Paragraph("SKILLS YOU HAVE — Make sure these are prominent on your resume:", s_body))
        for skill, cnt in have_demanded[:15]:
            story.append(Paragraph(
                f"  ✓  <b>{skill.title()}</b>  — asked by {cnt} companies", s_have))
        story.append(Spacer(1, 14))

    # ── Resume tips ───────────────────────────────────────────────────────────
    story.append(Paragraph("ATS Resume Optimization Tips", s_h2))
    story.append(HRFlowable(width="100%", thickness=1, color=C_LIGHT))
    story.append(Spacer(1, 6))
    tips = [
        "Use exact skill names from the table above — ATS matches keywords verbatim",
        "Add a 'Technical Skills' section at the very top of your resume",
        "Quantify everything: '1 year React.js | Built 3 production apps'",
        "Mirror the job description language in your resume bullet points",
        "Keep format simple: no tables, columns, or images — ATS can't parse them",
        "Save as PDF for human readers, DOCX for ATS systems",
        "Add GitHub link with pinned repos using the top demanded technologies",
        "For each project, list the exact tech stack used",
        "Include both 'React' and 'React.js' — different ATS systems match differently",
        "Fresher tip: personal projects count as experience — build and deploy them",
    ]
    for tip in tips:
        story.append(Paragraph(f"  ✓  {tip}", s_rec))

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # PAGE 3 — Per-Company Technology Breakdown
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(Paragraph("Per-Company Technology Requirements", s_h2))
    story.append(Paragraph(
        "Technologies extracted from each company's job description. "
        "Use this to tailor your resume for specific companies.", s_body))
    story.append(Spacer(1, 8))

    if company_skills:
        # Sort companies by number of skills demanded
        sorted_companies = sorted(
            company_skills.items(),
            key=lambda x: sum(x[1].values()),
            reverse=True
        )
        for company, skill_counts in sorted_companies[:25]:
            story.append(Paragraph(f"<b>{company}</b>", s_body))
            top_skills_for_co = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)
            skill_str = "  |  ".join(
                f"{s.title()} ({c})" for s, c in top_skills_for_co[:10]
            )
            story.append(Paragraph(f"  {skill_str}", s_rec))
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph(
            "No company data yet — run the bot to collect job descriptions.", s_body))

    story.append(PageBreak())

    # ═══════════════════════════════════════════════════════════════════════════
    # PAGE 4 — Companies Applied To
    # ═══════════════════════════════════════════════════════════════════════════
    if applied:
        story.append(Paragraph("Companies Applied To", s_h2))
        rows = [["Company", "Date", "Time"]]
        for j in sorted(applied,
                        key=lambda x: (x.get("date",""), x.get("time","")),
                        reverse=True):
            rows.append([
                j.get("company", "Unknown")[:45],
                j.get("date", ""),
                j.get("time", "")
            ])
        story.append(tbl(rows, [9.5*cm, 3.5*cm, 2.5*cm]))
        story.append(Spacer(1, 14))

    # Footer
    story.append(HRFlowable(width="100%", thickness=1, color=C_GREY))
    story.append(Paragraph(
        f"Generated by Auto Apply Bot  |  {len(jd_data)} job descriptions analysed  |  "
        f"Good luck! 🚀", s_footer))

    doc.build(story)
    print(f"✅ Report saved: {output_path}")
    return output_path


if __name__ == "__main__":
    path = generate_report()
    print(f"Report: {path}")
    # Try to open it
    import subprocess
    try:
        subprocess.Popen(["start", path], shell=True)
    except Exception:
        pass
