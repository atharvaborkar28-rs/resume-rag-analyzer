import pandas as pd
import streamlit as st

from config import MAX_RESUMES
from utils.pdf_extraction import extract_text
from utils.chunking import split_text
from utils.embeddings import build_shared_vector_store
from utils.candidate_ranking import extract_candidate_name
from utils.db import (
    get_history_summary,
    get_screening_candidates,
    delete_screening,
    delete_screening_history,
)
from utils.ui import page_header, reset_results

MAX_FILE_MB = 5
MIN_TEXT_CHARS = 200     # below this the PDF is almost certainly a scan

page_header(
    "📄 Upload Resumes",
    f"Upload up to {MAX_RESUMES} PDF resumes. They are extracted, chunked and "
    "indexed so they can be screened and searched.",
)

# ---------------------------------------------------------
# Upload
# ---------------------------------------------------------
with st.container(border=True):
    uploaded = st.file_uploader(
        "Choose resume PDF files",
        type=["pdf"],
        accept_multiple_files=True,
        help=f"Maximum {MAX_RESUMES} PDFs, {MAX_FILE_MB} MB each.",
    )

    # Drop exact duplicates (same name and size)
    seen, files = set(), []
    for f in uploaded or []:
        if (f.name, f.size) not in seen:
            seen.add((f.name, f.size))
            files.append(f)

    ready = bool(files)

    if len(files) > MAX_RESUMES:
        st.error(f"You selected {len(files)} resumes. The maximum is {MAX_RESUMES}.")
        ready = False

    too_big = [f.name for f in files if f.size > MAX_FILE_MB * 1024 * 1024]
    if too_big:
        st.error(f"Over {MAX_FILE_MB} MB: {', '.join(too_big)}")
        ready = False

    if files and ready:
        st.caption(f"{len(files)} resume(s) selected")

    process = st.button(
        "⚙️ Process Resumes",
        type="primary",
        use_container_width=True,
        disabled=not ready,
    )

# ---------------------------------------------------------
# Process
# ---------------------------------------------------------
if process:
    processed = []

    with st.status("Processing resumes...", expanded=True) as status:
        for i, file in enumerate(files, 1):
            st.write(f"({i}/{len(files)}) {file.name}")
            try:
                text = extract_text(file)

                if not text or len(text.strip()) < MIN_TEXT_CHARS:
                    st.warning(
                        f"{file.name}: almost no text found. Scanned PDFs need OCR "
                        "and are not supported yet."
                    )
                    continue

                chunks = split_text(text)
                vector_store = build_shared_vector_store(chunks)   # one store per resume
                name = extract_candidate_name(text, file.name)

                processed.append({
                    "file_name": file.name,
                    "name": name,
                    "text": text,
                    "chunks": chunks,
                    "vector_store": vector_store,
                })
            except Exception as e:
                st.error(f"Could not process {file.name}: {e}")

        status.update(
            label=f"{len(processed)} of {len(files)} resume(s) processed",
            state="complete" if processed else "error",
            expanded=False,
        )

    st.session_state.resume_data = processed
    reset_results()          # old rankings and chats belonged to the old resumes

# ---------------------------------------------------------
# Processed candidates
# ---------------------------------------------------------
resumes = st.session_state.get("resume_data", [])

if resumes:
    st.subheader("Processed candidates")
    st.caption("The name is detected by AI. Edit it if it is wrong.")

    for i, resume in enumerate(resumes):
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 4, 1])

            with c1:
                edited = st.text_input(
                    "Candidate name",
                    value=resume["name"],
                    key=f"name_{i}_{resume['file_name']}",
                    label_visibility="collapsed",
                )
                resume["name"] = edited.strip() or resume["name"]

            with c2:
                st.caption(
                    f"📄 {resume['file_name']}  \n"
                    f"🧩 {len(resume['chunks'])} chunks · "
                    f"{len(resume['text']):,} characters · ✅ ready"
                )

            with c3:
                if st.button("Remove", key=f"rm_{i}", use_container_width=True):
                    resumes.pop(i)
                    reset_results()
                    st.rerun()

    if st.button("Continue to Job Analysis →", type="primary", use_container_width=True):
        st.switch_page("pages/job_analysis.py")
else:
    st.info("No resumes processed yet. Upload PDFs above to begin.")

# ---------------------------------------------------------
# Past screenings (scores only, never the resumes themselves)
# ---------------------------------------------------------
user_id = st.session_state.get("user_id")

if user_id:
    st.divider()
    st.subheader("🕘 Past screenings")

    try:
        history = get_history_summary(user_id)
    except Exception as e:
        history = []
        st.caption(f"History is unavailable right now: {e}")

    if not history:
        st.caption(
            "Screenings you run are saved here: the job role, candidate names and scores. "
            "Resume files and text are not stored."
        )

    for h in history:
        when = f"{str(h['created_at'])[:16]} UTC"
        if h["top_name"] and h["top_score"] is not None:
            top = f"{h['top_name']} ({h['top_score']:.0f}%)"
        else:
            top = "-"
        title = f"{when} · {h['job_role'] or 'Other'} · {h['n_candidates']} candidate(s) · top: {top}"

        with st.expander(title):
            rows = get_screening_candidates(h["id"], user_id)
            st.dataframe(
                pd.DataFrame([
                    {
                        "Candidate": r["name"],
                        "File": r["resume_filename"],
                        "Overall %": r["overall_score"],
                        "ATS /100": r["ats_score"],
                        "Semantic %": r["semantic_score"],
                    }
                    for r in rows
                ]),
                hide_index=True,
                use_container_width=True,
            )
            if st.button("Delete this screening", key=f"del_{h['id']}"):
                delete_screening(h["id"], user_id)
                st.rerun()

    if history:
        with st.expander("Delete all my history"):
            confirm = st.checkbox(
                "Yes, permanently delete all my saved screenings",
                key="confirm_delete_all",
            )
            if st.button("Delete all", type="primary", disabled=not confirm):
                delete_screening_history(user_id)
                st.rerun()
