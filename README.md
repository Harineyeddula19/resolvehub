# ResolveHub — intermediate portfolio prototype
Local IT service desk: React → FastAPI → SQLAlchemy → PostgreSQL. No paid APIs.

## Windows setup
Extract to a new folder (do not overwrite your existing project). Open it in VS Code. Use the existing resolvehub PostgreSQL database only if it is empty or already uses this exact schema.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Edit `.env` with your actual database password and the generated JWT secret. Never commit it. Then:
```powershell
python seed.py
python -m pytest -v
python -m uvicorn run:app --reload
```
Seed asks for a local demo password (12+ characters). It creates tables and demo accounts without resetting existing accounts. Sign in as admin@demo.local, employee@demo.local or network@demo.local (also hardware, software, access, email). All newly seeded accounts share the chosen demo password; local demonstration only.

Second terminal, from project root:
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173. API docs: http://127.0.0.1:8000/docs. Health: /health.

## Demo
Create two identical Network tickets as employee; sign in as admin; find duplicates; select both and group; resolve the incident. Inspect dashboard. Sign in as network technician to see assigned tickets. Create unrelated tickets to demonstrate false-match avoidance.

## Scope and limitations
Prototype uses four tables, fixed SLA policies, one skill per technician, seeded users, admin-only grouping, in-memory JWT, manual selection of suggested matches, and four logic tests. No Alembic migrations, comments, user administration, persistent duplicate reviews, unlinking, integration tests or production deployment. Audit events are stored but not exposed in UI. No measured NLP accuracy. Dependency versions are not fully locked. Do not claim production readiness. PostgreSQL integration must be verified locally. CI is provided but not run here.
