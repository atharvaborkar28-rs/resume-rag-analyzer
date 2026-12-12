import re
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

# ============================================================
# TEXT SAFETY
# ReportLab's built-in Helvetica uses cp1252, so emoji and symbols such as arrows
# render as black boxes. Everything printed goes through safe() first.
# ============================================================

_REPLACEMENTS = {
    "→": "->", "←": "<-", "↔": "<->", "⇒": "=>",
    "✓": "-", "✔": "-", "✗": "x", "✘": "x",
    "\u00a0": " ", "\u200b": "",
}


def safe(text):
    if text is None:
        return ""
    text = str(text)
    for old, new in _REPLACEMENTS.items():
        text = text.replace(old, new)
    # Drop anything Helvetica cannot draw (emoji, non-Latin scripts)
    return text.encode("cp1252", "ignore").decode("cp1252")


def inline(text):
    """Escape for ReportLab markup, then turn **bold** into <b>bold</b>."""
    text = escape(safe(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return text.replace("*", "").replace("\n", "<br/>")


def clean_text(text):
    """Kept for backward compatibility."""
    return inline(text)


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ============================================================
# STYLES
# ============================================================

def build_styles():
    styles = getSampleStyleSheet()

    def add(name, parent, **kw):
        styles.add(ParagraphStyle(name=name, parent=styles[parent], **kw))

    add("ReportTitle", "Title", fontSize=22, leading=27, alignment=TA_CENTER, spaceAfter=12)
    add("Subtitle", "Normal", fontSize=10, leading=14, alignment=TA_CENTER, spaceAfter=16)
    add("CandidateHeading", "Heading1", fontSize=18, leading=22, spaceAfter=6)
    add("SectionHeading", "Heading2", fontSize=14, leading=18, spaceBefore=10, spaceAfter=6)
    add("SubHeading", "Heading3", fontSize=11, leading=14, spaceBefore=6, spaceAfter=3)
    add("BodyCustom", "BodyText", fontSize=9.5, leading=14, spaceAfter=4)
    add("BulletCustom", "BodyText", fontSize=9.5, leading=13, leftIndent=14,
        bulletIndent=3, spaceAfter=2)
    add("SmallText", "BodyText", fontSize=8, leading=11)
    return styles


# ============================================================
# FLOWABLE BUILDERS
# ============================================================

def bullet_list(items, styles, empty_text="None identified."):
    if not items:
        return [Paragraph(inline(empty_text), styles["BodyCustom"])]
    return [Paragraph(inline(i), styles["BulletCustom"], bulletText="\u2022") for i in items]


def markdown_to_flowables(text, styles):
    """Light markdown: headings, bullets, **bold**, plain paragraphs."""
    flow = []
    for raw in str(text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        stripped = line.lstrip("#").strip()
        bold_only = re.fullmatch(r"\*\*(.+?)\*\*:?", stripped)
        is_heading = (
            line.startswith("#")
            or bold_only
            or (stripped.endswith(":") and stripped.upper() == stripped and len(stripped) < 60)
        )
        if is_heading:
            heading = bold_only.group(1) if bold_only else stripped
            flow.append(Paragraph(inline(heading.rstrip(":")), styles["SubHeading"]))
        elif re.match(r"^[-*\u2022]\s+", line):
            flow.append(Paragraph(inline(re.sub(r"^[-*\u2022]\s+", "", line)),
                                  styles["BulletCustom"], bulletText="\u2022"))
        else:
            flow.append(Paragraph(inline(line), styles["BodyCustom"]))
    return flow


def _gaps_from_markdown(md):
    """Fallback when the structured skill_gap list is not available."""
    gaps = []
    for line in str(md or "").splitlines():
        line = line.strip()
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip("|"))]
        if len(cells) >= 3 and cells[0].lower() != "job requirement":
            gaps.append({"job_requirement": cells[0], "resume_evidence": cells[1], "status": cells[2]})
    return gaps


STATUS_COLORS = {
    "strong": colors.HexColor("#d9f2d9"),
    "moderate": colors.HexColor("#fff3cd"),
    "limited": colors.HexColor("#ffe0b3"),
    "not demonstrated": colors.HexColor("#f8d7da"),
}


def skill_gap_table(gaps, styles):
    if not gaps:
        return [Paragraph("No skill gap information available.", styles["BodyCustom"])]

    header = [Paragraph(f"<b>{t}</b>", styles["SmallText"])
              for t in ("Job Requirement", "Resume Evidence", "Status")]
    rows = [header]
    for g in gaps:
        rows.append([
            Paragraph(inline(g.get("job_requirement", "")), styles["SmallText"]),
            Paragraph(inline(g.get("resume_evidence", "")), styles["SmallText"]),
            Paragraph(inline(g.get("status", "")), styles["SmallText"]),
        ])

    table = Table(rows, colWidths=[58 * mm, 80 * mm, 32 * mm], repeatRows=1)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i, g in enumerate(gaps, start=1):
        color = STATUS_COLORS.get(str(g.get("status", "")).strip().lower())
        if color:
            style.append(("BACKGROUND", (2, i), (2, i), color))
    table.setStyle(TableStyle(style))
    return [table, Spacer(1, 8)]


def score_table(ats, semantic, overall, styles):
    data = [
        [Paragraph(f"<b>{t}</b>", styles["SmallText"])
         for t in ("ATS Score", "Semantic Match", "Overall Match")],
        [Paragraph(f"{ats:g}/100", styles["BodyCustom"]),
         Paragraph(f"{semantic:g}%", styles["BodyCustom"]),
         Paragraph(f"{overall:g}%", styles["BodyCustom"])],
    ]
    table = Table(data, colWidths=[55 * mm] * 3)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def summary_table(candidates, styles):
    rows = [[Paragraph(f"<b>{t}</b>", styles["SmallText"])
             for t in ("Rank", "Candidate", "Overall %", "ATS /100", "Semantic %")]]
    for i, c in enumerate(candidates, 1):
        rows.append([
            Paragraph(str(i), styles["SmallText"]),
            Paragraph(inline(c.get("name", "Unknown Candidate")), styles["SmallText"]),
            Paragraph(f"{_num(c.get('overall')):g}", styles["SmallText"]),
            Paragraph(f"{_num(c.get('ats')):g}", styles["SmallText"]),
            Paragraph(f"{_num(c.get('semantic')):g}", styles["SmallText"]),
        ])
    table = Table(rows, colWidths=[15 * mm, 70 * mm, 28 * mm, 28 * mm, 28 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return table


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(18 * mm, 10 * mm, "AI-generated screening support. A person should make the final decision.")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


# ============================================================
# MAIN
# ============================================================

def generate_report(candidate_results, jd_analysis=""):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Resume AI Screening Report",
        author="Resume AI Screening",
    )
    styles = build_styles()
    story = []

    story.append(Paragraph("Resume AI Screening Report", styles["ReportTitle"]))
    story.append(Paragraph(
        f"AI-powered candidate screening and resume analysis &nbsp;|&nbsp; {date.today():%d %b %Y}",
        styles["Subtitle"],
    ))

    if len(candidate_results) > 1:
        story.append(Paragraph("Ranking Summary", styles["SectionHeading"]))
        story.append(summary_table(candidate_results, styles))
        story.append(Spacer(1, 12))

    if jd_analysis:
        story.append(Paragraph("Job Profile", styles["SectionHeading"]))
        story.extend(markdown_to_flowables(jd_analysis, styles))
        story.append(Spacer(1, 12))

    for index, candidate in enumerate(candidate_results, start=1):
        if index > 1:
            story.append(PageBreak())

        name = candidate.get("name") or "Unknown Candidate"
        file_name = candidate.get("file_name") or "Unknown Resume"
        ats = _num(candidate.get("ats"))
        semantic = _num(candidate.get("semantic"))
        overall = _num(candidate.get("overall"))

        # Prefer the structured analysis; fall back to the formatted markdown strings
        analysis = candidate.get("full_analysis") or {}
        ats_data = analysis.get("ats") or candidate.get("ats_result") or {}
        keywords = analysis.get("keywords") or {}
        improvement = analysis.get("improvement") or {}
        gaps = analysis.get("skill_gap") or _gaps_from_markdown(candidate.get("skill_gap"))

        story.append(Paragraph(f"Candidate: {inline(name)}", styles["CandidateHeading"]))
        story.append(Paragraph(f"Resume: {inline(file_name)}", styles["SmallText"]))
        story.append(Spacer(1, 10))
        story.append(score_table(ats, semantic, overall, styles))
        story.append(Spacer(1, 12))

        # ATS analysis
        story.append(Paragraph("ATS Analysis", styles["SectionHeading"]))
        if isinstance(ats_data, dict) and ats_data:
            story.append(Paragraph("Strengths", styles["SubHeading"]))
            story.extend(bullet_list(ats_data.get("strengths"), styles, "No strengths identified."))
            story.append(Paragraph("Missing / Not Demonstrated Skills", styles["SubHeading"]))
            story.extend(bullet_list(
                ats_data.get("missing_skills") or ats_data.get("missing"), styles,
                "No major gaps identified."))
            story.append(Paragraph("Recommendations", styles["SubHeading"]))
            story.extend(bullet_list(ats_data.get("recommendations"), styles,
                                     "No recommendations available."))
        else:
            story.append(Paragraph(inline(ats_data or "No ATS analysis available."), styles["BodyCustom"]))

        # Keywords
        story.append(Paragraph("Keyword Match", styles["SectionHeading"]))
        if keywords:
            story.append(Paragraph("Matched Keywords", styles["SubHeading"]))
            story.extend(bullet_list(keywords.get("matched"), styles,
                                     "No strong keyword matches identified."))
            story.append(Paragraph("Not Demonstrated Keywords", styles["SubHeading"]))
            story.extend(bullet_list(keywords.get("not_demonstrated"), styles,
                                     "No additional keywords identified."))
        else:
            story.extend(markdown_to_flowables(candidate.get("keywords") or "No information available.", styles))

        # Skill gap
        story.append(Paragraph("Skill Gap Analysis", styles["SectionHeading"]))
        story.extend(skill_gap_table(gaps, styles))

        # Improvement
        story.append(Paragraph("Resume Improvement Recommendations", styles["SectionHeading"]))
        if improvement:
            for title, key in (("High Priority", "high_priority"),
                               ("Medium Priority", "medium_priority"),
                               ("Good to Have", "good_to_have")):
                story.append(Paragraph(title, styles["SubHeading"]))
                story.extend(bullet_list(improvement.get(key), styles, "None identified."))
        else:
            story.extend(markdown_to_flowables(candidate.get("improvement") or "No information available.", styles))

        # Summary
        story.append(Paragraph("Screening Summary", styles["SectionHeading"]))
        if overall >= 80:
            summary = ("Strong overall alignment with the target job. The resume demonstrates "
                       "a high level of compatibility with the job requirements.")
        elif overall >= 60:
            summary = ("Moderate overall alignment with the target job. The candidate demonstrates "
                       "relevant capabilities, but some requirements may need stronger evidence.")
        else:
            summary = ("Limited overall alignment with the target job. Several requirements may need "
                       "stronger evidence or better representation on the resume.")
        story.append(Paragraph(inline(summary), styles["BodyCustom"]))
        story.append(Spacer(1, 10))

        story.append(Paragraph(
            "Note: 'Not demonstrated on the resume' means the skill or requirement was not clearly "
            "shown in the provided resume. It does not mean the candidate does not possess the skill. "
            "Scores are produced by an AI model and an embedding model and should support, "
            "not replace, a human review.",
            styles["SmallText"],
        ))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buffer.seek(0)
    return buffer.getvalue()