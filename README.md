# Thomas Dev Lab V20 — Engineering Intelligence Platform

V20 is a Streamlit adaptation and expansion of the supplied V12 authentication foundation. It preserves the V12 `users` table identity (`id`, `email`, `password_hash`, `created_at`) and Argon2/JWT approach, then adds role-based access, projects, activity records, login-attempt tracking, optional AI assistance, optional GitHub repository metadata lookup, analytics and CSV exports.

## Included modules

- **Authentication:** registration, sign-in, Argon2 password hashing, signed JWT sessions, active-account checks and failed-login throttling.
- **Admin dashboard:** account totals, user directory, account activation/deactivation and role assignment.
- **Roles and permissions:** `admin`, `developer`, `analyst`, `viewer` and default `member` roles. New signups are never administrators unless their email is in the deployment `ADMIN_EMAILS` allowlist.
- **Profiles:** display name and email updates, password changes and token-version invalidation of existing sessions.
- **Activity and security:** application audit events and recent sign-in attempt history.
- **Developer workspace:** create projects, update own project status and store repository URLs.
- **AI assistant (optional):** OpenAI-powered engineering Q&A. Prompts and responses are not stored in the application database; provider processing still applies.
- **GitHub integration (optional):** read public repository metadata; a fine-grained token can be supplied for private repository metadata. This does not push commits or deploy code.
- **Analytics and reports:** project-status and activity summaries, with CSV export.

## Important V12 compatibility and database upgrade

The original V12 database user columns are retained. At startup, the app performs an additive compatibility upgrade for these `users` columns if missing: `display_name`, `role`, `is_active`, `last_login_at`, and `token_version`. It then creates the new `projects`, `activity_logs`, and `login_attempts` tables. The process does not intentionally drop or rename V12 columns or tables.

**Before deploying:** take a PostgreSQL backup. Review `migrations/001_v20_postgres.sql`. The app's startup migration is intentionally additive, but it is not a substitute for a managed migration process for a high-availability production system.

## Deploy to Streamlit Community Cloud

1. Create a GitHub repository, recommended name `thomas-dev-lab-v20`.
2. Upload the *contents* of this folder to the repository root. `app.py`, `requirements.txt`, and `tdl/` must be at the root level.
3. Open <https://share.streamlit.io/> and sign in with GitHub.
4. Choose **Create app**, select the repository, branch `main`, and main file `app.py`.
5. Deploy. The first run will stop until secrets are configured.
6. Open the app's **Settings → Secrets** and add the values below, replacing all placeholders.
7. Save secrets and reboot the app.
8. Register the administrator email that is listed in `ADMIN_EMAILS`.
9. Sign in and verify each module using the deployment checklist.

## Required Streamlit Secrets

```toml
DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
JWT_SECRET = "REPLACE_WITH_A_RANDOM_SECRET_AT_LEAST_32_CHARACTERS_LONG"
ACCESS_TOKEN_MINUTES = 60
ADMIN_EMAILS = "admin@example.com"
```

Generate a random secret locally, for example with Python: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never commit real secrets to GitHub or paste them into chat. Use the database provider's PostgreSQL connection string and ensure the Streamlit Cloud app can reach it.

### Optional integrations

```toml
OPENAI_API_KEY = ""
AI_MODEL = "gpt-4o-mini"
GITHUB_TOKEN = ""
```

- `OPENAI_API_KEY`: enables AI Assistant. AI requests are sent to the configured OpenAI API account and may incur usage charges. Do not submit secrets, credentials, personal information or confidential customer data.
- `GITHUB_TOKEN`: optional fine-grained GitHub token. Grant only the repository metadata/read access needed. Without it, public repositories can be inspected; private repositories require a valid token.

## Local development

```bash
python -m venv .venv
# Activate the environment
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Edit secrets.toml with a real PostgreSQL URL, JWT secret and admin email.
streamlit run app.py
```

## Roles

| Role | Main access |
|---|---|
| admin | All modules, user management, all activity and platform analytics |
| developer | Projects, AI, GitHub, own analytics and profile |
| analyst | Read projects, AI, own analytics and profile |
| viewer | Dashboard, read projects and profile |
| member | Default: create/manage own projects, AI, own analytics and profile |

Administrators can assign roles and disable accounts. The application prevents an administrator from removing their own admin access through the user-management form and prevents disabling/demoting the last active administrator.

## Security and production limitations

This is a deployable development foundation, not a certified or independently audited production SaaS. It includes password hashing, JWT expiry, account-active checks, token-version invalidation on password change, basic failed-login throttling and application audit events. It does **not** currently include email verification, self-service password reset, MFA, formal penetration testing, centralised monitoring/alerting, managed backups, billing, granular team tenancy, or a full OAuth GitHub installation. Streamlit's session model and the chosen hosting/database providers must be assessed for the intended risk level. Configure database backups, restrict administrator emails, rotate secrets, use least-privilege integration tokens and obtain a security review before handling sensitive production data.

## Original source

`original_source/` retains the V12 FastAPI backend modules as a reference. The V20 Streamlit app does not run the original React frontend or FastAPI service. The existing V12 database's user records are intended to remain compatible through additive schema changes; validate against a backup before using a live database.
