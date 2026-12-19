"""The Citizen portal: a top branding bar, left-sidebar navigation and its eight pages.

Every page gets the open database and the signed-in citizen's user_id. Pages only draw
the screen. Rules and access checks live in the service modules (profile_service,
eligibility, application_service, upload_service, ai_service, citizen_service).
Colour use: forest and ivory for Python/rule content, violet only for real AI output.
All schemes and criteria are fictional demonstration data.
"""

from datetime import date

import streamlit as st

from src import ai_service, application_service as apps, citizen_service as svc
from src import correction_service as corr, eligibility, profile_service as ps, upload_service as up
from src import citizen_ai, citizen_doc_ui, citizen_documents, sidebar_info
from src import demo_documents, display_names, doc_verification_ui, document_verification, sample_fill
from src.dashboard_data import demo_date
from src.schemes import UnknownScheme, load_scheme_config
from src.ui_components import (ai_not_run_panel, ai_panel, badge, e, empty_state, page_header,
                               rule_panel, stat_cards, timeline_html)

PAGE_KEY = "citizen_page"
NAV_ITEMS = ["Home", "Explore Schemes", "My Profile", "Check Eligibility", "My Applications",
             "Track Application", "My Messages"]
# Pages opened from inside another page, not from the menu. The menu highlights their parent.
SUB_PAGES = {"New Application": "My Applications"}
APP_STEPS = ["Personal", "Household & income", "Scheme details", "Documents", "Review & submit"]
STATE_BADGE = {eligibility.SATISFIED: ("Satisfied", "forest"),
               eligibility.NOT_SATISFIED: ("Not satisfied", "terracotta"),
               eligibility.UNKNOWN: ("Unknown", "gold")}
OUTCOME_TONE = {eligibility.PRELIMINARY_SATISFIED: "forest", eligibility.NOT_MET: "terracotta",
                eligibility.MORE_INFO: "gold"}
STATUS_TONE = {"SUBMITTED": "gold", "ACTIVE": "gold", "CLOSED": "stone",
               "WITHDRAWN_BY_APPLICANT": "stone"}
STATUS_TEXT = {"SUBMITTED": "Submitted", "ACTIVE": "In progress", "CLOSED": "Closed",
               "WITHDRAWN_BY_APPLICANT": "Withdrawn by you"}
NOT_BUILT = ("Stages and messages show progress and are recorded by staff. A person reviews every "
             "application, and a stage on this page is not a promise of an outcome.")

PORTAL_CSS = """
<style>
.st-key-portal_header { background:linear-gradient(135deg,#142B4A,#1D4ED8); box-shadow:0 12px 30px rgba(20,43,74,.22); border-radius:18px; padding:.55rem 1rem;
  margin-bottom:.4rem; }
.st-key-portal_header * { color:var(--ivory-light); }
.st-key-portal_header button { border-color:rgba(241,233,216,.45) !important; background:transparent !important; }
.st-key-portal_header button:hover { background:rgba(241,233,216,.14) !important; }
.st-key-portal_header .brand { margin:0; }
/* Line up the brand, the signed-in name and the button on one centre line. */
.st-key-portal_header [data-testid="stHorizontalBlock"] { align-items:center; }
.st-key-portal_header [data-testid="stColumn"] > div { justify-content:center; }
.st-key-portal_header [data-testid="stMarkdownContainer"],
.st-key-portal_header [data-testid="stMarkdownContainer"] p { margin:0 !important; padding:0; }
.st-key-portal_header .stButton button { min-height:2.5rem; }
.portal-who { text-align:right; font-size:.85rem; opacity:.9; line-height:1.3; }
[data-testid="stSidebarUserContent"] { min-height:calc(100vh - 3rem); display:flex; flex-direction:column; }
[data-testid="stSidebarUserContent"] > [data-testid="stVerticalBlock"] { flex:1 1 auto; display:flex; flex-direction:column; }
.st-key-sidebar_bottom { margin-top:auto; padding-top:.6rem; }
.block-container { max-width:1280px; }
.scheme-icon { font-family:'Material Symbols Rounded'; font-size:1.6rem; color:var(--forest);
  line-height:1; }
.scheme-title { font-family:'Inter',system-ui,sans-serif; font-size:1.2rem; color:var(--forest-deep);
  font-weight:600; margin:.1rem 0 .2rem; }
.scheme-group { color:var(--stone); font-size:.85rem; margin-bottom:.4rem; }
.mini-list { margin:.2rem 0 .5rem; padding-left:1.1rem; font-size:.88rem; }
.crit-row { display:grid; grid-template-columns:minmax(0,2.2fr) minmax(0,1.5fr) minmax(0,1.3fr) auto;
  gap:.6rem; padding:.55rem 0; border-bottom:1px solid var(--border); align-items:center; font-size:.9rem; }
.crit-row.head { font-size:.75rem; text-transform:uppercase; letter-spacing:.05em; color:var(--stone);
  border-bottom:2px solid var(--border); }
.crit-sub { color:var(--stone); font-size:.78rem; }
.outcome { border-radius:12px; padding:.9rem 1.1rem; margin:.5rem 0; border:1px solid var(--border);
  background:var(--ivory-light); }
.outcome.forest { border-left:6px solid var(--forest); }
.outcome.terracotta { border-left:6px solid var(--terracotta); }
.outcome.gold { border-left:6px solid var(--gold); }
.outcome-title { font-family:'Inter',system-ui,sans-serif; font-size:1.25rem; color:var(--forest-deep); }
.stepper { display:flex; gap:.4rem; flex-wrap:wrap; margin:.3rem 0 1rem; }
.step { flex:1 1 7rem; padding:.45rem .6rem; border-radius:8px; border:1px solid var(--border);
  background:var(--ivory-light); font-size:.8rem; color:var(--stone); }
.step b { display:block; font-size:.7rem; letter-spacing:.06em; text-transform:uppercase; }
.step.now { background:var(--forest); color:var(--ivory-light); border-color:var(--forest); }
.step.done { border-color:var(--forest); color:var(--forest); }
.progress-track { background:var(--border); border-radius:999px; height:.6rem; overflow:hidden; margin:.35rem 0; }
.progress-track span { display:block; height:100%; background:var(--forest); }
.file-card { border:1px solid var(--border); border-radius:10px; background:var(--ivory-light);
  padding:.55rem .8rem; margin:.3rem 0; font-size:.88rem; }
.kv { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,2fr); gap:.25rem .8rem; font-size:.9rem; }
button:disabled, button[disabled] { opacity:.4 !important; cursor:not-allowed !important; }
.kv dt { color:var(--stone); } .kv dd { margin:0; }
@media (max-width: 700px) {
  .crit-row { grid-template-columns:1fr 1fr; }
  .crit-row.head { display:none; }
  .portal-who { text-align:left; padding-top:0; }
}
</style>
"""


# --- small shared helpers -----------------------------------------------------------


def go(page: str, **state) -> None:
    """Button action: open a page, optionally remembering a scheme, application or draft."""
    st.session_state[PAGE_KEY] = page
    for key, value in state.items():
        st.session_state[f"citizen_{key}"] = value


def _fv(key: str) -> str:
    """Widget key, renewed after a sample fill so the boxes show the newly saved values."""
    v = st.session_state.get("sample_fill_v", 0)
    return key if not v else f"{key}_v{v}"


def _sample_button(label: str, key: str, action) -> None:
    """Sample data only: one click fills the empty boxes with sample details and saves them."""
    if not demo_documents.enabled():
        return
    if st.button(label, key=key, icon=":material/auto_fix_high:",
                 help="Fills only the empty boxes with fictional sample details. You can change anything afterwards."):
        try:
            action()
        except Exception as problem:  # validation errors are shown, never hidden
            st.error(f"Could not fill the sample details: {problem}")
            return
        st.session_state["sample_fill_v"] = st.session_state.get("sample_fill_v", 0) + 1
        st.session_state["citizen_notice"] = "Sample details filled in. Check them and change anything you like."
        st.rerun()


def _schemes() -> dict[str, dict]:
    return {s["scheme_id"]: s for s in svc.list_schemes()}


def _scheme_picker(label: str, key: str) -> str:
    schemes = _schemes()
    ids = list(schemes)
    arrived = st.session_state.pop("citizen_scheme", None)
    if arrived in ids:
        st.session_state[key] = arrived
    elif st.session_state.get(key) not in ids:
        st.session_state[key] = ids[0]
    return st.selectbox(label, ids, format_func=lambda i: schemes[i]["name"], key=key)


def _profile_gate(db, user_id: int) -> dict | None:
    """The profile if it is complete. Otherwise explain and link to the profile page."""
    profile = ps.get_profile(db, user_id)
    if profile["complete"]:
        return profile
    st.info("Please complete your profile first. Eligibility checks and applications use it, "
               "so you only type your details once.")
    st.button("Complete My Profile", key="gate_profile", icon=":material/person:",
              on_click=go, args=("My Profile",))
    return None


def _progress(percent: int) -> str:
    return f'<div class="progress-track"><span style="width:{percent}%"></span></div>'


def _money(value) -> str:
    try:
        return f"₹{float(value):,.0f}"
    except (TypeError, ValueError):
        return str(value)


# --- top navigation -----------------------------------------------------------------


def render_header(name: str, leave) -> None:
    """Top branding bar with the project name. Navigation lives in the left sidebar."""
    st.markdown(PORTAL_CSS, unsafe_allow_html=True)
    with st.container(key="portal_header"):
        brand, who, back = st.columns([4, 2.6, 1.6], vertical_alignment="center")
        brand.markdown('<div class="brand"><span class="brand-mark">WR</span><div>'
                       '<div class="brand-name">Welfare Application &amp; Recovery Agent</div>'
                       '<div class="brand-sub">Citizen portal</div></div></div>',
                       unsafe_allow_html=True)
        who.markdown(f'<div class="portal-who">Signed in as <strong>{e(name)}</strong></div>',
                     unsafe_allow_html=True)
        back.button("Switch role", key="switch_role", icon=":material/arrow_back:",
                    width="stretch", on_click=leave)


NAV_ICONS = {"Home": ":material/home:", "Explore Schemes": ":material/search:", "My Profile": ":material/person:",
             "Check Eligibility": ":material/fact_check:", "New Application": ":material/edit_document:",
             "My Applications": ":material/folder_open:", "Track Application": ":material/timeline:",
             "My Messages": ":material/mail:"}


def render_sidebar(db, user_id: int, current: str, sign_out) -> None:
    """Left sidebar: the menu pages on top, profile summary, Edit Profile and Sign Out at the bottom."""
    with st.sidebar:
        st.markdown('<p class="nav-label">Menu</p>', unsafe_allow_html=True)
        for item in NAV_ITEMS:
            st.button(item, key=f"nav_citizen_{item}", icon=NAV_ICONS[item], width="stretch",
                      type="primary" if item == SUB_PAGES.get(current, current) else "tertiary",
                      on_click=go, args=(item,))
        with st.container(key="sidebar_bottom"):
            st.divider()
            sidebar_info.citizen_profile(db, user_id)
            st.button("Edit Profile", key="sidebar_edit_profile", icon=":material/edit:", width="stretch",
                      on_click=go, args=("My Profile",))
            st.button("Sign Out", key="sign_out", icon=":material/logout:", width="stretch", on_click=sign_out)
            st.button("Sign out of all devices", key="sign_out_all", icon=":material/devices_off:", width="stretch",
                      on_click=sign_out, kwargs={"everywhere": True},
                      help="Ends this sign-in and every other open sign-in of your account, on any browser or device.")


# --- Home ---------------------------------------------------------------------------


def _scheme_summary_cards() -> None:
    schemes = list(_schemes().values())
    for column, s in zip(st.columns(len(schemes)), schemes):
        with column.container(border=True):
            st.markdown(f'<span class="scheme-icon">{e(s["icon"])}</span>'
                        f'<div class="scheme-title">{e(s["name"])}</div>'
                        f'<div class="scheme-group">{e(s["intended_group"])}</div>',
                        unsafe_allow_html=True)
            st.caption(s["short_purpose"])
            st.button("View details", key=f"home_view_{s['scheme_id']}", width="stretch",
                      on_click=go, args=("Explore Schemes",), kwargs={"scheme_detail": s["scheme_id"]})


def render_home(db, user_id: int) -> None:
    profile = ps.get_profile(db, user_id)
    first = (profile["full_name"] or "there").split()[0]
    page_header(f"Welcome, {first}", "Your applications, messages and next steps in one place.",
                eyebrow="Home")
    done = ps.completion(profile)
    if st.session_state.pop("citizen_profile_saved", False):
        st.success("Profile saved. You can now check eligibility and apply.")
    if not profile["complete"]:
        with st.container(border=True):
            st.markdown(f"**Your profile is {done['percent']}% complete**")
            st.markdown(_progress(done["percent"]), unsafe_allow_html=True)
            st.caption("Still needed: " + ", ".join(done["missing"][:6]) + (" and more" if len(done["missing"]) > 6 else "") + ".")
            st.button("Complete My Profile", key="home_profile", type="primary",
                      icon=":material/person:", on_click=go, args=("My Profile",))

    mine, drafts = apps.list_my_applications(db, user_id), apps.list_drafts(db, user_id)
    open_apps = [a for a in mine if a["application_status"] in apps.OPEN_STATUSES]
    stat_cards([("Drafts", len(drafts)), ("In progress", len(open_apps)), ("All applications", len(mine))])

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("What needs your attention")
        todo = apps.pending_actions(db, user_id)
        if not todo:
            empty_state("Nothing is waiting for you.", "New requests will appear here.")
        for i, item in enumerate(todo):
            with st.container(border=True):
                st.markdown(f"**{e(item['title'])}**")
                st.caption(item["detail"])
                if item["kind"] == "draft":
                    st.button("Continue draft", key=f"home_draft_{i}", on_click=_resume,
                              args=(item["draft_id"],))
                else:
                    st.button("Open tracking", key=f"home_fix_{i}", on_click=go,
                              args=("Track Application",), kwargs={"app": item["application_id"]})
    with right:
        st.subheader("Recent updates")
        updates = svc.get_dashboard(db, user_id)["latest_updates"][:4] if mine else []
        if not updates:
            empty_state("No updates yet.", "Stage changes and approved messages show up here.")
        for u in updates:
            st.markdown(f"**{e(u['application_id'])}** &middot; {e(u['event'])}", unsafe_allow_html=True)
            st.caption(u["when"])

    st.subheader("Explore schemes")
    _scheme_summary_cards()
    _ai_status_panel(db, user_id)


def _ai_status_panel(db, user_id: int) -> None:
    """Honest AI connection state. Only a logged, successful real call counts as verified."""
    status = ai_service.connection_status(db)
    with st.expander("AI connection: " + status["label"]):
        st.caption(f"Provider: {status['provider_label']} · Model: {status['model']}" + (f" · key from {status['key_source']}" if status["key_source"] else ""))
        if not status["configured"]:
            st.info(status["how_to_connect"])
            return
        st.caption("Last successful AI call: " + (status["last_success"] or "none yet"))
        if status["last_error"]:
            st.caption("Last failed call: " + status["last_error"])
        if st.button("Test AI connection (one small real call)", key="ai_test", icon=":material/wifi_tethering:"):
            with st.spinner("Calling the AI service…"):
                result = ai_service.test_connection(db, user_id)
            (st.success if result["status"] == "OK" else st.error)(
                "AI call succeeded." if result["status"] == "OK" else result["message"])
            st.rerun() if result["status"] == "OK" else None


# --- Explore Schemes ----------------------------------------------------------------


def _scheme_detail(scheme_id: str) -> None:
    try:
        d = svc.get_scheme_details(scheme_id)
    except UnknownScheme:
        st.error("That scheme is not available.")
        return
    st.button("Back to all schemes", key="detail_back", icon=":material/arrow_back:",
              on_click=go, args=("Explore Schemes",), kwargs={"scheme_detail": None})
    page_header(d["name"], d["purpose"], eyebrow="Scheme details")
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**Who it is meant for**")
        st.write(d["intended_group"])
        st.markdown("**Basic eligibility criteria**")
        st.markdown("".join(f"- {c['criterion']}\n" for c in d["criteria"]))
        restrictions = load_scheme_config().schemes[scheme_id].restrictions
        if restrictions:
            st.markdown("**Good to know**")
            st.markdown("".join(f"- {r}\n" for r in restrictions))
    with right:
        st.markdown("**Documents you will need**")
        st.markdown("".join(f"- {doc['label']}\n" for doc in d["documents"]))
        st.markdown("**Stages after you apply**")
        st.markdown("".join(f"- {s['stage']}\n" for s in d["stages"]))
        st.caption("Time limits shown elsewhere are configured targets, not promises.")
    with st.expander("Assumptions behind these criteria"):
        st.markdown("".join(f"- {a}\n" for a in d["demo_assumptions"]))
    one, two, _ = st.columns([1.3, 1.3, 3])
    one.button("Check eligibility", key="detail_elig", type="primary", width="stretch",
               on_click=go, args=("Check Eligibility",), kwargs={"scheme": scheme_id})
    two.button("Start application", key="detail_apply", width="stretch",
               on_click=go, args=("New Application",), kwargs={"apply_scheme": scheme_id, "draft": None})


def render_schemes(db, user_id: int) -> None:
    detail = st.session_state.get("citizen_scheme_detail")
    if detail:
        return _scheme_detail(detail)
    page_header("Explore Schemes", "Read about each scheme, then check whether you appear to meet "
                "the basic criteria.", eyebrow="Schemes")
    columns = st.columns(3, gap="medium")
    for column, s in zip(columns, _schemes().values()):
        with column.container(border=True):
            st.markdown(f'<span class="scheme-icon">{e(s["icon"])}</span>'
                        f'<div class="scheme-title">{e(s["name"])}</div>'
                        f'<div class="scheme-group">For: {e(s["intended_group"])}</div>',
                        unsafe_allow_html=True)
            st.write(s["short_purpose"])
            st.markdown("**Basic eligibility**")
            st.markdown('<ul class="mini-list">' + "".join(f"<li>{e(c)}</li>" for c in s["criteria"]) + "</ul>",
                        unsafe_allow_html=True)
            st.markdown("**Required documents**")
            st.markdown('<ul class="mini-list">' + "".join(f"<li>{e(d)}</li>" for d in s["documents"]) + "</ul>",
                        unsafe_allow_html=True)
            a, b = st.columns(2)
            a.button("View details", key=f"view_{s['scheme_id']}", width="stretch",
                     on_click=go, args=("Explore Schemes",), kwargs={"scheme_detail": s["scheme_id"]})
            b.button("Check eligibility", key=f"elig_{s['scheme_id']}", type="primary", width="stretch",
                     on_click=go, args=("Check Eligibility",), kwargs={"scheme": s["scheme_id"]})


# --- My Profile / Complete My Profile ---------------------------------------------------


def render_profile(db, user_id: int) -> None:
    profile = ps.get_profile(db, user_id)
    complete = profile["complete"]
    page_header("My Profile" if complete else "Complete My Profile",
                "Your details are saved once and reused. Changing them later does not change "
                "applications you have already submitted." if complete else
                "Tell us a little about yourself. You only do this once, and you can edit it later.",
                eyebrow="Profile")
    if not complete:
        done = ps.completion(profile)
        st.markdown(f"**{done['percent']}% complete**")
        st.markdown(_progress(done["percent"]), unsafe_allow_html=True)
    if st.session_state.pop("citizen_profile_saved", False):
        st.success("Profile saved.")
    st.caption("Do not enter Aadhaar, PAN or bank numbers. They are not needed here.")
    _sample_button("Fill with sample details", "fill_profile",
                   lambda: sample_fill.fill_profile(db, user_id))
    notice = st.session_state.pop("citizen_notice", None)
    if notice:
        st.info(notice)

    bands = ps.income_bands()
    band_codes = [b["code"] for b in bands]
    sectors = list(ps.LIVELIHOOD_LABELS)
    districts = ps.districts() + [ps.OTHER_DISTRICT]
    if profile.get("district") in ps.LEGACY_OTHER_DISTRICTS:  # keep an older saved value selectable
        districts.append(profile["district"])

    def index(options, value):
        return options.index(value) if value in options else None

    with st.form("profile_form"):
        st.subheader("Personal details")
        a, b = st.columns(2)
        name = a.text_input("Full name", profile["full_name"], key=_fv("pf_full_name"))
        try:
            dob_value = date.fromisoformat(profile["date_of_birth"]) if profile["date_of_birth"] else None
        except ValueError:
            dob_value = None
        dob = b.date_input("Date of birth", dob_value, min_value=date(1900, 1, 1),
                           max_value=date.fromisoformat(demo_date()), format="DD/MM/YYYY", key=_fv("pf_dob"))
        a, b = st.columns(2)
        mobile = a.text_input("Mobile number", profile["mobile"], max_chars=10, key=_fv("pf_mobile"))
        email = b.text_input("Email (optional)", profile["email"], key=_fv("pf_email"))

        st.subheader("Address")
        address = st.text_input("Address", profile["address_line"], key=_fv("pf_address"))
        a, b = st.columns(2)
        city = a.text_input("Village or city", profile["city_village"], key=_fv("pf_city"))
        district = b.selectbox("District", districts, index=index(districts, profile["district"]),
                               placeholder="Choose a district", key=_fv("pf_district"),
                               format_func=display_names.district)
        a, b = st.columns(2)
        a.text_input("State", profile["state"], disabled=True, key=_fv("pf_state"))
        pin = b.text_input("PIN code", profile["pin_code"], max_chars=6, key=_fv("pf_pin"))

        st.subheader("Occupation and livelihood")
        a, b = st.columns(2)
        occupation = a.text_input("Occupation", profile["occupation"], key=_fv("pf_occupation"))
        sector = b.selectbox("Livelihood category", sectors, index=index(sectors, profile["livelihood_sector"]),
                             format_func=ps.LIVELIHOOD_LABELS.get, placeholder="Choose one",
                             key=_fv("pf_sector"))
        employment = st.text_input("Employment details (optional)", profile["employment_details"],
                                   help="For example: seasonal work, shop in the local market.", key=_fv("pf_employment"))

        st.subheader("Household and income")
        a, b = st.columns(2)
        size = a.number_input("Household size", 1, 30, int(profile["household_size"] or 1) if profile["household_size"] else None,
                              step=1, placeholder="Number of people", key=_fv("pf_size"))
        band = b.selectbox("Annual household income", band_codes, index=index(band_codes, profile["income_band"]),
                           format_func=ps.band_label, placeholder="Choose a band", key=_fv("pf_band"))
        submitted = st.form_submit_button("Save profile", type="primary", icon=":material/check:")

    if submitted:
        form = {"full_name": name, "date_of_birth": dob.isoformat() if dob else "", "mobile": mobile,
                "email": email, "address_line": address, "city_village": city, "district": district or "",
                "pin_code": pin, "occupation": occupation, "livelihood_sector": sector or "",
                "employment_details": employment, "household_size": size if size is not None else "",
                "income_band": band or ""}
        try:
            ps.save_profile(db, user_id, form)
        except ps.InvalidProfile as problem:
            for message in problem.errors.values():
                st.error(message)
        else:
            st.session_state["citizen_profile_saved"] = True
            if complete:
                st.rerun()
            go("Home")
            st.rerun()


# --- Check Eligibility --------------------------------------------------------------


def _criteria_html(check: dict) -> str:
    rows = ('<div class="crit-row head"><div>Criterion</div><div>Your answer</div>'
            '<div>Condition</div><div>Result</div></div>')
    for c in check["criteria"]:
        text, tone = STATE_BADGE[c["state"]]
        rows += (f'<div class="crit-row"><div>{e(c["question"])}'
                 f'<div class="crit-sub">{e(c["reason"])}</div></div>'
                 f'<div>{e(c["your_answer"])}</div><div>{e(c["condition"])}</div>'
                 f'<div>{badge(text, tone)}</div></div>')
    return rows


def _show_result(db, user_id: int, check: dict) -> None:
    tone = OUTCOME_TONE[check["outcome"]]
    st.markdown(f'<div class="outcome {tone}"><div class="outcome-title">{e(check["outcome_text"])}</div>'
                f'<div>{e(check["note"])}</div>'
                f'<div class="crit-sub">{e(check["scheme_name"])} &middot; checked {e(check["checked_at"][:10])}'
                f' &middot; scheme version {e(check["scheme_version"])}</div></div>', unsafe_allow_html=True)
    st.markdown(_criteria_html(check), unsafe_allow_html=True)
    rule_panel("How this result was decided", "Each criterion is compared with the rules in the "
               "approved scheme configuration. Missing or unsure answers are shown as Unknown, never guessed.")
    if check["missing"]:
        st.markdown("**Information still needed**")
        for m in check["missing"]:
            where = "Add it in your profile." if m["source"] == "profile" else "Answer it in the questions above."
            st.markdown(f"- {m['question']} {where}")
    _ai_section(db, user_id, check)
    _check_actions(check)


def _ai_section(db, user_id: int, check: dict) -> None:
    st.subheader("Plain-language explanation")
    st.caption("The explanation is written by AI from the Python result above. AI cannot change the result.")
    if not ai_service.is_connected():
        ai_not_run_panel("Explanation", ai_service.NOT_CONNECTED_TEXT)
        return
    shown = ai_service.latest_explanation(db, user_id, check["check_id"])
    if shown is None:
        if st.button("Explain this result with AI", key=f"explain_{check['check_id']}", icon=":material/auto_awesome:"):
            with st.spinner("Asking the AI service…"):
                shown = ai_service.explain_eligibility(db, user_id, check)
            if shown["status"] != "OK":
                st.error(shown["message"])
                shown = None
    if shown:
        r = shown["result"]
        lines = [r["summary"]] + [f"{c['criterion_id']}: {c['plain_language']}" for c in r["criteria"]]
        ai_panel("Eligibility explanation", "\n".join(lines), model=shown["model"],
                 call_id=shown["call_id"], created=shown["created_at"])
        for tip in r["next_steps"]:
            st.markdown(f"- {tip}")
    _scheme_chat(db, user_id, check["scheme_id"])


def chat_key(user_id: int, scheme_id: str) -> str:
    """Session key of the conversation: one per signed-in citizen and scheme, kept for this session."""
    return f"scheme_chat_{user_id}_{scheme_id}"


def _scheme_chat(db, user_id: int, scheme_id: str) -> None:
    st.markdown("**Ask about this scheme**")
    st.caption("Answers come only from this scheme's configured rules and documents. "
               "You can ask follow-up questions; the conversation is kept until you sign out.")
    key = chat_key(user_id, scheme_id)
    turns = st.session_state.setdefault(key, [])
    for turn in turns:
        with st.chat_message("user"):
            st.text(turn["question"])
        with st.chat_message("assistant"):
            ai_panel("Answer from scheme information", turn["answer"], model=turn["model"],
                     call_id=turn["call_id"], created=turn["created_at"])
    with st.form(f"ask_form_{scheme_id}", clear_on_submit=True, border=False):
        question = st.text_input("Your question", key=f"ask_{scheme_id}", max_chars=300,
                                 placeholder="For example: I don't have identity proof with me. What can I do?")
        asked = st.form_submit_button("Ask", key=f"ask_btn_{scheme_id}")
    if asked and question.strip():
        with st.spinner("Asking the AI service…"):
            answer = ai_service.answer_scheme_question(db, user_id, scheme_id, question, history=turns)
        if answer["status"] == "OK":
            turns.append({"question": " ".join(question.split())[:300], "answer": answer["result"]["answer"],
                          "topic": answer["result"].get("topic"), "model": answer["model"],
                          "call_id": answer["call_id"], "created_at": answer["created_at"]})
            st.rerun()
        else:
            st.error(answer["message"])
    if turns and st.button("Clear conversation", key=f"ask_clear_{scheme_id}"):
        st.session_state[key] = []
        st.rerun()


def _check_actions(check: dict) -> None:
    if check["outcome"] == eligibility.NOT_MET:
        st.info("Some criteria are not satisfied. You can still apply: a person reviews every "
                   "application. This screening is not an official decision.")
    a, b, _ = st.columns([1.4, 1.4, 3])
    a.button("Start application", key="check_apply", type="primary", width="stretch", on_click=go,
             args=("New Application",), kwargs={"apply_scheme": check["scheme_id"], "draft": None})
    b.button("Scheme details", key="check_details", width="stretch", on_click=go,
             args=("Explore Schemes",), kwargs={"scheme_detail": check["scheme_id"]})


def render_eligibility(db, user_id: int) -> None:
    page_header("Check Eligibility", "Find out whether you appear to meet the basic "
                "criteria. This is a screening, not a decision.", eyebrow="Eligibility")
    if _profile_gate(db, user_id) is None:
        return
    scheme_id = _scheme_picker("Scheme", "elig_scheme")
    questions = eligibility.screening_questions(scheme_id)
    previous = (eligibility.latest_check(db, user_id, scheme_id) or {}).get("answers", {})
    st.caption("Age, district, livelihood and income are taken from your saved profile.")
    _sample_button("Fill with sample answers and check", f"fill_elig_{scheme_id}",
                   lambda: sample_fill.fill_eligibility(db, user_id, scheme_id))
    notice = st.session_state.pop("citizen_notice", None)
    if notice:
        st.info(notice)
    answers = {}
    with st.form(f"screening_{scheme_id}"):
        for c in questions:
            if c.answer_type == "yes_no_unsure":
                options = ["YES", "NO", "UNSURE"]
                value = st.radio(c.question, options, index=options.index(previous[c.id]) if previous.get(c.id) in options else None,
                                 format_func={"YES": "Yes", "NO": "No", "UNSURE": "Not sure"}.get, horizontal=True,
                                 key=_fv(f"sq_{scheme_id}_{c.id}"))
            else:
                try:
                    start = float(previous[c.id]) if c.id in previous else None
                except (TypeError, ValueError):
                    start = None
                value = st.number_input(c.question, min_value=c.min, max_value=c.max, value=start,
                                        step=0.5 if c.id == "landholding_acres" else 1.0, placeholder="Enter a number",
                                        key=_fv(f"sq_{scheme_id}_{c.id}"))
            if value is not None:
                answers[c.id] = value
        run = st.form_submit_button("Check eligibility", type="primary", icon=":material/fact_check:")
    if run:
        eligibility.run_check(db, user_id, scheme_id, answers)
    check = eligibility.latest_check(db, user_id, scheme_id)
    if check is None:
        empty_state("No check yet for this scheme.", "Answer the questions above and press Check eligibility.")
    else:
        _show_result(db, user_id, check)
    st.divider()
    citizen_doc_ui.render_document_panel(db, user_id, scheme_id)


# --- New Application ----------------------------------------------------------------


def _stepper(step: int) -> None:
    html = "".join(f'<div class="step {"now" if i == step else "done" if i < step else ""}"><b>Step {i + 1}</b>{e(n)}</div>'
                   for i, n in enumerate(APP_STEPS))
    st.markdown(f'<div class="stepper">{html}</div>', unsafe_allow_html=True)


def _start(db, user_id: int, scheme_id: str) -> None:
    try:
        draft = apps.start_draft(db, user_id, scheme_id)
    except apps.OpenApplicationExists as problem:
        st.session_state["citizen_notice"] = str(problem)
        return go("Track Application", app=problem.application_id)
    st.session_state.update(citizen_draft=draft["draft_id"], citizen_step=0)


def _pick_draft(db, user_id: int) -> str | None:
    """Start a new application: choose a scheme. Schemes with a saved draft offer to continue it."""
    st.button("Back to My Applications", key="new_back", icon=":material/arrow_back:", type="tertiary",
              on_click=go, args=("My Applications",))
    page_header("Start a new application", "Choose a scheme. Your answers are saved as a draft, so you can "
                "stop and come back.", eyebrow="Apply")
    drafts = {d["scheme_id"]: d for d in apps.list_drafts(db, user_id)}
    for s in _schemes().values():
        draft = drafts.get(s["scheme_id"])
        with st.container(border=True):
            st.markdown(f'**{e(s["name"])}**' + (f" {badge('Draft saved', 'stone')}" if draft else ""),
                        unsafe_allow_html=True)
            st.caption(s["short_purpose"])
            a, b, _ = st.columns([1.3, 1.3, 3])
            if draft:
                a.button("Continue draft", key=f"start_{s['scheme_id']}", type="primary", width="stretch",
                         on_click=_resume, args=(draft["draft_id"],))
            elif a.button("Start application", key=f"start_{s['scheme_id']}", type="primary", width="stretch"):
                _start(db, user_id, s["scheme_id"])
                st.rerun()
            b.button("Check eligibility first", key=f"first_{s['scheme_id']}", width="stretch",
                     on_click=go, args=("Check Eligibility",), kwargs={"scheme": s["scheme_id"]})
    return None


def _resume(draft_id: str) -> None:
    """Button action: reopen a saved draft. The step is worked out when the page draws (the first
    step that still needs something). The same draft record is used, so no second one is made."""
    go("New Application", draft=draft_id, step="resume")


def _field_widget(field, scheme, config, value: str, key: str, profile: dict):
    if field.type == "choice":
        options = apps._field_choices(field, scheme, config, profile)
        labels = ps.LIVELIHOOD_LABELS if field.choices_from == "scheme.allowed_sectors" else {}
        return st.selectbox(field.label, options, index=options.index(value) if value in options else None,
                            format_func=lambda o: labels.get(o, o.replace("_", " ").title() if o.isupper() else display_names.clean(o)),
                            placeholder="Choose one", key=key) or ""
    if field.type == "number":
        try:
            start = float(value) if value != "" else None
        except ValueError:
            start = None
        number = st.number_input(field.label, min_value=field.min, max_value=field.max, value=start,
                                 placeholder="Enter a number", key=key)
        return "" if number is None else f"{number:g}"
    return st.text_input(field.label, value, max_chars=field.max_length or 120, key=key)


def _step_form(db, user_id: int, draft: dict, step: int, scheme, config, profile: dict) -> None:
    """Steps 0-2 are forms. Pressing a button saves what was typed, then moves."""
    did, form = draft["draft_id"], draft["form"]
    common_fields = {f.key: f for f in config.common.applicant_fields}
    collected = {"common": dict(form["common"]), "scheme": dict(form["scheme"])}

    _sample_button("Fill with sample details", f"fill_step_{did}_{step}",
                   lambda: sample_fill.fill_draft(db, user_id, did, step))
    with st.form(f"step_{did}_{step}"):
        if step == 0:
            st.text_input("Full name", profile["full_name"], disabled=True, key=f"{did}_name",
                          help="Taken from your profile. Edit it on the My Profile page.")
            for key in ("mobile", "district", "locality"):
                collected["common"][key] = _field_widget(common_fields[key], scheme, config,
                                                         form["common"].get(key, ""), _fv(f"{did}_c_{key}"), profile)
        elif step == 1:
            for key in ("annual_household_income", "livelihood_sector"):
                collected["common"][key] = _field_widget(common_fields[key], scheme, config,
                                                         form["common"].get(key, ""), _fv(f"{did}_c_{key}"), profile)
            st.caption("These are saved with this application only. Your profile is not changed.")
        else:
            for field in scheme.form_fields:
                collected["scheme"][field.key] = _field_widget(field, scheme, config,
                                                               form["scheme"].get(field.key, ""), _fv(f"{did}_s_{field.key}"), profile)
        back, save, nxt = st.columns([1, 1, 1.4])
        went_back = back.form_submit_button("Back", disabled=step == 0, icon=":material/arrow_back:")
        saved = save.form_submit_button("Save draft", icon=":material/save:")
        went_on = nxt.form_submit_button("Save and continue", type="primary", icon=":material/arrow_forward:")
    if went_back or saved or went_on:
        apps.save_draft(db, user_id, did, {**form, "common": collected["common"], "scheme": collected["scheme"]})
        if saved:
            st.session_state["citizen_notice"] = "Draft saved."
        else:
            st.session_state["citizen_step"] = step + (1 if went_on else -1)
        st.rerun()


def _file_preview(db, user_id: int, file: dict) -> None:
    st.markdown(f'<div class="file-card"><strong>{e(file["name"])}</strong> &middot; '
                f'{file["size_bytes"] / 1024:.0f} KB &middot; uploaded {e(file["uploaded_at"][:10])}</div>',
                unsafe_allow_html=True)
    data, meta = up.read_file(db, user_id, file["file_id"])
    if meta["mime"].startswith("image/"):
        st.image(data, width=220)
    else:
        pages = up.check_file(meta["name"], data).get("pages")
        st.caption(f"PDF, {pages} page(s). A page preview is not shown in this prototype.")


def _upload_and_check(db, user_id: int, did: str, rtype: str, rule, filename: str, data: bytes, collect) -> None:
    """Save what was typed, store the file, check it straight away, then redraw the step."""
    apps.save_draft(db, user_id, did, collect())  # never lose what was typed
    before = up.current_files(db, user_id, did).get(rtype)
    previous = ((document_verification.citizen_review(db, user_id, before["file_id"]) or {}).get("fields")
                if before else None)
    with st.status("Uploading and checking your document…", expanded=True) as status:
        bar = st.progress(10, text="1 of 3 · Checking the file type, size and content")
        try:
            up.check_file(filename, data)  # fast safety checks first, so a bad file is refused at once
        except up.InvalidUpload:
            pass  # upload_and_scan refuses it again and returns the message shown on the card
        else:
            bar.progress(40, text="2 of 3 · Reading the text and recognising the kind of document")
        result = document_verification.upload_and_scan(db, user_id, did, rtype, filename, data)
        if result["saved"]:
            bar.progress(100, text="3 of 3 · Compared with your application")
            status.update(label="Document checked", state="complete")
        else:
            bar.progress(100, text="The file was refused")
            status.update(label="The file was refused", state="error")
    if not result["saved"]:
        st.session_state[f"scan_refused_{did}_{rtype}"] = result["problem"]
    else:
        _prefill_from_scan(db, user_id, did, rtype, rule, result["review"], previous)
    counters = st.session_state.setdefault("citizen_upload_counter", {})
    counters[(did, rtype)] = counters.get((did, rtype), 0) + 1
    st.rerun()


def _sample_picker(db, user_id: int, did: str, rtype: str, rule, collect) -> None:
    """Sample data only: upload a ready-made synthetic sample instead of choosing a file."""
    options = demo_documents.choices(db, user_id, did, rtype)
    expect = {o["key"]: o for o in options}
    with st.expander("No file at hand? Use a sample document"):
        st.caption("Fictional samples made for your application. A sample is uploaded and checked exactly like a "
                   "real file; nothing is decided in advance.")
        pick = st.selectbox("Sample", list(expect), key=f"sample_pick_{did}_{rtype}",
                            format_func=lambda k: f"{expect[k]['label']}  →  expected: {expect[k]['expect']}")
        if st.button("Use this sample", key=f"sample_use_{did}_{rtype}", icon=":material/upload_file:"):
            filename, data = demo_documents.build(db, user_id, did, rtype, pick)
            _upload_and_check(db, user_id, did, rtype, rule, filename, data, collect)


def _prefill_from_scan(db, user_id: int, did: str, rtype: str, rule, review: dict | None,
                       previous: dict | None = None) -> None:
    """Fill the name and date boxes with what the scan read. The citizen can still change them.

    A box is filled when it is empty, or when it still holds exactly what the previous file's scan
    read (so replacing a file refreshes it). A value the citizen typed is never overwritten.
    """
    fields = (review or {}).get("fields") or {}
    old = previous or {}
    draft = apps.get_draft(db, user_id, did)
    form = draft["form"]
    doc = dict(form["documents"].get(rtype, {}))
    changed = False
    for box, field, wanted in (("name_on_document", "holder_name", rule.name_must_match), ("issue_date", "issue_date", True)):
        current, found = doc.get(box) or "", fields.get(field)
        if wanted and found and found != current and (not current or current == (old.get(field) or "")):
            doc[box], changed = found, True
    if changed:
        apps.save_draft(db, user_id, did, {**form, "documents": {**form["documents"], rtype: doc}})


def _step_documents(db, user_id: int, draft: dict, scheme) -> None:
    did, form = draft["draft_id"], draft["form"]
    st.info("Upload a PDF, JPG or PNG (5 MB at most). Each file is checked straight away: the text is read, the "
            "kind of document is recognised and the details are compared with your application.")
    current = up.current_files(db, user_id, did)
    counters = st.session_state.setdefault("citizen_upload_counter", {})
    missing = [r for r in scheme.required_documents if r not in current]
    if missing and demo_documents.enabled() and st.button(
            "Upload correct samples for all missing documents", key=f"fill_docs_{did}",
            icon=":material/auto_fix_high:", help="Fictional sample files, each checked exactly like a real upload."):
        with st.spinner("Uploading and checking the sample documents…"):
            for rtype in missing:
                key = demo_documents.choices(db, user_id, did, rtype)[0]["key"]
                filename, data = demo_documents.build(db, user_id, did, rtype, key)
                result = document_verification.upload_and_scan(db, user_id, did, rtype, filename, data)
                if result["saved"]:
                    _prefill_from_scan(db, user_id, did, rtype, scheme.required_documents[rtype], result["review"])
                counters[(did, rtype)] = counters.get((did, rtype), 0) + 1
        st.rerun()

    def collect() -> dict:
        documents = {}
        for rtype, rule in scheme.required_documents.items():
            v = counters.get((did, rtype), 0)  # the boxes get new keys after each upload, so they show the saved values
            issued = st.session_state.get(f"di_{did}_{rtype}_{v}")
            saved = form["documents"].get(rtype, {})
            name = st.session_state.get(f"dn_{did}_{rtype}_{v}", saved.get("name_on_document", ""))
            documents[rtype] = {"name_on_document": name if rule.name_must_match else "",
                                "issue_date": issued.isoformat() if issued else saved.get("issue_date", "")}
        return {**form, "documents": documents}

    for rtype, rule in scheme.required_documents.items():
        with st.container(border=True):
            st.markdown(f"**{e(rule.label)}**" + (" " + badge("Uploaded", "forest") if rtype in current else " " + badge("Missing", "gold")),
                        unsafe_allow_html=True)
            accepted = [document_verification.KINDS[k][0] for k in
                        document_verification.allowed_kinds(rule, form["scheme"].get("land_tenure", ""))]
            if accepted:
                st.caption("Accepted: " + ", ".join(accepted) + ".")
            if rtype in current:
                _file_preview(db, user_id, {**current[rtype], "file_id": current[rtype]["file_id"]})
                doc_verification_ui.citizen_result_card(
                    db, document_verification.citizen_review(db, user_id, current[rtype]["file_id"]))
            earlier = up.earlier_files(db, user_id, did, rtype)
            if earlier:
                with st.expander(f"Earlier uploads ({len(earlier)}), kept for the record"):
                    for f in earlier:
                        st.caption(f"{f['name']} · uploaded {f['uploaded_at'][:16].replace('T', ' ')} · "
                                   + ("replaced" if f["status"] == "REPLACED" else "removed"))
            refused = st.session_state.pop(f"scan_refused_{did}_{rtype}", None)
            if refused:
                doc_verification_ui.citizen_result_card(db, None, refused)
            n = counters.get((did, rtype), 0)
            chosen = st.file_uploader("Replace file" if rtype in current else "Choose file", type=["pdf", "jpg", "jpeg", "png"],
                                      key=f"up_{did}_{rtype}_{n}")
            if chosen is not None and st.button("Upload and check", key=f"save_file_{did}_{rtype}", icon=":material/upload:"):
                _upload_and_check(db, user_id, did, rtype, rule, chosen.name, chosen.getvalue(), collect)
            if demo_documents.enabled():
                _sample_picker(db, user_id, did, rtype, rule, collect)
            if rtype in current and st.button("Remove file", key=f"rm_{did}_{rtype}", icon=":material/delete:"):
                up.remove_upload(db, user_id, did, rtype)
                st.rerun()
            doc = form["documents"].get(rtype, {})
            a, b = st.columns(2)
            if rule.name_must_match:
                a.text_input("Name printed on the document", doc.get("name_on_document", ""), key=f"dn_{did}_{rtype}_{n}")
            try:
                issued = date.fromisoformat(doc.get("issue_date", "")) if doc.get("issue_date") else None
            except ValueError:
                issued = None
            b.date_input("Issue date on the document", issued, min_value=date(1960, 1, 1),
                         max_value=date.fromisoformat(demo_date()), format="DD/MM/YYYY", key=f"di_{did}_{rtype}_{n}")
    gate = document_verification.draft_gate(db, user_id, did)
    for b in gate["blocked"]:
        st.error(f"Before you continue: {b}")
    if gate["pending"]:
        st.info("Waiting for manual verification by a case worker: " + ", ".join(gate["pending"])
                   + ". You can continue and submit.")
    back, save, nxt = st.columns([1, 1, 1.4])

    if back.button("Back", key=f"doc_back_{did}", icon=":material/arrow_back:"):
        apps.save_draft(db, user_id, did, collect())
        st.session_state["citizen_step"] = 2
        st.rerun()
    if save.button("Save draft", key=f"doc_save_{did}", icon=":material/save:"):
        apps.save_draft(db, user_id, did, collect())
        st.session_state["citizen_notice"] = "Draft saved."
        st.rerun()
    if nxt.button("Save and continue", key=f"doc_next_{did}", type="primary", icon=":material/arrow_forward:",
                  disabled=bool(gate["blocked"])):
        apps.save_draft(db, user_id, did, collect())
        st.session_state["citizen_step"] = 4
        st.rerun()
    if gate["blocked"]:
        st.caption("Continue is switched off until the problem documents are replaced. Your draft is saved.")


def _kv(pairs: list[tuple[str, str]]) -> None:
    st.markdown('<dl class="kv">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v or 'Not provided')}</dd>" for k, v in pairs) + "</dl>",
                unsafe_allow_html=True)


def _step_review(db, user_id: int, draft: dict, scheme, config, profile: dict) -> None:
    did, form = draft["draft_id"], draft["form"]
    result = apps.validate_draft(db, user_id, did)
    c = form["common"]
    st.subheader("Check your application")
    _kv([("Scheme", scheme.name), ("Name", profile["full_name"]), ("Mobile", c["mobile"]), ("District", c["district"]),
         ("Village or city", c["locality"]), ("Annual household income", _money(c["annual_household_income"]) if c["annual_household_income"] else ""),
         ("Livelihood", ps.LIVELIHOOD_LABELS.get(c["livelihood_sector"], c["livelihood_sector"]))])
    labels = {f.key: f.label for f in scheme.form_fields}
    _kv([(labels[k], v.replace("_", " ").title() if v.isupper() else v)
         for k, v in form["scheme"].items() if k in labels])
    st.markdown("**Documents**")
    files = up.current_files(db, user_id, did)
    for rtype, rule in scheme.required_documents.items():
        d = form["documents"].get(rtype, {})
        st.markdown(f"- {rule.label}: " + (f"{files[rtype]['name']} (name {d.get('name_on_document') or 'n/a'}, issued {d.get('issue_date') or '?'})" if rtype in files else "**missing**"))

    check = eligibility.latest_check(db, user_id, draft["scheme_id"])
    if check is None:
        st.info("You have not run the eligibility screening for this scheme. You can still apply.")
    elif check["outcome"] != eligibility.PRELIMINARY_SATISFIED:
        st.info(f"Your latest screening says: {check['outcome_text']}. You can still submit, and a person "
                   "will review it. This screening is not an official decision.")
    for w in result["warnings"]:
        st.info(w)
    for problem in result["errors"]:
        st.error(problem)
    agree = st.checkbox("I confirm that the information is correct. I understand that I cannot edit it "
                        "after submitting, and I can withdraw the application later.", key=f"agree_{did}")
    back, discard, submit = st.columns([1, 1, 1.6])
    back.button("Back", key=f"rev_back_{did}", icon=":material/arrow_back:",
                on_click=lambda: st.session_state.update(citizen_step=3))
    if discard.button("Discard draft", key=f"rev_discard_{did}", icon=":material/delete:"):
        apps.discard_draft(db, user_id, did)
        st.session_state.pop("citizen_draft", None)
        st.rerun()
    if submit.button("Submit application", key=f"rev_submit_{did}", type="primary", icon=":material/send:",
                     disabled=bool(result["errors"]) or not agree):
        try:
            application_id = apps.submit_draft(db, user_id, did)
        except (apps.InvalidApplication, apps.OpenApplicationExists) as problem:
            st.error(str(problem))
        else:
            st.session_state.pop("citizen_draft", None)
            st.session_state["citizen_notice"] = f"Application {application_id} submitted."
            go("Track Application", app=application_id)
            st.rerun()


def render_new_application(db, user_id: int) -> None:
    if _profile_gate(db, user_id) is None:
        return
    apply_to = st.session_state.pop("citizen_apply_scheme", None)
    if apply_to and not st.session_state.get("citizen_draft"):
        _start(db, user_id, apply_to)  # arrived from a "Start application" button
        if st.session_state.get(PAGE_KEY) != "New Application":
            st.rerun()
    draft_id = st.session_state.get("citizen_draft")
    if not draft_id:
        return _pick_draft(db, user_id)
    try:
        draft = apps.get_draft(db, user_id, draft_id)
    except svc.AccessDenied:
        st.session_state.pop("citizen_draft", None)
        return st.rerun()
    if draft["status"] != "OPEN":
        st.session_state.pop("citizen_draft", None)
        return st.rerun()
    config, scheme, profile = load_scheme_config(), load_scheme_config().schemes[draft["scheme_id"]], ps.get_profile(db, user_id)
    step = st.session_state.get("citizen_step", 0)
    if step == "resume" or not isinstance(step, int):
        progress = apps.draft_progress(db, user_id, draft)
        step = progress["resume_step"] if progress["percent"] < 100 else 4
        st.session_state["citizen_step"] = step
    page_header(scheme.name, f"Draft {draft_id}. Your answers are saved when you press a button below.", eyebrow="New application")
    notice = st.session_state.pop("citizen_notice", None)
    if notice:
        st.success(notice)
    _stepper(step)
    st.button("Back to My Applications", key="close_draft", icon=":material/arrow_back:",
              help="Your saved answers stay in the draft. Use Save draft first to keep what you typed on this step.",
              on_click=go, args=("My Applications",), kwargs={"draft": None})
    if step in (0, 1, 2):
        _step_form(db, user_id, draft, step, scheme, config, profile)
    elif step == 3:
        _step_documents(db, user_id, draft, scheme)
    else:
        _step_review(db, user_id, draft, scheme, config, profile)


# --- My Applications / Track Application ---------------------------------------------


def _withdraw_control(db, user_id: int, application_id: str, prefix: str) -> None:
    with st.expander("Withdraw this application"):
        st.caption("Withdrawing stops the application. You can apply again later. This cannot be undone.")
        reason = st.text_input("Reason (optional)", key=f"{prefix}_reason_{application_id}", max_chars=200)
        sure = st.checkbox("Yes, withdraw this application", key=f"{prefix}_sure_{application_id}")
        if st.button("Withdraw application", key=f"{prefix}_withdraw_{application_id}", disabled=not sure,
                     icon=":material/undo:"):
            try:
                apps.withdraw_application(db, user_id, application_id, reason)
            except (apps.InvalidApplication, svc.AccessDenied) as problem:
                st.error(str(problem))
            else:
                st.session_state["citizen_notice"] = f"Application {application_id} was withdrawn."
                st.rerun()


DASH_STATE = {"DRAFT": ("Draft", "stone", "edit_note"),
              "CORRECTION_REQUIRED": ("Correction required", "terracotta", "error"),
              "PENDING_REVIEW": ("Pending manual review", "gold", "person_search"),
              "IN_PROGRESS": ("Submitted", "forest", "hourglass_top"),
              "CLOSED": ("Closed", "stone", "task_alt"),
              "WITHDRAWN": ("Withdrawn", "stone", "undo")}
DASH_FILTERS = {"All": None, "Drafts": {"DRAFT"}, "Action needed": {"CORRECTION_REQUIRED"},
                "Under review": {"PENDING_REVIEW", "IN_PROGRESS"}, "Closed": {"CLOSED", "WITHDRAWN"}}
DASH_CSS = """<style>
.app-row { display:flex; align-items:center; gap:.9rem; }
.app-ico { flex:0 0 auto; display:inline-flex; align-items:center; justify-content:center; width:2.6rem; height:2.6rem;
  border-radius:12px; font-family:'Material Symbols Rounded'; font-size:1.4rem; }
.app-ico.stone { background:#E8EEF8; color:#334155; } .app-ico.terracotta { background:#FDE2E2; color:#B42323; }
.app-ico.gold { background:#FEF0CC; color:#9A6400; } .app-ico.forest { background:#DBEAFE; color:#1E40AF; }
.app-name { font-weight:650; color:var(--forest-deep); font-size:1.02rem; }
.app-meta { color:var(--stone); font-size:.82rem; }
.app-next { font-size:.88rem; color:var(--charcoal); margin-top:.35rem; }
.app-next b { color:var(--forest-deep); }
.st-key-apps_new button { min-height:2.8rem; font-weight:600; }
</style>"""


def _app_card(row: dict, db, user_id: int) -> None:
    text, tone, icon = DASH_STATE[row["state"]]
    with st.container(border=True, key=f"app_card_{row['id']}"):
        info, action = st.columns([3.2, 1.1], vertical_alignment="center")
        info.markdown(f'<div class="app-row"><span class="app-ico {tone}">{icon}</span><div>'
                      f'<div class="app-name">{e(row["scheme_name"])} {badge(text, tone)}</div>'
                      f'<div class="app-meta">{e(row["id"])} · {e(row["detail"])}</div></div></div>'
                      f'{_progress(row["percent"])}'
                      f'<div class="app-next"><b>Next:</b> {e(row["next_action"])}</div>',
                      unsafe_allow_html=True)
        with action:
            if row["kind"] == "draft":
                st.button("Continue", key=f"apps_resume_{row['id']}", type="primary", width="stretch",
                          icon=":material/play_arrow:", on_click=_resume, args=(row["id"],))
                with st.popover("Discard", width="stretch"):
                    st.caption("This deletes the draft and its uploaded files from your list. It cannot be undone.")
                    if st.button("Yes, discard this draft", key=f"discard_{row['id']}"):
                        apps.discard_draft(db, user_id, row["id"])
                        st.session_state["citizen_notice"] = f"Draft {row['id']} was discarded."
                        st.rerun()
            else:
                urgent = row["state"] == "CORRECTION_REQUIRED"
                st.button("Fix now" if urgent else "Track", key=f"apps_track_{row['id']}",
                          type="primary" if urgent else "secondary", width="stretch",
                          icon=":material/build:" if urgent else ":material/timeline:",
                          on_click=go, args=("Track Application",), kwargs={"app": row["id"]})


def render_applications(db, user_id: int) -> None:
    """The application dashboard: drafts and submitted applications, their state and next step."""
    st.markdown(DASH_CSS, unsafe_allow_html=True)
    head, new = st.columns([3, 1.2], vertical_alignment="bottom")
    with head:
        page_header("My Applications", "Your drafts and submitted applications, what state each one is in "
                    "and what to do next.", eyebrow="Applications")
    with new, st.container(key="apps_new"):
        st.button("Start new application", key="apps_new_button", type="primary", icon=":material/add:",
                  width="stretch", on_click=go, args=("New Application",), kwargs={"draft": None})
    notice = st.session_state.pop("citizen_notice", None)
    if notice:
        st.success(notice)
    rows = apps.application_overview(db, user_id)
    if not rows:
        empty_state("You have no applications yet.", "Start a new application, or explore the schemes first.")
        st.button("Explore Schemes", key="apps_explore", on_click=go, args=("Explore Schemes",))
        return
    count = lambda states: sum(r["state"] in states for r in rows)  # noqa: E731
    stat_cards([("Drafts", count({"DRAFT"})), ("Correction required", count({"CORRECTION_REQUIRED"})),
                ("Pending manual review", count({"PENDING_REVIEW"})),
                ("Submitted", count({"IN_PROGRESS", "PENDING_REVIEW", "CORRECTION_REQUIRED"})),
                ("Closed", count({"CLOSED", "WITHDRAWN"}))])
    choice = st.segmented_control("Show", list(DASH_FILTERS), default="All", key="apps_filter",
                                  label_visibility="collapsed") or "All"
    wanted = DASH_FILTERS[choice]
    shown = [r for r in rows if wanted is None or r["state"] in wanted]
    drafts = [r for r in shown if r["kind"] == "draft"]
    submitted = [r for r in shown if r["kind"] == "application"]
    submitted.sort(key=lambda r: ["CORRECTION_REQUIRED", "PENDING_REVIEW", "IN_PROGRESS", "CLOSED", "WITHDRAWN"].index(r["state"]))
    if drafts:
        st.subheader("Drafts")
        for row in drafts:
            _app_card(row, db, user_id)
    if submitted:
        st.subheader("Submitted applications")
        for row in submitted:
            _app_card(row, db, user_id)
    if not shown:
        empty_state("Nothing in this view.", "Choose another filter above.")


OUTCOME_TEXT = {"SUBMITTED": ("A case worker is checking your document", "gold"),
                "ACCEPTED": ("Accepted by a case worker", "forest"),
                "NOT_ACCEPTED": ("Not accepted. Please send another copy", "terracotta")}


def _reply_control(db, user_id: int, application_id: str, correction_id: int) -> None:
    """Upload a replacement document in answer to a case worker's message, and show what happened."""
    mine = [r for r in corr.citizen_replies(db, user_id, application_id) if r["correction_id"] == correction_id]
    for r in mine:
        text, tone = OUTCOME_TEXT[r["status"]]
        st.markdown(f"Your reply ({e(r['original_name'])}) " + badge(text, tone), unsafe_allow_html=True)
        if r["outcome_note"]:
            st.caption(f"Case worker's note: {r['outcome_note']}")
    if mine and mine[0]["status"] in ("SUBMITTED", "ACCEPTED"):
        return
    types = corr.replaceable_types(db, user_id, correction_id)
    flagged = corr.suggested_type(db, user_id, correction_id)
    with st.form(f"reply_form_{correction_id}", clear_on_submit=True):
        rtype = st.selectbox("Which document are you replacing?", types, format_func=lambda t: t.replace("_", " ").title(),
                             index=types.index(flagged) if flagged in types else 0)
        upload = st.file_uploader("New file (PDF, JPG or PNG)", type=["pdf", "jpg", "jpeg", "png"], key=f"reply_file_{correction_id}")
        note = st.text_input("Short note (optional)", max_chars=300, key=f"reply_note_{correction_id}")
        if st.form_submit_button("Send replacement document", type="primary"):
            if upload is None:
                st.error("Choose a file first.")
            else:
                try:
                    corr.submit_reply(db, user_id, correction_id, rtype, upload.name, upload.getvalue(), note)
                except (up.InvalidUpload, svc.AccessDenied, ValueError) as problem:
                    st.error(str(problem))
                else:
                    st.rerun()


def _ai_help_section(db, user_id: int, application_id: str) -> None:
    """Plain-language help written by AI from this citizen's own recorded facts. It explains; it decides nothing."""
    st.subheader("Plain-language help")
    st.caption("Written by AI from the facts on this page. It explains, it cannot change your application "
               "or tell you a decision.")
    if not ai_service.is_connected():
        ai_not_run_panel("Plain-language help", ai_service.NOT_CONNECTED_TEXT)
        return
    one, two = st.columns(2)
    for column, task, label, key in ((one, citizen_ai.DOCS, "Explain what to fix in my documents", "ai_help_docs"),
                                      (two, citizen_ai.PROGRESS, "Where am I and what next?", "ai_help_progress")):
        if column.button(label, key=f"{key}_{application_id}", icon=":material/auto_awesome:", width="stretch"):
            with st.spinner("Asking the AI service…"):
                st.session_state[key] = (application_id, citizen_ai.help_me(db, user_id, application_id, task))
    for key, title in (("ai_help_docs", "Your documents"), ("ai_help_progress", "Your progress")):
        shown = st.session_state.get(key)
        if shown and shown[0] == application_id:
            result = shown[1]
            if result["status"] != "OK":
                st.error(result["message"] or "The AI did not give a usable answer. Nothing was generated.")
            else:
                r = result["result"]
                ai_panel(title, r["text"] + ("\n" + "\n".join(f"• {p}" for p in r["points"]) if r["points"] else ""),
                         model=result["model"], call_id=result["call_id"], created=result["created_at"])


def render_track(db, user_id: int) -> None:
    page_header("Track Application", "See where an application is and what, if anything, you need to do.",
                eyebrow="Tracking")
    notice = st.session_state.pop("citizen_notice", None)
    if notice:
        st.success(notice)
    mine = apps.list_my_applications(db, user_id)
    if not mine:
        empty_state("You have not submitted an application yet.")
        return
    ids = [a["application_id"] for a in mine]
    names = {a["application_id"]: display_names.clean(f"{a['application_id']} · {a['scheme_name']}") for a in mine}
    wanted = st.session_state.pop("citizen_app", None)
    if wanted in ids:
        st.session_state["track_pick"] = wanted
    elif st.session_state.get("track_pick") not in ids:
        st.session_state["track_pick"] = ids[0]
    chosen = st.selectbox("Application", ids, format_func=names.get, key="track_pick")
    t = apps.application_timeline(db, user_id, chosen)
    tone = STATUS_TONE.get(t["application_status"], "stone")
    stat_cards([("Application ID", chosen), ("Submitted on", t["application_date"]), ("Current stage", t["current_stage"])])
    st.markdown(f"**{e(t['scheme_name'])}** {badge(STATUS_TEXT.get(t['application_status'], t['application_status']), tone)}",
                unsafe_allow_html=True)
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Progress")
        st.markdown(timeline_html(t["timeline"]), unsafe_allow_html=True)
        st.caption(NOT_BUILT)
    with right:
        st.subheader("What you need to do")
        for c in t["corrections"]:
            with st.container(border=True):
                st.markdown("**A case worker asked for a correction**")
                st.write(c["message"])
                st.caption(f"Sent {c['verified_on']}.")
                _reply_control(db, user_id, chosen, c["correction_id"])
        if t["to_fix"]:
            for item in t["to_fix"]:
                with st.container(border=True):
                    st.markdown(f"**{e(item['title'])}**")
                    st.caption(f"Status: {item['status_text']}. {item['how_to_fix'] or item['problem']}")
        elif not t["corrections"]:
            empty_state("Nothing to do right now.")
        details = apps.submitted_details(db, user_id, chosen)
        files = up.application_files(db, user_id, chosen)
        if details:
            with st.expander("What you submitted"):
                st.caption("A frozen copy. It does not change if you edit your profile.")
                _kv([(k.replace("_", " ").title(), str(v)) for k, v in details["application_form"]["common"].items()]
                    + [(k.replace("_", " ").title(), str(v)) for k, v in details["application_form"]["scheme_specific"].items()])
        doc_verification_ui.citizen_application_documents(db, user_id, chosen)
        if files:
            with st.expander("Your documents"):
                for f in files:
                    human = citizen_documents.human_status(db, db.execute("SELECT * FROM uploaded_files WHERE file_id = ?", (f["file_id"],)).fetchone())
                    st.markdown(f"- {f['name']} ({f['size_bytes'] / 1024:.0f} KB) — {human['text']}")
    _ai_help_section(db, user_id, chosen)
    if t["can_withdraw"]:
        _withdraw_control(db, user_id, chosen, "track")


# --- My Messages --------------------------------------------------------------------


def render_messages(db, user_id: int) -> None:
    page_header("My Messages", "Messages from the team, shown only after a person has approved the wording.",
                eyebrow="Messages")
    messages = apps.my_messages(db, user_id)
    if not messages:
        empty_state("No messages yet.", "When the team writes to you about an application, it will appear here.")
        return
    for m in messages:
        with st.container(border=True):
            st.markdown(f"**{e(m['about'])}** &middot; {e(m['application_id'])}", unsafe_allow_html=True)
            st.write(m["message"])
            st.caption(f"Approved on {m['approved_on']}")


# --- the portal ---------------------------------------------------------------------

GATED = {"Check Eligibility", "New Application"}  # these show their own profile prompt

PAGES = {"Home": render_home, "Explore Schemes": render_schemes, "My Profile": render_profile,
         "Check Eligibility": render_eligibility, "New Application": render_new_application,
         "My Applications": render_applications, "Track Application": render_track,
         "My Messages": render_messages}


def render_portal(db, user_id: int, name: str, sign_out, leave) -> None:
    """Draw the whole citizen experience. New citizens start on the profile page."""
    if PAGE_KEY not in st.session_state or st.session_state[PAGE_KEY] not in PAGES:
        returning = db.execute("SELECT applicant_id FROM users WHERE user_id = ?", (user_id,)).fetchone()[0]
        st.session_state[PAGE_KEY] = "Home" if returning or ps.get_profile(db, user_id)["complete"] else "My Profile"
    page = st.session_state[PAGE_KEY]
    render_header(name, leave)
    render_sidebar(db, user_id, page, sign_out)
    PAGES[page](db, user_id)
