"""Streamlit app for the Stalled Application Recovery Assistant (one app, four roles).

Run: venv\\Scripts\\python.exe -m streamlit run app.py   (from the project folder)
Synthetic data only. Three roles: Citizen, Case Worker, Supervisor. The role of the chosen
user is always read from the database, and every page checks it again in its backend.
"""

import sqlite3

import streamlit as st

from src import auth, bootstrap, citizen_auth_pages, citizen_portal, citizen_service, landing
from src import dashboard_data as data
from src import dashboard_pages as pages
from src import sidebar_info, staff_auth_pages, staff_pages, staff_service, supervisor_pages, work_pages
from src import safe_errors, session_cookie
from src.display_names import clean
from src.ui import inject_css, nav_icon
from src.ui_components import e as escape_html

CITIZEN, CASE_WORKER, SUPERVISOR = "CITIZEN", "CASE_WORKER", "SUPERVISOR"

# The queue search and the recovery actions list live in My Cases, and the full case record in
# the Case Workspace, so each task has one place in the menu.
CASE_WORKER_PAGES = {
    "Overview": pages.render_overview,
    **work_pages.CASE_WORKER_NEW,
}

# role -> (label, pages). Every page receives (db, user_id) and checks role/scope in the backend.
# The case worker keeps the original "page" state key.
ROLES = {
    CASE_WORKER: ("Case Worker", CASE_WORKER_PAGES, "page"),
    CITIZEN: ("Citizen", citizen_portal.PAGES, "citizen_page"),
    # Six places; related screens are tabs inside them (see src/supervisor_pages.py).
    SUPERVISOR: ("Supervisor", supervisor_pages.SUPERVISOR_MENU, "page_supervisor"),
}

st.set_page_config(page_title="Welfare Recovery Assistant", page_icon=":material/handshake:",
                   layout="wide")
inject_css()


@st.cache_resource(show_spinner="Preparing the database…")
def _prepare_database() -> bool:
    """On a new server, build the demo database once. An existing database is left alone."""
    return bootstrap.ensure_database()


_prepare_database()


def go_to_page(page_key: str, page_name: str) -> None:
    """Menu button action. Pages read the same state key, so their own links keep working."""
    st.session_state[page_key] = page_name


def leave_workspace() -> None:
    """Back to the landing page. Menu pages and picked users are kept."""
    st.session_state["entered"] = False


def _session_key(for_role: str) -> str:
    return (citizen_auth_pages.TOKEN_KEY if for_role == CITIZEN
            else staff_auth_pages.token_key(for_role))


def _stored_token() -> str | None:
    """A token already in this browser session, if any."""
    for candidate in (CITIZEN, CASE_WORKER, SUPERVISOR):
        token = st.session_state.get(_session_key(candidate))
        if token:
            return token
    return None


def _restore_cookie_session() -> bool:
    """Sign the browser back in from its cookie, using the database for the role."""
    token = session_cookie.read_token()
    if not token:
        return False
    try:
        with data.database_session() as restore_db:
            identity = auth.session_identity(restore_db, token)
    except (data.DatabaseUnavailable, sqlite3.Error):
        return False
    if identity is None or identity["role"] not in ROLES:
        session_cookie.forget()  # stale, expired or revoked: remove it
        return False
    restored_role = identity["role"]
    st.session_state["entered"] = True
    st.session_state["portal"] = restored_role
    st.session_state[_session_key(restored_role)] = token
    return True


forget_cookie = st.session_state.pop("_forget_cookie", False)
if forget_cookie:
    session_cookie.forget()
if (not st.session_state.get("entered") and not forget_cookie
        and _stored_token() is None):
    _restore_cookie_session()

if not st.session_state.get("entered"):
    landing.render_landing()
    st.stop()

role = st.session_state.get("portal")
if role not in ROLES:
    leave_workspace()
    st.rerun()
label, role_pages, page_key = ROLES[role]


# Where a signed-in person was in the app. Cleared on sign-out so the next person to sign in
# on this browser starts on the home page, not on the previous person's page, draft or case.
CITIZEN_NAV_KEYS = ("citizen_page", "citizen_app", "citizen_draft", "citizen_new_id", "citizen_notice",
                    "citizen_profile_saved", "citizen_scheme", "citizen_scheme_detail", "citizen_step")
STAFF_NAV_KEYS = ("cw_case", "cw_tab")


def _forget_navigation(keys) -> None:
    for key in keys:
        st.session_state.pop(key, None)


def _end_session(token: str | None, everywhere: bool) -> None:
    """Revoke this session, or every session of the same account. Failures never show a raw error."""
    try:
        with data.database_session() as sign_out_db:
            if everywhere and token:
                auth.sign_out_everywhere(sign_out_db, token)
            else:
                auth.sign_out(sign_out_db, token)
    except (data.DatabaseUnavailable, sqlite3.Error, citizen_service.AccessDenied):
        pass


def sign_out_staff(everywhere: bool = False) -> None:
    token = st.session_state.pop(staff_auth_pages.token_key(role), None)
    st.session_state["_forget_cookie"] = True
    _end_session(token, everywhere)
    _forget_navigation((page_key, *STAFF_NAV_KEYS))
    leave_workspace()


def sign_out_citizen(everywhere: bool = False) -> None:
    """Revoke the session on the server (or all of this account's sessions), then return to the landing page."""
    token = st.session_state.pop(citizen_auth_pages.TOKEN_KEY, None)
    st.session_state["_forget_cookie"] = True
    _end_session(token, everywhere)
    _forget_navigation(CITIZEN_NAV_KEYS)
    for key in [k for k in st.session_state if str(k).startswith("scheme_chat_")]:
        del st.session_state[key]  # the "Ask about this scheme" conversations
    leave_workspace()


# Citizens must sign in. Who they are comes from their server-side session on every run,
# never from anything chosen on the screen.
citizen_user = citizen_name = None
if role == CITIZEN:
    try:
        with data.database_session() as auth_db:
            citizen_user = auth.session_user_id(auth_db, st.session_state.get(citizen_auth_pages.TOKEN_KEY))
            if citizen_user is None:
                st.session_state.pop(citizen_auth_pages.TOKEN_KEY, None)
                citizen_auth_pages.render_entry(auth_db, leave_workspace)
                st.stop()
            row = auth_db.execute("SELECT display_name FROM users WHERE user_id = ?",
                                  (citizen_user,)).fetchone()
            citizen_name = row["display_name"]
    except data.DatabaseUnavailable as problem:
        st.error(safe_errors.database_unavailable(problem))
        st.stop()
    except sqlite3.Error as problem:
        st.error(safe_errors.database_unavailable(problem))
        st.stop()

if role == CITIZEN:
    session_cookie.remember(st.session_state.get(citizen_auth_pages.TOKEN_KEY))

# Staff must sign in too. Their identity and role come from the server-side session on
# every run, never from anything chosen on the screen.
staff_user = staff_name = None
if role != CITIZEN:
    try:
        with data.database_session() as auth_db:
            key = staff_auth_pages.token_key(role)
            staff_user = auth.session_user_id(auth_db, st.session_state.get(key), role=role)
            if staff_user is None:
                st.session_state.pop(key, None)
                staff_auth_pages.render_staff_entry(auth_db, role, leave_workspace)
                st.stop()
            staff_name = auth_db.execute("SELECT display_name FROM users WHERE user_id = ?",
                                         (staff_user,)).fetchone()["display_name"]
    except data.DatabaseUnavailable as problem:
        st.error(safe_errors.database_unavailable(problem))
        st.stop()
    except sqlite3.Error as problem:
        st.error(safe_errors.database_unavailable(problem))
        st.stop()

if role != CITIZEN:
    session_cookie.remember(st.session_state.get(staff_auth_pages.token_key(role)))

if role == CITIZEN:  # the citizen portal draws its own header and left-sidebar navigation
    try:
        with data.database_session() as portal_db:
            staff_service.require_role(portal_db, citizen_user, CITIZEN)
            citizen_portal.render_portal(portal_db, citizen_user, citizen_name, sign_out_citizen,
                                         leave_workspace)
    except citizen_service.AccessDenied as problem:
        st.error(f"Access denied: {problem}")
    except data.DatabaseUnavailable as problem:
        st.error(safe_errors.database_unavailable(problem))
    except sqlite3.Error as problem:
        st.error(safe_errors.database_error(problem, "citizen portal"))
    st.stop()

with st.sidebar:
    st.markdown('<div class="brand"><span class="brand-mark">WR</span>'
                '<div><div class="brand-name">Welfare Recovery</div>'
                f'<div class="brand-sub">{escape_html(label)} workspace</div></div></div>',
                unsafe_allow_html=True)
    st.button("Switch role", key="switch_role", icon=":material/arrow_back:",
              width="stretch", on_click=leave_workspace)
    user_id = staff_user
    st.caption(f"Signed in as **{clean(staff_name)}**")
    st.button("Sign out", key="sign_out", icon=":material/logout:", width="stretch",
              on_click=sign_out_staff)
    st.button("Sign out of all devices", key="sign_out_all", icon=":material/devices_off:", width="stretch",
              on_click=sign_out_staff, kwargs={"everywhere": True},
              help="Ends this sign-in and every other open sign-in of your account, on any browser or device.")

    if st.session_state.get(page_key) not in role_pages:
        st.session_state[page_key] = next(iter(role_pages))
    page = st.session_state[page_key]
    st.markdown('<p class="nav-label">Menu</p>', unsafe_allow_html=True)
    for name in role_pages:
        st.button(name, key=f"nav_{page_key}_{name}", icon=nav_icon(name),
                  type="primary" if name == page else "tertiary", width="stretch",
                  on_click=go_to_page, args=(page_key, name))

    st.divider()
    applicant_slot = st.container()  # filled after the page runs, so it shows the case just chosen
    st.divider()
    try:
        st.caption(f"Today: {data.demo_date()}",
                   help="The date used for all time checks, so results stay the same.")
    except (OSError, KeyError, ValueError):
        st.caption("Today: not set")

try:
    with data.database_session() as db:
        if user_id is None:
            st.info(f"No {label} users were found. Load the sample data with "
                       "`python -m src.seed`.")
        else:
            try:
                # The role comes from the database, not from the selector's text.
                staff_service.require_role(db, user_id, role)
                if page not in role_pages:  # cannot happen through the menu
                    raise citizen_service.AccessDenied("That page is not part of this role.")
                role_pages[page](db, user_id)
                if role in (CASE_WORKER, SUPERVISOR):
                    with applicant_slot:
                        sidebar_info.staff_applicant(db, role, user_id, page=page)
            except citizen_service.AccessDenied as problem:
                st.error(f"Access denied: {problem}")
except data.DatabaseUnavailable as problem:
    st.error(safe_errors.database_unavailable(problem))
except sqlite3.Error as problem:
    st.error(safe_errors.database_error(problem, f"{role} workspace"))
