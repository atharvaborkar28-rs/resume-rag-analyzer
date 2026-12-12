import os

import streamlit as st
from dotenv import load_dotenv

from utils.auth import login_user

load_dotenv()
# Set SHOW_DEMO_LOGIN=false in .env when real users can reach the app
SHOW_DEMO = os.getenv("SHOW_DEMO_LOGIN", "true").lower() == "true"

_, center, _ = st.columns([1, 1.4, 1])

with center:
    st.markdown("# 🤖 Resume AI")
    st.caption("AI-powered resume screening & candidate intelligence")

    with st.container(border=True):
        st.subheader("Sign in")

        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button(
                "Sign in", type="primary", use_container_width=True
            )

        if submitted:
            if not username.strip() or not password:
                st.error("Enter both username and password.")
            else:
                with st.spinner("Signing in..."):
                    user_id = login_user(username.strip(), password)
                if user_id:
                    st.session_state.logged_in = True
                    st.session_state.user_id = user_id
                    st.session_state.username = username.strip()
                    st.rerun()      # app.py now builds the logged-in navigation
                else:
                    st.error("Invalid username or password.")

    if SHOW_DEMO:
        st.caption("Demo login: `admin` / `admin123`")