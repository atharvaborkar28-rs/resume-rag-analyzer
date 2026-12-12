import streamlit as st

def init_session_state():
    defaults = {
        "logged_in": False,
        "user_id": None,
        "resume_data": [],
        "job_description": "",
        "jd_analysis": None,
        "job_role": None,
        "analysis_results": [],
        "chat_history": [],
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
