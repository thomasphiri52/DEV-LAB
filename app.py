from __future__ import annotations
from datetime import datetime, timezone
from io import StringIO
import csv
import streamlit as st
from sqlalchemy import select, func, desc
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from tdl.database import User, Project, ActivityLog, LoginAttempt, create_database, record_activity, scalar_count, has_permission, ROLE_PERMISSIONS
from tdl.security import hash_password, verify_password, create_access_token, user_from_token, login_is_rate_limited, record_login_attempt
from tdl.integrations import github_repository, ask_ai

st.set_page_config(page_title="Thomas Dev Lab V20", page_icon="🧪", layout="wide", initial_sidebar_state="expanded")

# ---------------- Configuration ----------------
def setting(name: str, default=""):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default

DATABASE_URL = str(setting("DATABASE_URL", ""))
JWT_SECRET = str(setting("JWT_SECRET", ""))
try:
    TOKEN_MINUTES = max(10, min(1440, int(setting("ACCESS_TOKEN_MINUTES", 60))))
except (TypeError, ValueError):
    TOKEN_MINUTES = 60
ADMIN_EMAILS = {x.strip().lower() for x in str(setting("ADMIN_EMAILS", "")).split(",") if x.strip()}
OPENAI_API_KEY = str(setting("OPENAI_API_KEY", ""))
AI_MODEL = str(setting("AI_MODEL", "gpt-4o-mini"))
GITHUB_TOKEN = str(setting("GITHUB_TOKEN", ""))

# ---------------- Styling ----------------
st.markdown("""
<style>
:root{color-scheme:dark}.stApp{background:radial-gradient(ellipse at 75% 0%,#17284b 0%,#080d18 48%);color:#eef2ff}
.block-container{max-width:1450px;padding-top:1.4rem}.tdl-brand{display:flex;align-items:center;gap:11px;font-weight:850;letter-spacing:.13em;color:#f2f5ff}
.tdl-mark{display:inline-flex;width:40px;height:40px;align-items:center;justify-content:center;border-radius:12px;color:#07111f;background:linear-gradient(135deg,#91a3ff,#65e2ef);font-weight:950}
.tdl-eyebrow{color:#91a3ff;letter-spacing:.18em;font-size:.7rem;font-weight:850}.tdl-muted{color:#aeb9d0;line-height:1.65}
[data-testid="stMetric"]{background:rgba(17,26,44,.82);border:1px solid #283653;padding:15px;border-radius:15px}
[data-testid="stForm"]{background:rgba(17,26,44,.72);border:1px solid #283653;border-radius:15px;padding:1rem}
.stButton>button,[data-testid="stFormSubmitButton"]>button{border-radius:10px;border:1px solid #465b85;background:#91a3ff;color:#091222;font-weight:800;min-height:2.55rem}
.stButton>button:hover,[data-testid="stFormSubmitButton"]>button:hover{background:#b0bcff;color:#091222}
[data-testid="stTextInput"] input,[data-testid="stTextArea"] textarea,[data-testid="stSelectbox"] div{border-radius:9px}
.tdl-panel{background:rgba(17,26,44,.78);border:1px solid #283653;border-radius:17px;padding:1.1rem 1.2rem}
footer{visibility:hidden}
</style>
""", unsafe_allow_html=True)


def valid_email(email: str) -> bool:
    if len(email) > 255 or "@" not in email:
        return False
    local, _, domain = email.rpartition("@")
    return bool(local and "." in domain and not domain.startswith(".") and not domain.endswith("."))


def log_action(SessionLocal, actor_id, actor_email, action, details=""):
    with SessionLocal() as db:
        actor = db.get(User, actor_id) if actor_id else None
        record_activity(db, actor, action, details or ("Actor: " + actor_email))
        db.commit()


def page_header(title: str, subtitle: str = ""):
    st.markdown(f"<p class='tdl-eyebrow'>THOMAS DEV LAB / V20</p><h1 style='letter-spacing:-.045em;margin-bottom:.15rem'>{title}</h1><p class='tdl-muted'>{subtitle}</p>", unsafe_allow_html=True)


def bootstrap_admins(SessionLocal):
    if not ADMIN_EMAILS:
        return
    with SessionLocal() as db:
        for email in ADMIN_EMAILS:
            user = db.scalar(select(User).where(User.email == email))
            if user and user.role != "admin":
                user.role = "admin"
                record_activity(db, user, "admin_bootstrap", "Administrator role granted through ADMIN_EMAILS deployment allowlist")
        db.commit()


st.markdown('<div class="tdl-brand"><span class="tdl-mark">TD</span><span>THOMAS <b>DEV LAB</b></span></div>', unsafe_allow_html=True)
st.caption("V20  ·  ENGINEERING INTELLIGENCE PLATFORM")

if not DATABASE_URL or not JWT_SECRET:
    st.warning("Deployment configuration is incomplete. Add DATABASE_URL and JWT_SECRET under Streamlit App → Settings → Secrets.")
    st.code('DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"\nJWT_SECRET = "use-a-random-secret-at-least-32-characters-long"\nADMIN_EMAILS = "your-admin-email@example.com"', language="toml")
    st.stop()
if len(JWT_SECRET) < 32:
    st.error("JWT_SECRET must contain at least 32 characters.")
    st.stop()

@st.cache_resource(show_spinner=False)
def database_resources(url: str):
    return create_database(url)

try:
    engine, SessionLocal = database_resources(DATABASE_URL)
    bootstrap_admins(SessionLocal)
except Exception as exc:
    st.error("Could not initialize the PostgreSQL database. Verify DATABASE_URL, network access and SSL settings.")
    st.caption(f"Technical detail: {type(exc).__name__}: {exc}")
    st.stop()

if "tdl_v20_token" not in st.session_state:
    st.session_state.tdl_v20_token = ""
if "tdl_v20_ai_messages" not in st.session_state:
    st.session_state.tdl_v20_ai_messages = []
identity = user_from_token(st.session_state.tdl_v20_token, JWT_SECRET, SessionLocal) if st.session_state.tdl_v20_token else None
if st.session_state.tdl_v20_token and identity is None:
    st.session_state.tdl_v20_token = ""

# ---------------- Authentication ----------------
if identity is None:
    page_header("Build. Ship. Engineer better.", "A secure workspace for software projects, developer intelligence and platform operations.")
    left, right = st.columns([1.15, .85], gap="large")
    with left:
        st.markdown("<div class='tdl-panel'><p class='tdl-eyebrow'>ENGINEERING INTELLIGENCE</p><h2>One workspace.<br>Seven connected capabilities.</h2><p class='tdl-muted'>Manage users and permissions, organise projects, monitor activity, connect GitHub, explore AI assistance and review platform analytics.</p></div>", unsafe_allow_html=True)
        st.write("")
        c1,c2,c3 = st.columns(3)
        c1.metric("Platform", "V20")
        c2.metric("Core modules", "7")
        c3.metric("Database", "PostgreSQL")
    with right:
        mode = st.radio("Account access", ["Sign in", "Create account"], horizontal=True)
        with st.form("auth_form", clear_on_submit=False):
            email = st.text_input("Email address", placeholder="you@example.com").strip().lower()
            password = st.text_input("Password", type="password", placeholder="At least 10 characters")
            confirm = st.text_input("Confirm password", type="password") if mode == "Create account" else ""
            display_name = st.text_input("Display name", placeholder="Your name") if mode == "Create account" else ""
            submitted = st.form_submit_button("Sign in" if mode == "Sign in" else "Create account", use_container_width=True)
        if submitted:
            if not valid_email(email):
                st.error("Enter a valid email address.")
            elif len(password) < 10 or len(password) > 128:
                st.error("Password must be between 10 and 128 characters.")
            elif mode == "Create account" and password != confirm:
                st.error("The passwords do not match.")
            else:
                try:
                    with SessionLocal() as db:
                        if mode == "Create account":
                            existing = db.scalar(select(User).where(User.email == email))
                            if existing:
                                st.error("An account with this email already exists. Sign in instead.")
                            else:
                                role = "admin" if email in ADMIN_EMAILS else "member"
                                user = User(email=email, display_name=display_name.strip()[:120], password_hash=hash_password(password), role=role)
                                db.add(user)
                                db.flush()
                                record_activity(db, user, "account_created", "Account registered")
                                db.commit()
                                st.success("Account created. Sign in to continue.")
                        else:
                            if login_is_rate_limited(db, email):
                                st.error("Too many unsuccessful attempts. Wait 15 minutes before trying again.")
                            else:
                                user = db.scalar(select(User).where(User.email == email))
                                ok = bool(user and user.is_active and verify_password(password, user.password_hash))
                                record_login_attempt(db, email, ok)
                                if not ok:
                                    if user and not user.is_active:
                                        st.error("This account is disabled. Contact an administrator.")
                                    else:
                                        st.error("Incorrect email or password.")
                                    db.commit()
                                else:
                                    user.last_login_at = datetime.now(timezone.utc)
                                    record_activity(db, user, "login", "Successful sign-in")
                                    db.commit()
                                    st.session_state.tdl_v20_token = create_access_token(user.id, JWT_SECRET, TOKEN_MINUTES, user.token_version)
                                    st.rerun()
                except IntegrityError:
                    st.error("That email address is already registered.")
                except SQLAlchemyError as exc:
                    st.error("The database operation failed. Check the database connection.")
                    st.caption(type(exc).__name__)
    st.divider()
    st.caption("V20 requires administrator allowlisting through ADMIN_EMAILS. New accounts are never granted administrator rights by default.")
    st.stop()

# Fetch a fresh user row for current permissions and UI
with SessionLocal() as db:
    current_user = db.get(User, identity["id"])
    if not current_user or not current_user.is_active:
        st.session_state.tdl_v20_token = ""
        st.rerun()
    user_view = {"id": current_user.id, "email": current_user.email, "display_name": current_user.display_name, "role": current_user.role}

# ---------------- Navigation ----------------
nav_items = ["Overview", "Projects", "AI Assistant", "GitHub Integration", "Analytics & Reports", "My Profile", "Activity & Security"]
if has_permission(current_user, "users:manage"):
    nav_items.insert(1, "Admin & Users")
with st.sidebar:
    st.markdown("### <span style='color:#91a3ff'>TDL</span> Workspace", unsafe_allow_html=True)
    st.caption(user_view["display_name"] or user_view["email"])
    st.caption(f"Role: **{user_view['role'].title()}**")
    page = st.radio("Navigation", nav_items, label_visibility="collapsed")
    st.divider()
    st.caption("V20 ENGINEERING PLATFORM")
    if st.button("Sign out", use_container_width=True):
        log_action(SessionLocal, user_view["id"], user_view["email"], "logout", "User signed out")
        st.session_state.tdl_v20_token = ""
        st.session_state.tdl_v20_ai_messages = []
        st.rerun()

# ---------------- Overview ----------------
if page == "Overview":
    page_header("Platform overview", "Your engineering workspace at a glance.")
    with SessionLocal() as db:
        if has_permission(current_user, "activity:view_all"):
            user_count = scalar_count(db, User)
            project_count = scalar_count(db, Project)
            activity_count = scalar_count(db, ActivityLog)
            active_count = db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) or 0
        else:
            user_count = 1
            project_count = db.scalar(select(func.count()).select_from(Project).where(Project.owner_id == current_user.id)) or 0
            activity_count = db.scalar(select(func.count()).select_from(ActivityLog).where(ActivityLog.user_id == current_user.id)) or 0
            active_count = 1 if current_user.is_active else 0
        recent = db.scalars(select(ActivityLog).where((ActivityLog.user_id == current_user.id) if not has_permission(current_user, "activity:view_all") else True).order_by(desc(ActivityLog.created_at)).limit(8)).all()
    m1,m2,m3,m4 = st.columns(4)
    m1.metric("Users", user_count)
    m2.metric("Active accounts", active_count)
    m3.metric("Projects", project_count)
    m4.metric("Activity events", activity_count)
    st.subheader("Workspace modules")
    cards = [("Admin & Users", "Roles, permissions and account administration", "users:manage"), ("Projects", "Organise engineering work and repositories", "projects:view"), ("AI Assistant", "Get help with development and technical planning", "ai:use"), ("GitHub Integration", "Inspect repository metadata", "github:use"), ("Analytics & Reports", "Explore usage and export reports", "analytics:view_own"), ("Activity & Security", "Review recent account and platform events", "profile:edit")]
    cols = st.columns(3)
    for i,(name,desc,perm) in enumerate(cards):
        with cols[i%3]:
            st.markdown(f"<div class='tdl-panel' style='min-height:130px'><b>{name}</b><p class='tdl-muted'>{desc}</p></div>", unsafe_allow_html=True)
    st.subheader("Recent activity")
    if recent:
        st.dataframe([{"When": x.created_at, "Actor": x.actor_email, "Action": x.action, "Details": x.details} for x in recent], use_container_width=True, hide_index=True)
    else:
        st.info("No activity has been recorded yet.")

# ---------------- Admin and users ----------------
elif page == "Admin & Users":
    page_header("Admin & user management", "Manage access responsibly with role-based permissions.")
    if not has_permission(current_user, "users:manage"):
        st.error("You do not have permission to access this module.")
        st.stop()
    with SessionLocal() as db:
        users = db.scalars(select(User).order_by(User.created_at)).all()
        admins = [u for u in users if u.role == "admin" and u.is_active]
    a,b,c = st.columns(3)
    a.metric("Registered users", len(users))
    b.metric("Active users", sum(1 for u in users if u.is_active))
    c.metric("Administrators", len(admins))
    st.subheader("User directory")
    st.dataframe([{"ID":u.id,"Name":u.display_name,"Email":u.email,"Role":u.role,"Status":"Active" if u.is_active else "Disabled","Joined":u.created_at,"Last login":u.last_login_at} for u in users], use_container_width=True, hide_index=True)
    st.subheader("Update user access")
    options = {f"{u.email} (ID {u.id})":u.id for u in users}
    with st.form("admin_user_form"):
        selected_label = st.selectbox("Select account", list(options))
        target_id = options[selected_label]
        target = next(u for u in users if u.id == target_id)
        new_role = st.selectbox("Role", ["admin","developer","analyst","viewer","member"], index=["admin","developer","analyst","viewer","member"].index(target.role) if target.role in ["admin","developer","analyst","viewer","member"] else 4)
        active = st.checkbox("Account active", value=target.is_active)
        save = st.form_submit_button("Save access changes")
    if save:
        if target.id == current_user.id and (not active or new_role != "admin"):
            st.error("For safety, you cannot disable or remove your own administrator access here.")
        elif target.role == "admin" and target.is_active and (not active or new_role != "admin") and len(admins) <= 1:
            st.error("You cannot remove or disable the last active administrator.")
        else:
            with SessionLocal() as db:
                fresh = db.get(User, target_id)
                fresh.role = new_role
                fresh.is_active = active
                record_activity(db, current_user, "user_access_updated", f"Changed account {fresh.email}: role={new_role}, active={active}")
                db.commit()
            st.success("User access updated.")
            st.rerun()
    with st.expander("Role permissions reference"):
        st.dataframe([{"Role": role, "Permissions": ", ".join(sorted(perms))} for role,perms in ROLE_PERMISSIONS.items()], use_container_width=True, hide_index=True)
        st.caption("The 'member' role is a limited default role. Assign developer, analyst or viewer to enable specific modules. Admin access is restricted to the deployment allowlist and existing administrators.")

# ---------------- Projects ----------------
elif page == "Projects":
    page_header("Developer workspace", "Track projects, delivery status and repository references.")
    can_create = has_permission(current_user, "projects:create")
    with SessionLocal() as db:
        query = select(Project).order_by(desc(Project.updated_at))
        if not has_permission(current_user, "activity:view_all"):
            query = query.where(Project.owner_id == current_user.id)
        projects = db.scalars(query).all()
    if can_create:
        with st.expander("＋ Create a project", expanded=not projects):
            with st.form("create_project"):
                name = st.text_input("Project name", max_chars=160)
                description = st.text_area("Description", max_chars=4000)
                status = st.selectbox("Status", ["Planning","In progress","Review","On hold","Completed"])
                repository = st.text_input("GitHub repository URL (optional)", placeholder="https://github.com/owner/repository")
                create = st.form_submit_button("Create project")
            if create:
                if not name.strip():
                    st.error("Project name is required.")
                else:
                    with SessionLocal() as db:
                        project = Project(owner_id=current_user.id, name=name.strip(), description=description.strip(), status=status, repository=repository.strip())
                        db.add(project)
                        record_activity(db, current_user, "project_created", f"Created project: {name.strip()}")
                        db.commit()
                    st.success("Project created.")
                    st.rerun()
    if not projects:
        st.info("No projects yet. Create your first project to get started.")
    for project in projects:
        with st.expander(f"{project.name}  ·  {project.status}"):
            st.write(project.description or "No description added.")
            if project.repository:
                st.markdown(f"Repository: [{project.repository}]({project.repository})")
            st.caption(f"Created {project.created_at} · Updated {project.updated_at}")
            if project.owner_id == current_user.id and has_permission(current_user, "projects:edit_own"):
                with st.form(f"edit_project_{project.id}"):
                    new_status = st.selectbox("Update status", ["Planning","In progress","Review","On hold","Completed"], index=["Planning","In progress","Review","On hold","Completed"].index(project.status) if project.status in ["Planning","In progress","Review","On hold","Completed"] else 0)
                    new_repo = st.text_input("Repository URL", value=project.repository)
                    update = st.form_submit_button("Update project")
                if update:
                    with SessionLocal() as db:
                        fresh = db.get(Project, project.id)
                        fresh.status = new_status
                        fresh.repository = new_repo.strip()
                        fresh.updated_at = datetime.now(timezone.utc)
                        record_activity(db, current_user, "project_updated", f"Updated project: {fresh.name}")
                        db.commit()
                    st.success("Project updated.")
                    st.rerun()

# ---------------- AI assistant ----------------
elif page == "AI Assistant":
    page_header("AI development assistant", "Get support with architecture, debugging, documentation and delivery planning.")
    if not has_permission(current_user, "ai:use"):
        st.error("Your current role does not have AI assistant access.")
        st.stop()
    if not OPENAI_API_KEY:
        st.info("AI is not connected yet. Add OPENAI_API_KEY under Streamlit App → Settings → Secrets. AI requests are sent to the configured AI provider when enabled; do not paste passwords, API keys, personal data or confidential client material.")
    for msg in st.session_state.tdl_v20_ai_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    prompt = st.chat_input("Ask about software engineering, architecture or debugging…", disabled=not bool(OPENAI_API_KEY))
    if prompt:
        st.session_state.tdl_v20_ai_messages.append({"role":"user","content":prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking…"):
                try:
                    answer = ask_ai(prompt, OPENAI_API_KEY, AI_MODEL)
                    st.markdown(answer)
                    st.session_state.tdl_v20_ai_messages.append({"role":"assistant","content":answer})
                    log_action(SessionLocal, current_user.id, current_user.email, "ai_assistant_used", "AI request submitted; prompt and response are not stored in the database")
                except Exception as exc:
                    st.error(f"AI request failed: {type(exc).__name__}. Check the AI provider configuration and try again.")
    if st.button("Clear conversation"):
        st.session_state.tdl_v20_ai_messages = []
        st.rerun()
    st.caption("Conversation history is held in this Streamlit session only and is not saved as a project record.")

# ---------------- GitHub integration ----------------
elif page == "GitHub Integration":
    page_header("GitHub integration", "Inspect repository metadata and connect project records to source control.")
    if not has_permission(current_user, "github:use"):
        st.error("Your current role does not have GitHub integration access.")
        st.stop()
    if not GITHUB_TOKEN:
        st.info("Public repositories can be inspected without a token. Add GITHUB_TOKEN in Streamlit Secrets to access private repositories. Use a fine-grained, least-privilege token and never paste it into the app or GitHub repository files.")
    with st.form("github_lookup"):
        repo_name = st.text_input("Repository", placeholder="owner/repository")
        inspect_repo = st.form_submit_button("Inspect repository")
    if inspect_repo:
        try:
            data = github_repository(repo_name, GITHUB_TOKEN)
            st.session_state.tdl_github_result = data
            log_action(SessionLocal, current_user.id, current_user.email, "github_repository_inspected", f"Inspected repository metadata: {data['name']}")
        except Exception as exc:
            st.error(f"GitHub lookup failed: {exc if isinstance(exc, ValueError) else type(exc).__name__}")
    data = st.session_state.get("tdl_github_result")
    if data:
        st.subheader(data["name"])
        st.write(data["description"])
        if data["url"]:
            st.markdown(f"[Open repository]({data['url']})")
        g1,g2,g3,g4 = st.columns(4)
        g1.metric("Stars", data["stars"])
        g2.metric("Forks", data["forks"])
        g3.metric("Open issues", data["open_issues"])
        g4.metric("Visibility", data["visibility"])
        st.caption(f"Default branch: {data['default_branch']} · Last updated: {data['updated_at']}")
    st.caption("V20 reads repository metadata from the GitHub REST API. It does not push commits, modify repositories, trigger deployments or manage GitHub permissions.")

# ---------------- Analytics and reports ----------------
elif page == "Analytics & Reports":
    page_header("Analytics & reports", "Understand account activity, project delivery and platform adoption.")
    if not (has_permission(current_user, "analytics:view") or has_permission(current_user, "analytics:view_own")):
        st.error("Your current role does not have analytics access.")
        st.stop()
    is_admin = has_permission(current_user, "activity:view_all")
    with SessionLocal() as db:
        users_total = scalar_count(db, User) if is_admin else 1
        project_q = select(Project)
        activity_q = select(ActivityLog)
        if not is_admin:
            project_q = project_q.where(Project.owner_id == current_user.id)
            activity_q = activity_q.where(ActivityLog.user_id == current_user.id)
        project_rows = db.scalars(project_q).all()
        activity_rows = db.scalars(activity_q.order_by(desc(ActivityLog.created_at)).limit(500)).all()
    p1,p2,p3 = st.columns(3)
    p1.metric("Accounts in scope", users_total)
    p2.metric("Projects in scope", len(project_rows))
    p3.metric("Recorded events", len(activity_rows))
    if project_rows:
        status_counts = {}
        for item in project_rows:
            status_counts[item.status] = status_counts.get(item.status, 0) + 1
        st.subheader("Project status distribution")
        st.bar_chart(status_counts)
    if activity_rows:
        event_counts = {}
        for item in activity_rows:
            event_counts[item.action] = event_counts.get(item.action, 0) + 1
        st.subheader("Activity by event type")
        st.bar_chart(event_counts)
    st.subheader("Export report")
    rows = [{"created_at":x.created_at.isoformat() if x.created_at else "", "actor":x.actor_email, "action":x.action, "details":x.details} for x in activity_rows]
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["created_at","actor","action","details"])
    writer.writeheader()
    writer.writerows(rows)
    st.download_button("Download activity report (CSV)", buffer.getvalue().encode("utf-8"), file_name="thomas_dev_lab_activity_report.csv", mime="text/csv")
    project_buffer = StringIO()
    project_writer = csv.DictWriter(project_buffer, fieldnames=["project_id", "name", "status", "owner_id", "repository", "created_at", "updated_at"])
    project_writer.writeheader()
    project_writer.writerows([{"project_id":x.id,"name":x.name,"status":x.status,"owner_id":x.owner_id,"repository":x.repository,"created_at":x.created_at.isoformat() if x.created_at else "","updated_at":x.updated_at.isoformat() if x.updated_at else ""} for x in project_rows])
    st.download_button("Download project report (CSV)", project_buffer.getvalue().encode("utf-8"), file_name="thomas_dev_lab_project_report.csv", mime="text/csv")
    st.caption("Analytics are based on records stored in this application's database; they are operational summaries, not independently audited business metrics.")

# ---------------- Profile ----------------
elif page == "My Profile":
    page_header("My profile", "Manage your personal workspace details.")
    with SessionLocal() as db:
        user = db.get(User, current_user.id)
        with st.form("profile_form"):
            name = st.text_input("Display name", value=user.display_name or "", max_chars=120)
            email = st.text_input("Email address", value=user.email, max_chars=255)
            save_profile = st.form_submit_button("Save profile")
        if save_profile:
            email = email.strip().lower()
            if not valid_email(email):
                st.error("Enter a valid email address.")
            else:
                collision = db.scalar(select(User).where(User.email == email, User.id != user.id))
                if collision:
                    st.error("That email address is already in use.")
                else:
                    user.display_name = name.strip()
                    user.email = email
                    record_activity(db, user, "profile_updated", "Profile details updated")
                    db.commit()
                    st.success("Profile updated. Refreshing your session.")
                    st.rerun()
    st.subheader("Change password")
    with st.form("password_form"):
        old_password = st.text_input("Current password", type="password")
        new_password = st.text_input("New password", type="password")
        confirm_password = st.text_input("Confirm new password", type="password")
        change_password = st.form_submit_button("Update password")
    if change_password:
        with SessionLocal() as db:
            user = db.get(User, current_user.id)
            if not verify_password(old_password, user.password_hash):
                st.error("Current password is incorrect.")
            elif len(new_password) < 10 or len(new_password) > 128:
                st.error("New password must be between 10 and 128 characters.")
            elif new_password != confirm_password:
                st.error("The new passwords do not match.")
            else:
                user.password_hash = hash_password(new_password)
                user.token_version += 1
                record_activity(db, user, "password_changed", "Password changed; existing sessions invalidated")
                db.commit()
                st.session_state.tdl_v20_token = ""
                st.success("Password updated. All existing sessions have been invalidated; sign in again.")
                st.rerun()

# ---------------- Activity and security ----------------
elif page == "Activity & Security":
    page_header("Activity & security", "Review recorded account activity and access events.")
    with SessionLocal() as db:
        query = select(ActivityLog).order_by(desc(ActivityLog.created_at)).limit(200)
        if not has_permission(current_user, "activity:view_all"):
            query = query.where(ActivityLog.user_id == current_user.id)
        events = db.scalars(query).all()
        attempt_query = select(LoginAttempt).order_by(desc(LoginAttempt.created_at)).limit(100)
        if not has_permission(current_user, "activity:view_all"):
            attempt_query = attempt_query.where(LoginAttempt.email == current_user.email)
        attempts = db.scalars(attempt_query).all()
    st.subheader("Activity log")
    if events:
        st.dataframe([{"When":x.created_at,"Actor":x.actor_email,"Action":x.action,"Details":x.details} for x in events], use_container_width=True, hide_index=True)
    else:
        st.info("No activity events available.")
    st.subheader("Recent sign-in attempts")
    st.dataframe([{"When":x.created_at,"Account":x.email if has_permission(current_user, "activity:view_all") else "Your account","Result":"Successful" if x.succeeded else "Unsuccessful"} for x in attempts], use_container_width=True, hide_index=True)
    st.caption("Security events are application-level audit records. They do not replace provider logs, intrusion detection, independent monitoring or a formal security audit.")

st.divider()
st.caption("© 2026 Thomas Dev Lab · Streamlit · PostgreSQL · SQLAlchemy · Argon2 · JWT")
