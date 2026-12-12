import streamlit as st

from utils.ats import analyze_job_description, detect_job_role
from utils.ui import page_header

page_header("💼 Job Analysis", "Define the target role before screening candidates.")

has_resumes = bool(st.session_state.get("resume_data"))

if not has_resumes:
    st.info("Upload and process resumes on the Dashboard to start screening. "
            "You can still analyze the job description now.")
    st.page_link("pages/dashboard.py", label="Go to Dashboard", icon="📊")

with st.container(border=True):
    jd = st.text_area(
        "Paste Job Description",
        value=st.session_state.get("job_description", ""),
        height=280,
        placeholder="Paste the complete job description here...",
    )

    if jd.strip() and st.session_state.get("jd_analysis") \
            and jd.strip() != st.session_state.get("job_description", ""):
        st.caption("✏️ Job description edited. Click Analyze to refresh the analysis.")

    if st.button("Analyze Job Description", type="primary", use_container_width=True):
        if not jd.strip():
            st.error("Please enter a job description.")
        else:
            with st.spinner("Analyzing job description..."):
                analysis = analyze_job_description(jd)
                role = detect_job_role(jd)

            if analysis.startswith("⚠️"):
                st.error(analysis)
            else:
                st.session_state.job_description = jd.strip()
                st.session_state.jd_analysis = analysis
                st.session_state.job_role = role

if st.session_state.get("jd_analysis"):
    with st.container(border=True):
        left, right = st.columns([1, 4])
        left.metric("Job category", st.session_state.get("job_role") or "Other")
        with right:
            st.markdown("#### 🎯 Requirements")
            st.markdown(st.session_state.jd_analysis)

if st.session_state.get("job_description"):
    if st.button(
        "Start AI Screening →",
        type="primary",
        use_container_width=True,
        disabled=not has_resumes,
    ):
        # Save whatever is in the box, even if Analyze was not clicked again
        st.session_state.job_description = jd.strip() or st.session_state.job_description
        st.switch_page("pages/results.py")
    if not has_resumes:
        st.caption("Process at least one resume first.")