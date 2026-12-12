"""Shared UI helpers so every page looks and behaves the same."""
import html

import streamlit as st

CSS = """
.block-container { padding-top: 2.2rem; max-width: 1200px; }
.chip {
    display: inline-block; padding: 2px 12px; margin: 3px 6px 3px 0;
    border-radius: 999px; font-size: 0.82rem; border: 1px solid;
}
.chip-good    { background: rgba(34,197,94,.14);  border-color: rgba(34,197,94,.55); }
.chip-bad     { background: rgba(239,68,68,.12);  border-color: rgba(239,68,68,.50); }
.chip-neutral { background: rgba(148,163,184,.14); border-color: rgba(148,163,184,.45); }
"""

STATUS_EMOJI = {
    "strong": "🟢",
    "moderate": "🟡",
    "limited": "🟠",
    "not demonstrated": "🔴",
}

# Session keys that belong to one screening run
_RESULT_KEYS = (
    "analysis_results", "chat_histories", "reports",
    "failed_candidates", "screened_jd",
)


def inject_css():
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def esc(value):
    return html.escape(str(value))


def page_header(title, subtitle=""):
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def chips_html(items, kind="neutral", empty="None identified"):
    """All text is escaped, so resume or LLM content can never inject markup."""
    if not items:
        return f"<span style='opacity:.6'>{esc(empty)}</span>"
    return "".join(f'<span class="chip chip-{kind}">{esc(i)}</span>' for i in items)


def show_chips(items, kind="neutral", empty="None identified"):
    st.markdown(chips_html(items, kind, empty), unsafe_allow_html=True)


def status_label(status):
    status = str(status or "").strip()
    emoji = STATUS_EMOJI.get(status.lower(), "⚪")
    return f"{emoji} {status}" if status else emoji


def score_band(overall):
    """Same thresholds as the PDF summary."""
    if overall >= 80:
        return "Strong"
    if overall >= 60:
        return "Moderate"
    return "Limited"


def reset_results():
    """Call whenever resumes change, so old rankings and chats never outlive their inputs."""
    st.session_state["analysis_results"] = []
    for key in _RESULT_KEYS[1:]:
        st.session_state.pop(key, None)


def sidebar_progress():
    s = st.session_state
    steps = [
        ("Upload resumes", bool(s.get("resume_data"))),
        ("Analyze job description", bool(s.get("jd_analysis"))),
        ("Run AI screening", bool(s.get("analysis_results"))),
    ]
    st.markdown("**Progress**")
    for label, done in steps:
        st.markdown(f"{'✅' if done else '⬜'} {label}")