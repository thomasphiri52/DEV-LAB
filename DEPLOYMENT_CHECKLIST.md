# V20 Deployment Checklist

## Before upload
- [ ] Extract the ZIP and inspect the folder contents.
- [ ] Back up the V12 PostgreSQL database.
- [ ] Review `migrations/001_v20_postgres.sql`.
- [ ] Confirm the V12 database connection string works and supports SSL.
- [ ] Generate a new private JWT secret (at least 32 characters).
- [ ] Choose the exact administrator email and place it in `ADMIN_EMAILS`.

## GitHub
- [ ] Create a private repository named `thomas-dev-lab-v20`.
- [ ] Upload the contents of the extracted folder to the repository root.
- [ ] Confirm `app.py`, `requirements.txt`, `tdl/`, `.streamlit/` and `migrations/` are at root.
- [ ] Confirm `.streamlit/secrets.toml` is NOT committed.

## Streamlit Community Cloud
- [ ] Create app from the GitHub repository, branch `main`, main file `app.py` (select Python 3.11 in Advanced settings for the most conservative dependency compatibility).
- [ ] Deploy once to initialise the app.
- [ ] Add required secrets: `DATABASE_URL`, `JWT_SECRET`, `ACCESS_TOKEN_MINUTES`, `ADMIN_EMAILS`.
- [ ] Reboot app and confirm database initialization succeeds.
- [ ] Register using the email in `ADMIN_EMAILS`; verify the account receives admin role.
- [ ] Optionally add `OPENAI_API_KEY`, `AI_MODEL`, and `GITHUB_TOKEN`. If enabling AI, install `requirements-ai.txt` instead of `requirements.txt`, or add `openai>=1.82.1,<3.0` to the main requirements file.

## Functional tests
- [ ] Register a normal member account and confirm it is not an admin.
- [ ] Sign in and sign out.
- [ ] Create a project and update its status.
- [ ] Update profile and change password; verify existing sessions are invalidated.
- [ ] Confirm login-attempt throttling after repeated failed attempts.
- [ ] As admin, assign developer/analyst/viewer/member roles and disable a test account.
- [ ] Confirm non-admin users cannot see the Admin & Users page.
- [ ] Inspect activity logs and export the CSV report.
- [ ] Test a public GitHub repository; test a private repository only if a least-privilege token is configured.
- [ ] Test AI only after adding a valid OpenAI API key and confirming account billing/limits.
- [ ] Confirm project and user data persists after app reboot.

## Production readiness (separate work)
- [ ] Configure automated database backups and test restoration.
- [ ] Set up centralised error monitoring and alerting.
- [ ] Complete security and privacy review, including Streamlit session handling.
- [ ] Add email verification, password reset and MFA if required by the threat model.
- [ ] Define data retention, incident response and access review procedures.
