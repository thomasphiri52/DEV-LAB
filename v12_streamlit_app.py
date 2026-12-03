from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import streamlit as st
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import DateTime, Integer, String, create_engine, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

st.set_page_config(page_title="Thomas Dev Lab V12", page_icon="🧪", layout="wide")

# ---------- Configuration ----------
def get_setting(name: str, default: Any = None) -> Any:
    try:
        return st.secrets[name]
    except Exception:
        return default


def normalized_database_url(raw: str) -> str:
    # Streamlit-hosted PostgreSQL providers commonly supply postgres:// or postgresql:// URLs.
    if raw.startswith("postgres://"):
        raw = "postgresql+psycopg://" + raw[len("postgres://"):]
    elif raw.startswith("postgresql://"):
        raw = "postgresql+psycopg://" + raw[len("postgresql://"):]
    return raw


DATABASE_URL = get_setting("DATABASE_URL", "")
JWT_SECRET = get_setting("JWT_SECRET", "")
JWT_ALGORITHM = get_setting("JWT_ALGORITHM", "HS256")
try:
    ACCESS_TOKEN_MINUTES = int(get_setting("ACCESS_TOKEN_MINUTES", 30))
except (TypeError, ValueError):
    ACCESS_TOKEN_MINUTES = 30

# ---------- Database and authentication primitives ----------
class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


password_hasher = PasswordHash.recommended()


@st.cache_resource(show_spinner=False)
def get_database(url: str):
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=1800)
    Base.metadata.create_all(bind=engine)  # Starter setup; use migrations for production schema changes.
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def create_token(user_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expires}, JWT_SECRET, algorithm=JWT_ALGORITHM)


def find_user_from_token(token: str, SessionLocal):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = int(payload["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        return None
    with SessionLocal() as db:
        return db.get(User, user_id)


def valid_email(email: str) -> bool:
    if len(email) > 255 or "@" not in email:
        return False
    local, _, domain = email.rpartition("@")
    return bool(local and "." in domain and not domain.startswith(".") and not domain.endswith("."))

# ---------- Styling ----------
st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp { background: radial-gradient(ellipse at 78% 0%, #18284d 0%, #080d18 48%); color: #eef2ff; }
.block-container { max-width: 1180px; padding-top: 2rem; }
.tdl-brand { display:flex; align-items:center; gap:12px; font-weight:800; letter-spacing:.14em; color:#eef2ff; }
.tdl-mark { display:inline-flex; width:42px; height:42px; align-items:center; justify-content:center; border-radius:12px; color:#08111f; background:linear-gradient(135deg,#91a3ff,#65e2ef); font-weight:900; }
.tdl-eyebrow { color:#91a3ff; letter-spacing:.2em; font-size:.72rem; font-weight:800; }
.tdl-hero { padding:2.2rem 0 1.2rem; }
.tdl-hero h1 { font-size:clamp(2.7rem,7vw,5.4rem); line-height:.98; letter-spacing:-.065em; margin:.6rem 0 1rem; color:#f4f6ff; }
.tdl-hero h1 span { color:#91a3ff; }
.tdl-muted { color:#aeb9d0; line-height:1.7; }
.tdl-card { background:rgba(17,26,44,.88); border:1px solid #283653; border-radius:18px; padding:1.35rem; }
[data-testid="stForm"] { background:rgba(17,26,44,.78); border:1px solid #283653; border-radius:16px; padding:1.2rem; }
.stButton>button, [data-testid="stFormSubmitButton"]>button { border-radius:10px; border:0; background:#91a3ff; color:#091222; font-weight:800; min-height:2.7rem; }
.stButton>button:hover, [data-testid="stFormSubmitButton"]>button:hover { background:#b0bcff; color:#091222; }
[data-testid="stTextInput"] input { background:#0b1220; color:#fff; border-color:#344362; border-radius:9px; }
hr { border-color:#283653; }
footer { visibility:hidden; }
</style>
""", unsafe_allow_html=True)

# ---------- Header ----------
st.markdown('<div class="tdl-brand"><span class="tdl-mark">TD</span><span>THOMAS <b>DEV LAB</b></span></div>', unsafe_allow_html=True)
st.caption("V12  ·  STREAMLIT AUTHENTICATION FOUNDATION")
st.markdown('''<section class="tdl-hero">
<p class="tdl-eyebrow">FULL-STACK ENGINEERING WORKSPACE</p>
<h1>Build. Ship.<br><span>Engineer better.</span></h1>
<p class="tdl-muted">A practical engineering workspace with secure account access, signed sessions and persistent user records.</p>
</section>''', unsafe_allow_html=True)

if not DATABASE_URL or not JWT_SECRET:
    st.error("Deployment configuration is incomplete. Add DATABASE_URL and JWT_SECRET under Streamlit App → Settings → Secrets.")
    st.code('DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"\nJWT_SECRET = "replace-with-a-long-random-secret"\nJWT_ALGORITHM = "HS256"\nACCESS_TOKEN_MINUTES = 30', language="toml")
    st.stop()

if len(JWT_SECRET) < 32:
    st.error("JWT_SECRET must contain at least 32 characters. Replace it with a long, randomly generated secret.")
    st.stop()

try:
    engine, SessionLocal = get_database(normalized_database_url(DATABASE_URL))
except Exception as exc:
    st.error("Could not connect to PostgreSQL. Check DATABASE_URL, database availability and SSL settings.")
    st.caption(f"Technical detail: {type(exc).__name__}: {exc}")
    st.stop()

if "tdl_token" not in st.session_state:
    st.session_state.tdl_token = ""

current_user = find_user_from_token(st.session_state.tdl_token, SessionLocal) if st.session_state.tdl_token else None
if st.session_state.tdl_token and current_user is None:
    st.session_state.tdl_token = ""

left, right = st.columns([1.15, 0.85], gap="large")
with left:
    st.markdown('<div class="tdl-card">', unsafe_allow_html=True)
    st.markdown("#### Platform overview")
    st.markdown("**Authentication foundation**")
    st.write("• Account registration and sign-in\n\n• Argon2 password hashing\n\n• JWT-based session validation\n\n• PostgreSQL-backed user records")
    st.divider()
    st.caption("V12 is a development foundation, not a fully audited production identity service.")
    st.markdown('</div>', unsafe_allow_html=True)

with right:
    if current_user:
        st.markdown('<div class="tdl-card">', unsafe_allow_html=True)
        st.markdown('<p class="tdl-eyebrow">AUTHENTICATED SESSION</p>', unsafe_allow_html=True)
        st.success("You are signed in.")
        st.subheader(current_user.email)
        st.write(f"User ID: {current_user.id}")
        st.write(f"Account created: {current_user.created_at.strftime('%Y-%m-%d %H:%M UTC') if current_user.created_at else 'Not available'}")
        if st.button("Sign out", use_container_width=True):
            st.session_state.tdl_token = ""
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
    else:
        mode = st.radio("Account access", ["Create account", "Sign in"], horizontal=True, label_visibility="visible")
        with st.form("auth_form", clear_on_submit=False):
            email = st.text_input("Email address", placeholder="you@example.com").strip().lower()
            password = st.text_input("Password", type="password", placeholder="At least 10 characters")
            confirm = ""
            if mode == "Create account":
                confirm = st.text_input("Confirm password", type="password", placeholder="Repeat your password")
            submitted = st.form_submit_button("Create account" if mode == "Create account" else "Sign in", use_container_width=True)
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
                        user = db.scalar(select(User).where(User.email == email))
                        if mode == "Create account":
                            if user:
                                st.error("An account with this email already exists. Sign in instead.")
                            else:
                                new_user = User(email=email, password_hash=password_hasher.hash(password))
                                db.add(new_user)
                                db.commit()
                                st.success("Account created. Select Sign in to access your workspace.")
                        else:
                            if not user or not password_hasher.verify(password, user.password_hash):
                                st.error("Incorrect email or password.")
                            else:
                                st.session_state.tdl_token = create_token(user.id)
                                st.success("Signed in successfully.")
                                st.rerun()
                except IntegrityError:
                    st.error("That email address is already registered.")
                except SQLAlchemyError as exc:
                    st.error("The database operation failed. Check the database connection and try again.")
                    st.caption(f"Technical detail: {type(exc).__name__}")

st.divider()
footer_left, footer_right = st.columns(2)
footer_left.caption("© 2026 Thomas Dev Lab")
footer_right.caption("Streamlit · Python · PostgreSQL · Argon2 · JWT")
