# Changelog

## V20 — Engineering Intelligence Platform

Built on the supplied V12 Streamlit Edition. Preserves the V12 users table identity and Argon2/JWT account approach, with additive PostgreSQL compatibility changes.

### Added
- Admin dashboard and user directory.
- Role-based permissions: admin, developer, analyst, viewer and member.
- User profiles and password changes.
- Token-version session invalidation after password changes.
- Activity audit log and login-attempt throttling/history.
- Project workspace with owner-scoped project editing.
- Optional OpenAI engineering assistant.
- Optional GitHub repository metadata lookup.
- Analytics dashboards and CSV exports for activity and projects.
- V12-to-V20 additive database upgrade script and deployment checklist.

### Not included in this release
- Email verification, password reset, MFA, subscription billing, team tenancy, GitHub commit/push/deployment actions, centralised alerting and formal security certification.


## Deployment dependency fix
- Simplified the core dependency set and relaxed exact pins to compatible major-version ranges.
- Moved the OpenAI SDK into `requirements-ai.txt` because the AI client is imported only when the AI feature is used. This prevents an optional integration from blocking the base Streamlit installation.
- Added a Python 3.11 deployment recommendation to the deployment checklist.
