
# ResolveHub — Intelligent IT Service Desk Management System

[![CI Checks](https://github.com/Harineyeddula19/resolvehub/actions/workflows/ci.yml/badge.svg)](https://github.com/Harineyeddula19/resolvehub/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1)
![Tests](https://img.shields.io/badge/Tests-55%20Passed-brightgreen)

## Overview

ResolveHub is a full-stack IT service desk management application designed to streamline technical support operations through intelligent ticket management, NLP-based duplicate detection, incident recommendations, automated technician assignment, and SLA monitoring.

The application combines software engineering, natural language processing, database management, REST API development, and automated software testing to address practical IT support challenges.

## Problem Statement

IT support teams frequently encounter:

- Multiple employees reporting similar technical issues.
- Repeated investigation of previously resolved incidents.
- Manual and inefficient technician assignment.
- Difficulty monitoring ticket resolution deadlines.
- Limited visibility into support operations.
- Inconsistent ticket tracking and accountability.

ResolveHub addresses these challenges through a centralized and intelligent support management workflow.

## Key Features

### 1. Ticket Management

- Create and track IT support tickets.
- Categorize tickets by technical issue.
- Assign priority levels.
- Manage ticket status transitions.
- Search and filter tickets.

### 2. NLP-Based Duplicate Ticket Detection

- Uses TF-IDF vectorization and cosine similarity.
- Identifies textually similar support tickets.
- Displays similarity scores.
- Supports human-reviewed duplicate ticket grouping.
- Restricts matching based on relevant ticket categories.

### 3. Intelligent Incident Management

- Groups related tickets into shared incidents.
- Recommends relevant active incidents.
- Identifies related historical incidents.
- Supports recurring issue investigation.
- Resolves grouped tickets through incident resolution.

### 4. Automated Technician Assignment

- Assigns tickets based on technician skills.
- Considers technician workload.
- Supports manual assignment by administrators.

### 5. SLA Monitoring

Tracks ticket resolution deadlines using priority-based SLA policies.

| Priority | Resolution Target |
|----------|-------------------|
| Critical | 2 hours |
| High | 8 hours |
| Medium | 24 hours |
| Low | 72 hours |

The system identifies tickets that are on track, at risk, breached, or resolved.

SLA monitoring uses deterministic business rules rather than a machine learning prediction model.

### 6. Role-Based Access Control

| Role | Responsibilities |
|------|------------------|
| Employee | Report issues and view permitted tickets |
| Technician | View assigned tickets and manage resolution |
| Administrator | Manage tickets, assignments, incidents, and support operations |

Authentication is implemented using JWT-based access tokens and password hashing.

### 7. Operational Dashboard

- Total tickets
- Active tickets
- Resolved tickets
- SLA risk indicators
- SLA breaches
- Recent support activity

### 8. Audit Logging

Records important support operations to provide traceability and accountability.
## Application Showcase

The following screenshots demonstrate ResolveHub's role-based workspaces, ticket management, intelligent recommendations, and incident management workflows using demonstration data.

### 1. Login Interface

Role-based authentication for employees, technicians, and administrators.

![Login Interface](docs/screenshots/login.png)

### 2. Administrator Dashboard

Centralized overview of ticket volumes, resolution status, and SLA performance.

![Administrator Dashboard](docs/screenshots/admin-dashboard.png)

### 3. Ticket Management

Ticket tracking, search, filtering, priority management, and technician assignment.

![Ticket Management](docs/screenshots/ticket-management.png)

### 4. Intelligent Duplicate Detection

TF-IDF and cosine similarity identify potentially related tickets for human review.

![Duplicate Detection](docs/screenshots/duplicate-detection.png)

### 5. Historical Incident Recommendations

Previously resolved incidents are recommended as references for recurring issues.

![Historical Incidents](docs/screenshots/historical-incidents.png)

### 6. Active Incident Recommendations

Related tickets can be linked to existing active incidents.

![Active Incidents](docs/screenshots/active-incidents.png)

### 7. Incident Management

Administrators can manage grouped tickets and resolve shared incidents.

![Incident Management](docs/screenshots/incident-management.png)

### 8. Technician Workspace

Technicians can view assigned tickets, update permitted statuses, and identify related issues.

![Technician Workspace](docs/screenshots/technician-workspace.png)

### 9. Employee Workspace

Employees can report issues and track their own submitted tickets through a restricted interface.

![Employee Workspace](docs/screenshots/employee-workspace.png)

---


## Technology Stack

| Layer | Technologies |
|-------|--------------|
| Frontend | React, JavaScript, CSS, Vite |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| NLP | Scikit-learn, TF-IDF, Cosine Similarity |
| Authentication | JWT, Password Hashing |
| Validation | Pydantic |
| Testing | Pytest, FastAPI TestClient, Swagger UI |
| CI | GitHub Actions |
| Version Control | Git, GitHub |

## System Architecture

```mermaid
flowchart TD
    A[Employee / Technician / Administrator]
    B[React Frontend]
    C[FastAPI REST API]
    D[Authentication and Authorization]
    E[Ticket Management]
    F[NLP Similarity Detection]
    G[Incident Management]
    H[Technician Assignment]
    I[SLA Monitoring]
    J[SQLAlchemy ORM]
    K[(PostgreSQL Database)]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    E --> G
    E --> H
    E --> I
    E --> J
    G --> J
    H --> J
    I --> J
    J --> K
```

## Database Design

The application uses four primary database tables.

| Table | Purpose |
|-------|---------|
| users | User accounts, roles, and technician skills |
| tickets | Support requests, assignments, status, and SLA deadlines |
| incidents | Groups of related support tickets |
| audit_logs | Records of important application operations |

## Duplicate Detection Workflow

1. A user creates a support ticket.
2. The system processes ticket text using TF-IDF.
3. Cosine similarity compares relevant ticket descriptions.
4. Similar tickets are presented as recommendations.
5. An administrator reviews the recommendations.
6. Related tickets can be grouped into an incident.

Similarity scores represent textual similarity, not the probability of a shared root cause.

## Project Structure

```text
resolvehub/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── .env.example
│   ├── main.py
│   ├── requirements.txt
│   ├── run.py
│   ├── seed.py
│   ├── test_api.py
│   └── test_logic.py
├── docs/
│   └── architecture.md
├── frontend/
│   ├── src/
│   │   ├── main.jsx
│   │   └── style.css
│   ├── index.html
│   ├── package.json
│   └── package-lock.json
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12
- Node.js 22 or a compatible version
- PostgreSQL
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Harineyeddula19/resolvehub.git
cd resolvehub
```

### 2. Database Setup

Create a dedicated PostgreSQL user and two databases:

- resolvehub
- resolvehub_test

Ensure the database user owns or has the necessary permissions on both databases.

The test database must remain separate from the application database.

### 3. Backend Setup (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Generate a JWT secret:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Configure the `.env` file:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=resolvehub
DB_USER=resolvehub_user
DB_PASSWORD=your_database_password
JWT_SECRET=your_generated_secret
```

Never commit actual credentials or the `.env` file.

Initialize the database and demo accounts:

```powershell
python seed.py
```

Choose a local demo password when prompted.

Start the backend:

```powershell
python -m uvicorn run:app --reload
```

API documentation:

http://127.0.0.1:8000/docs

### 4. Frontend Setup

Open another terminal from the project root.

```powershell
cd frontend
npm ci
npm run dev
```

Open:

http://localhost:5173

## Demo Accounts

| Account | Role |
|---------|------|
| admin@demo.local | Administrator |
| employee@demo.local | Employee |
| network@demo.local | Network Technician |
| hardware@demo.local | Hardware Technician |
| software@demo.local | Software Technician |
| access@demo.local | Access Technician |
| email@demo.local | Email Technician |

Use the password configured during database seeding.

These accounts are intended for local demonstration only.

## Automated Testing

ResolveHub includes unit/business logic tests and API integration tests.

### Verified Results

| Test Category | Result |
|---------------|--------|
| API integration tests | 31 passed |
| Business logic tests | 24 passed |
| Total automated tests | 55 passed |
| Failed tests | 0 |
| Test pass rate | 100% |
| Frontend production build | Successful |
| GitHub Actions CI | Successful |

The verified CI run completed all 55 backend tests in 2.71 seconds.

One dependency deprecation warning was reported.

The pass rate represents the executed test suite, not total code coverage.

### Test Scenarios

- Authentication and invalid credentials
- Role-based access restrictions
- Ticket visibility
- Ticket creation and input validation
- Automatic and manual technician assignment
- Ticket status transitions
- Duplicate detection
- Incident grouping and resolution
- Active incident recommendations
- Historical incident recommendations
- SLA deadline and boundary conditions
- Dashboard calculations
- Audit logging

### Run Tests Locally

From the backend directory with the virtual environment activated:

```powershell
$env:DB_NAME = "resolvehub_test"
python -m pytest -v
Remove-Item Env:DB_NAME
```

The integration tests include a database safety check to prevent execution against the main application database.

## Continuous Integration

GitHub Actions automatically performs:

1. PostgreSQL test environment initialization.
2. Python environment setup.
3. Backend dependency installation.
4. Automated backend testing.
5. Node.js environment setup.
6. Frontend dependency installation.
7. Frontend production build.

This helps identify regressions when changes are pushed to the repository.

## Demonstration Workflow

1. Sign in as an employee.
2. Create two similar technical support tickets.
3. Sign in as an administrator.
4. Review duplicate ticket recommendations.
5. Group related tickets into an incident.
6. Review technician assignment.
7. Resolve the incident.
8. Monitor ticket and SLA metrics on the dashboard.
9. Review historical incident recommendations for recurring issues.

## Project Limitations

- Designed as a portfolio application rather than a production enterprise platform.
- TF-IDF measures lexical similarity and may miss semantically related issues.
- NLP accuracy has not been evaluated against a large labeled dataset.
- SLA policies are fixed.
- Technicians have a single configured skill.
- User accounts are initialized through database seeding.
- Database schema migrations are not implemented.
- Production deployment and large-scale performance testing are outside the current scope.

## Future Enhancements

- Semantic similarity using sentence embeddings.
- Configurable SLA policies.
- Multi-skill technician assignment.
- Email and in-app notifications.
- Ticket comments and attachments.
- User administration.
- Database migrations.
- Advanced reporting.
- Cloud deployment.

## Learning Outcomes

This project demonstrates practical experience with:

- Full-stack application development
- REST API design
- Relational database integration
- Natural language processing
- Authentication and authorization
- Business logic implementation
- Automated software testing
- Continuous integration
- Git-based version control

## Author

**Yeddula Harine**

GitHub: https://github.com/Harineyeddula19

---

ResolveHub is an independent software engineering portfolio project built using open-source technologies without paid API dependencies.
