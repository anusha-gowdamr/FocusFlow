import streamlit as st
from storage import ensure_storage, load_users, get_user_data
from auth import (
    SECURITY_QUESTIONS,
    register_user,
    authenticate_user,
    get_security_question,
    reset_password_with_security,
)
from styles import apply_custom_css
from pages_core import (
    render_dashboard,
    render_task_management,
    render_smart_scheduler,
    render_time_tracking,
    render_rescheduling,
    render_study_timer,
    render_planner_calendar,
)
from pages_advanced import (
    render_reminders_exams,
    render_reports_insights,
    render_rewards,
)

st.set_page_config(
    page_title="FocusFlow — Student Study & Task Planner",
    page_icon="🎓",
    layout="wide",
)

ensure_storage()

# Initialize Session State
if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False
if "attempt_state" not in st.session_state:
    st.session_state.attempt_state = {"count": 0, "locked_until": 0}
if "nav_page" not in st.session_state:
    st.session_state.nav_page = "Dashboard"

apply_custom_css(st.session_state.dark_mode)


def render_auth_page():
    """Opening page: Login, Sign Up, and Forgot Password."""
    _, center_col, _ = st.columns([1, 1.4, 1])
    with center_col:
        st.markdown(
            """
            <div class="ff-hero" style="text-align:center;">
                <h1>🎓 FocusFlow</h1>
                <p style="margin-top:0.4rem;">Plan smarter, stay consistent, and master your study goals.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_login, tab_signup, tab_forgot = st.tabs(["🔐 Login", "✨ Sign Up", "🔑 Forgot Password"])

        # --- LOGIN TAB ---
        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submit_login = st.form_submit_button("Log In to FocusFlow", type="primary", use_container_width=True)

                if submit_login:
                    ok, msg, clean_user = authenticate_user(
                        username, password, st.session_state.attempt_state
                    )
                    if ok:
                        st.session_state.logged_in_user = clean_user
                        st.session_state.nav_page = "Dashboard"
                        st.rerun()
                    else:
                        st.error(msg)

        # --- SIGN UP TAB ---
        with tab_signup:
            with st.form("signup_form"):
                new_user = st.text_input("Choose a Username")
                new_pass = st.text_input("Create Password (min 6 chars)", type="password")
                conf_pass = st.text_input("Confirm Password", type="password")
                sec_q = st.selectbox("Choose a Security Question", SECURITY_QUESTIONS)
                sec_a = st.text_input("Your Security Answer (used to recover password)")
                submit_signup = st.form_submit_button("Create Student Account", type="primary", use_container_width=True)

                if submit_signup:
                    ok, msg = register_user(new_user, new_pass, conf_pass, sec_q, sec_a)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

        # --- FORGOT PASSWORD TAB ---
        with tab_forgot:
            lookup_user = st.text_input("Enter your Username", key="fp_username")
            if lookup_user.strip():
                question = get_security_question(lookup_user)
                if not question:
                    st.warning("No account found with that username.")
                else:
                    st.info(f"**Security Question:** {question}")
                    with st.form("reset_pw_form"):
                        ans = st.text_input("Your Answer")
                        npw = st.text_input("New Password (min 6 chars)", type="password")
                        cpw = st.text_input("Confirm New Password", type="password")
                        if st.form_submit_button("Reset Password", type="primary", use_container_width=True):
                            ok, msg = reset_password_with_security(
                                lookup_user, ans, npw, cpw, st.session_state.attempt_state
                            )
                            if ok:
                                st.success(msg)
                            else:
                                st.error(msg)


# ---------------------------------------------------------
# MAIN ROUTING
# ---------------------------------------------------------
if not st.session_state.logged_in_user:
    render_auth_page()
else:
    username = st.session_state.logged_in_user
    users = load_users()
    if username not in users:
        st.session_state.logged_in_user = None
        st.rerun()

    display_name = users[username].get("display_name", username)
    user_data = get_user_data(username)

    with st.sidebar:
        st.markdown("## 🎓 FocusFlow")
        st.caption(f"Signed in as **{display_name}**")

        dark_toggle = st.toggle("🌙 Dark Mode", value=st.session_state.dark_mode)
        if dark_toggle != st.session_state.dark_mode:
            st.session_state.dark_mode = dark_toggle
            st.rerun()

        st.divider()

        pages = [
            "Dashboard",
            "Task Management",
            "Smart Scheduler",
            "Time Tracking",
            "Rescheduling",
            "Study Timer",
            "Daily Planner & Calendar",
            "Reminders & Exams",
            "Reports & Insights",
            "Rewards",
        ]
        current_idx = pages.index(st.session_state.nav_page) if st.session_state.nav_page in pages else 0
        selected = st.radio("Navigation", pages, index=current_idx)
        st.session_state.nav_page = selected

        st.divider()
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.logged_in_user = None
            st.rerun()

    # Route to selected page
    page = st.session_state.nav_page
    if page == "Dashboard":
        render_dashboard(username, display_name, user_data, st.session_state.dark_mode)
    elif page == "Task Management":
        render_task_management(username, user_data)
    elif page == "Smart Scheduler":
        render_smart_scheduler(user_data)
    elif page == "Time Tracking":
        render_time_tracking(username, user_data)
    elif page == "Rescheduling":
        render_rescheduling(username, user_data)
    elif page == "Study Timer":
        render_study_timer(username, user_data)
    elif page == "Daily Planner & Calendar":
        render_planner_calendar(user_data)
    elif page == "Reminders & Exams":
        render_reminders_exams(username, user_data)
    elif page == "Reports & Insights":
        render_reports_insights(user_data)
    elif page == "Rewards":
        render_rewards(user_data)