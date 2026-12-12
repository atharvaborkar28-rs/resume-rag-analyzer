import streamlit as st

from utils.session import init_session_state
from utils.ui import inject_css, sidebar_progress

st.set_page_config(page_title="Resume AI Screening", page_icon="🤖", layout="wide")
init_session_state()
inject_css()

if st.session_state.get("logged_in", False):
    pg = st.navigation({
        "Resume AI": [
            st.Page("pages/dashboard.py", title="Dashboard", icon="📊", default=True),
            st.Page("pages/job_analysis.py", title="Job Analysis", icon="💼"),
            st.Page("pages/results.py", title="Results", icon="🏆"),
        ]
    })

    with st.sidebar:
        
        sidebar_progress()
        st.divider()
        st.caption(f"Signed in as **{st.session_state.get('username', 'user')}**")
        if st.button("Logout", use_container_width=True):
            # Resumes are personal data: wipe the whole session, not just part of it
            st.session_state.clear()
            st.rerun()
else:
    pg = st.navigation([st.Page("pages/login.py", title="Login", icon="🔐")])

pg.run()