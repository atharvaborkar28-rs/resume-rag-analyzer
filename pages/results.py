import hashlib

import pandas as pd
import streamlit as st

from utils.ats import (
    complete_candidate_analysis,
    calculate_overall_match,
)
from utils.embeddings import calculate_semantic_similarity
from utils.candidate_ranking import rank_candidates
from utils.rag import answer_question_with_sources
from utils.pdf_report import generate_report
from utils.db import save_screening
from utils.ui import page_header, show_chips, status_label, score_band

SUGGESTIONS = [
    ("Summary", "Give a 4-bullet summary of this candidate's background, skills, experience and projects."),
    ("Projects", "What projects are listed in the resume?"),
    ("Tech stack", "Which tools and technologies does the candidate use?"),
    ("Experience", "Summarize the candidate's work experience."),
]


# ============================================================
# HELPERS
# ============================================================

def cell(value):
    """Keep LLM text from breaking markdown tables."""
    return str(value).replace("|", "\\|").replace("\n", " ")


def bullets(items, empty_text):
    if not items:
        return f"- {empty_text}"
    return "\n".join(f"- {item}" for item in items)


def format_keywords(analysis):
    data = analysis.get("keywords", {})
    return (
        "## Matched Keywords\n"
        + bullets(data.get("matched", []), "No strong keyword matches identified.")
        + "\n\n## Not Demonstrated Keywords\n"
        + bullets(data.get("not_demonstrated", []), "No additional keywords identified.")
    )


def format_skill_gap(analysis):
    text = "| Job Requirement | Resume Evidence | Status |\n|---|---|---|\n"
    for gap in analysis.get("skill_gap", []):
        text += (
            f"| {cell(gap.get('job_requirement', ''))} "
            f"| {cell(gap.get('resume_evidence', ''))} "
            f"| {cell(status_label(gap.get('status', '')))} |\n"
        )
    return text


def format_improvement(analysis):
    data = analysis.get("improvement", {})
    return (
        "## High Priority\n"
        + bullets(data.get("high_priority", []), "No high priority improvements identified.")
        + "\n\n## Medium Priority\n"
        + bullets(data.get("medium_priority", []), "No medium priority improvements identified.")
        + "\n\n## Good to Have\n"
        + bullets(data.get("good_to_have", []), "No additional improvements identified.")
    )


def candidate_key(candidate):
    """Stable per-candidate key (file name, so two people with the same name never collide)."""
    return candidate.get("file_name") or candidate["name"]


def run_screening(resumes, jd):
    results, failed = [], []
    progress = st.progress(0.0, text="Starting analysis...")

    for idx, resume in enumerate(resumes, 1):
        progress.progress(
            (idx - 1) / len(resumes),
            text=f"Analyzing {resume['name']} ({idx}/{len(resumes)})...",
        )
        try:
            # One Gemini call per candidate (cached for identical resume + JD)
            analysis = complete_candidate_analysis(resume["text"], jd)

            if analysis.get("error"):
                failed.append((resume["name"], analysis["error"]))
                continue

            ats_result = analysis.get("ats", {})
            ats_score = ats_result.get("score", 0)

            # No Gemini call here
            semantic = calculate_semantic_similarity(resume["text"], jd)
            overall = calculate_overall_match(ats_score, semantic)

            results.append({
                "name": resume["name"],
                "file_name": resume["file_name"],
                "text": resume["text"],

                "ats": ats_score,
                "semantic": semantic,
                "overall": overall,

                "ats_result": ats_result,
                "keywords": format_keywords(analysis),
                "skill_gap": format_skill_gap(analysis),
                "improvement": format_improvement(analysis),

                "full_analysis": analysis,

                # Needed for RAG
                "vector_store": resume["vector_store"],
            })
        except Exception as e:
            failed.append((resume["name"], str(e)))

    progress.progress(1.0, text="Done")
    progress.empty()
    return results, failed


def save_to_history(ranked, jd):
    """Store scores (not resume text) so past screenings show on the Dashboard."""
    user_id = st.session_state.get("user_id")
    if not user_id:
        return

    # Re-running with identical results should not create duplicate history entries
    signature = hashlib.sha256(
        (jd + "|" + "|".join(f"{c['file_name']}:{c['overall']}" for c in ranked)).encode("utf-8")
    ).hexdigest()
    if st.session_state.get("last_saved_signature") == signature:
        return

    try:
        save_screening(user_id, st.session_state.get("job_role") or "Other", jd, ranked)
        st.session_state.last_saved_signature = signature
    except Exception as e:
        st.warning(f"Could not save this screening to your history: {e}")


def render_bullets(items, empty_text):
    if not items:
        st.caption(empty_text)
        return
    for item in items:
        st.write(f"• {item}")


# ============================================================
# PAGE
# ============================================================

page_header("🏆 AI Screening & Results", "Rank candidates, see why, and ask questions about each resume.")

resumes = st.session_state.get("resume_data", [])
jd = st.session_state.get("job_description", "")

if not resumes or not jd:
    st.warning("Upload resumes and analyze a job description first.")
    a, b = st.columns(2)
    with a:
        st.page_link("pages/dashboard.py", label="Upload resumes", icon="📊")
    with b:
        st.page_link("pages/job_analysis.py", label="Analyze job description", icon="💼")
    st.stop()

has_results = bool(st.session_state.get("analysis_results"))

if st.button(
    "Re-run AI Screening" if has_results else "Run Complete AI Screening",
    type="primary",
    use_container_width=True,
):
    results, failed = run_screening(resumes, jd)
    st.session_state.failed_candidates = failed

    if results:
        ranked = rank_candidates(results)
        st.session_state.analysis_results = ranked
        st.session_state.screened_jd = jd
        st.session_state.chat_histories = {}     # old chats belong to old results
        st.session_state.reports = {}
        save_to_history(ranked, jd)

results = st.session_state.get("analysis_results", [])

for name, error in st.session_state.get("failed_candidates", []):
    st.warning(f"Could not analyze **{name}**: {error}")

if results and st.session_state.get("screened_jd") not in (None, jd):
    st.info("The job description changed since the last screening. Re-run to refresh the results.")

if not results:
    st.info("Click the button above to screen your candidates.")
    st.stop()


# ============================================================
# RANKING
# ============================================================

best = results[0]

with st.container(border=True):
    left, right = st.columns([4, 1])
    with left:
        st.markdown(f"#### 🥇 Top match: {best['name']}")
        st.caption(
            f"{score_band(best['overall'])} alignment with the role. "
            "Screening support only: the final decision is yours."
        )
    right.metric("Overall", f"{best['overall']}%")

df = pd.DataFrame([
    {
        "Rank": i,
        "Candidate": c["name"],
        "Overall %": c["overall"],
        "ATS /100": c["ats"],
        "Semantic %": c["semantic"],
    }
    for i, c in enumerate(results, 1)
])

st.dataframe(
    df,
    hide_index=True,
    use_container_width=True,
    column_config={
        "Overall %": st.column_config.ProgressColumn("Overall", min_value=0, max_value=100, format="%.1f"),
        "ATS /100": st.column_config.ProgressColumn("ATS", min_value=0, max_value=100, format="%.1f"),
        "Semantic %": st.column_config.ProgressColumn("Semantic", min_value=0, max_value=100, format="%.1f"),
    },
)

dl, chart = st.columns([1, 3])
with dl:
    st.download_button(
        "📥 Ranking (CSV)",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="candidate_ranking.csv",
        mime="text/csv",
        use_container_width=True,
    )

if len(results) > 1:
    with st.expander("📊 Compare scores"):
        st.bar_chart(df.set_index("Candidate")[["Overall %", "ATS /100", "Semantic %"]])


# ============================================================
# CANDIDATE DETAIL
# ============================================================

st.divider()

selected = st.selectbox(
    "Candidate",
    range(len(results)),
    format_func=lambda i: f"#{i + 1}  {results[i]['name']}",
)
candidate = results[selected]
key = candidate_key(candidate)
analysis = candidate.get("full_analysis", {})

avg = lambda field: sum(c[field] for c in results) / len(results)
multi = len(results) > 1

m1, m2, m3 = st.columns(3)
m1.metric("Overall match", f"{candidate['overall']}%",
          delta=f"{candidate['overall'] - avg('overall'):+.1f} vs average" if multi else None)
m2.metric("ATS", f"{candidate['ats']}/100",
          delta=f"{candidate['ats'] - avg('ats'):+.1f} vs average" if multi else None)
m3.metric("Semantic match", f"{candidate['semantic']}%",
          delta=f"{candidate['semantic'] - avg('semantic'):+.1f} vs average" if multi else None)

tab_overview, tab_skills, tab_improve, tab_chat, tab_report = st.tabs(
    ["Overview", "Skills", "Improve", "Chat", "Report"]
)

# ---------------- Overview ----------------
with tab_overview:
    ats_data = candidate.get("ats_result", {})
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("#### 💪 Strengths")
        render_bullets(ats_data.get("strengths", []), "No strengths identified.")
    with col_b:
        st.markdown("#### 🧩 Not demonstrated")
        render_bullets(ats_data.get("missing_skills", []), "No major gaps identified.")
    st.markdown("#### 🎯 Recommendations")
    render_bullets(ats_data.get("recommendations", []), "No recommendations available.")

# ---------------- Skills ----------------
with tab_skills:
    keywords = analysis.get("keywords", {})
    st.markdown("#### ✅ Matched keywords")
    show_chips(keywords.get("matched", []), "good", "No strong keyword matches identified.")
    st.markdown("#### ❌ Not demonstrated")
    show_chips(keywords.get("not_demonstrated", []), "bad", "No additional keywords identified.")

    st.markdown("#### 📊 Requirement by requirement")
    gaps = analysis.get("skill_gap", [])
    if gaps:
        counts = {}
        for g in gaps:
            label = str(g.get("status", "")).strip() or "Unknown"
            counts[label] = counts.get(label, 0) + 1
        st.caption(" · ".join(f"{status_label(k)}: {v}" for k, v in counts.items()))
    st.markdown(candidate["skill_gap"])

# ---------------- Improve ----------------
with tab_improve:
    improvement = analysis.get("improvement", {})
    st.markdown("#### 🔴 High priority")
    render_bullets(improvement.get("high_priority", []), "None identified.")
    st.markdown("#### 🟡 Medium priority")
    render_bullets(improvement.get("medium_priority", []), "None identified.")
    st.markdown("#### 🟢 Good to have")
    render_bullets(improvement.get("good_to_have", []), "None identified.")

# ---------------- Chat (separate history per candidate, with sources) ----------------
with tab_chat:
    histories = st.session_state.setdefault("chat_histories", {})
    # entries: ("You", question) or ("AI", answer, sources)
    history = histories.setdefault(key, [])

    st.caption(f"Answers come only from {candidate['name']}'s resume.")

    chat_box = st.container()          # history renders here, above the input

    cols = st.columns(len(SUGGESTIONS))
    pending = None
    for col, (label, question) in zip(cols, SUGGESTIONS):
        if col.button(label, key=f"sug_{label}_{key}", use_container_width=True):
            pending = question

    query = st.chat_input("Ask something about this resume...") or pending

    if query:
        with st.spinner("Searching the resume..."):
            answer, sources = answer_question_with_sources(
                query,
                candidate["vector_store"],
                history=[(e[0], e[1]) for e in history],   # earlier turns only
            )
        history.append(("You", query))
        history.append(("AI", answer, sources))

    with chat_box:
        if not history:
            st.caption("No questions yet. Try a suggestion below.")
        for entry in history:
            role, message = entry[0], entry[1]
            sources = entry[2] if len(entry) > 2 else []
            with st.chat_message("user" if role == "You" else "assistant"):
                st.write(message)
                if sources:
                    with st.expander(f"📎 Sources from the resume ({len(sources)} passages)"):
                        st.caption("These are the exact resume passages the AI was given for this answer.")
                        for i, passage in enumerate(sources, 1):
                            st.caption(f"Passage {i}")
                            st.text(passage)      # plain text: nothing from the resume is rendered as markup

# ---------------- Report (PDF built once per candidate) ----------------
with tab_report:
    reports = st.session_state.setdefault("reports", {})

    if key not in reports:
        try:
            reports[key] = generate_report(
                [candidate],
                st.session_state.get("jd_analysis", ""),
            )
        except Exception as e:
            st.error(f"Could not generate the PDF report: {e}")

    if key in reports:
        st.write("A formatted report with scores, skill gap and recommendations.")
        safe_name = candidate["name"].replace(" ", "_")
        st.download_button(
            "📥 Download Candidate PDF",
            data=reports[key],
            file_name=f"{safe_name}_Resume_Report.pdf",
            mime="application/pdf",
            type="primary",
        )
