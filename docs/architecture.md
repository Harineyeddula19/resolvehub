# ResolveHub — System Architecture

## 1. System overview

ResolveHub is an IT service desk portfolio application for reporting technical issues, assigning technicians, detecting similar tickets, grouping incidents and monitoring service-level deadlines. It combines a React frontend, FastAPI REST backend and PostgreSQL database. Recommendations assist administrators; they do not automatically establish a common root cause.

## 2. High-level architecture

```mermaid
flowchart TD
    U[Employee / Technician / Administrator] --> F[React frontend]
    F -->|JSON / Bearer JWT| A[FastAPI REST API]
    A --> V[Validation and access control]
    V --> B[Ticket and incident business logic]
    B --> N[TF-IDF and cosine similarity]
    B --> S[SLA and assignment rules]
    B --> O[SQLAlchemy ORM]
    O --> P[(PostgreSQL)]
```

## 3. Technology stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React, JavaScript, CSS, Vite | Role-specific views and API interaction |
| API | FastAPI, Pydantic | Routing, request validation and authorization |
| Persistence | SQLAlchemy, psycopg, PostgreSQL | Relational storage and transactions |
| NLP | scikit-learn | TF-IDF vectorization and cosine similarity |
| Authentication | PyJWT, pwdlib | Signed tokens and password hashing |
| Testing | Pytest, FastAPI TestClient | Logic and API integration tests |
| CI | GitHub Actions | Automated backend checks and frontend build |

## 4. Backend architecture

`backend/main.py` defines configuration, ORM models, similarity and SLA functions, and the `make_app()` application factory. The factory creates the database engine, session factory, middleware and API routes. Request dependencies provide database sessions and authenticated users. `backend/run.py` is the application entry point; `backend/seed.py` supports local demo initialization.

Database settings are loaded through Pydantic Settings from environment variables or the backend `.env` file. Actual credentials must remain outside version control. The JWT secret must contain at least 32 characters. CORS permits the two local Vite origins on port 5173.

## 5. Frontend architecture

The React client communicates with the backend through JSON REST requests and supplies a bearer token for authenticated operations. Role-specific views support ticket reporting, ticket management, dashboards and administrative incident workflows. The backend remains responsible for enforcing permissions; frontend visibility is not an authorization boundary.

## 6. Database architecture

```mermaid
erDiagram
    USERS ||--o{ TICKETS : creates
    USERS o|--o{ TICKETS : assigned_to
    INCIDENTS o|--o{ TICKETS : groups
    USERS ||--o{ AUDIT_LOGS : performs
    TICKETS ||--o{ AUDIT_LOGS : records
    USERS {
        int id PK
        string email UK
        string password
        string role
        string skill
    }
    TICKETS {
        int id PK
        string title
        string description
        string category
        string priority
        string status
        int creator FK
        int assignee FK
        int incident_id FK
        datetime created
        datetime due
        datetime resolved
    }
    INCIDENTS {
        int id PK
        string title
        string status
    }
    AUDIT_LOGS {
        int id PK
        int actor FK
        string action
        int ticket_id FK
        datetime created
    }
```

The password column stores a password hash. Ticket assignee, incident membership and resolution timestamp are nullable. User email is unique, and ticket assignee is indexed. Timestamps are stored as timezone-naive UTC by convention. Foreign keys preserve references between records.

## 7. Authentication and authorization

Login verifies the supplied password against the stored hash using pwdlib. Successful login returns a JWT signed using HS256, containing the user ID as subject and a four-hour expiry, alongside the user's role. Protected requests decode the token and retrieve the user from the database.

| Operation | Employee | Technician | Administrator |
|---|---|---|---|
| Create ticket | Yes | Yes | Yes |
| View tickets/dashboard | Own created tickets | Assigned tickets | All tickets |
| Change ticket status | No | Assigned tickets | All tickets |
| Find active duplicates | No | Within assigned tickets | All eligible tickets |
| View incident recommendations | No | No | Yes |
| List technicians / manual assignment | No | No | Yes |
| Create, join or resolve incidents | No | No | Yes |

Invalid credentials or tokens are rejected; unauthorized role operations return HTTP 403. Tickets outside a user's visibility scope return HTTP 404. The role matrix describes the three intended seeded roles.

## 8. Ticket lifecycle

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> InProgress
    InProgress --> Resolved
    Resolved --> Closed
    Resolved --> InProgress
```

Ticket creation validates category and priority, assigns a technician when available, calculates the SLA deadline and records a creation audit event. Supported categories are Network, Hardware, Software, Access and Email. Titles must contain 3–200 characters and descriptions 5–5000 characters.

Individual status changes follow the diagram. Reopening a resolved ticket clears its resolution timestamp but retains its original deadline. Grouped tickets cannot be changed through the individual status endpoint; incident resolution directly resolves all member tickets.

## 9. NLP-based duplicate detection

The duplicate endpoint accepts active, ungrouped tickets. Candidates exclude the source ticket and must be visible to the requester, belong to the same category, be active and ungrouped, and have been created within the preceding 30 days.

```mermaid
flowchart TD
    Q[Ticket title and description] --> C[Filter eligible candidates]
    C --> T[Fit TF-IDF on query and candidate texts]
    T --> S[Calculate cosine similarity]
    S --> R[Filter scores at 0.55 or above]
    R --> O[Sort and return up to five matches]
```

TF-IDF uses English stop words and unigram/bigram features. Cosine similarity compares the query vector with candidate vectors. Results are rounded to three decimal places, sorted by descending score and ascending ticket ID for ties. Empty candidate sets or vectorization ValueErrors produce no matches.

The 0.55 threshold is an uncalibrated baseline. Similarity is lexical overlap, not a probability, measured accuracy or proof of shared root cause.

## 10. Incident recommendations and recurring issues

The administrator-only recommendations endpoint returns three independent result groups for an active, ungrouped source ticket.

| Group | Candidate eligibility | Threshold | Maximum results |
|---|---|---:|---:|
| Active duplicates | Active ungrouped same-category tickets from last 30 days | 0.55 | 5 tickets |
| Active incidents | Active same-category tickets belonging to open incidents | 0.55 | 5 incidents |
| Historical incidents | Resolved or closed same-category tickets belonging to resolved incidents | 0.40 | 5 incidents |

Each candidate group is vectorized separately. Incident recommendations aggregate matching member tickets by incident ID and use the maximum member similarity as the incident score. The response includes matched ticket IDs, incident title and status. Incident searches do not impose the 30-day restriction. A nonempty historical result sets `possible_recurring_issue` to true; this is a heuristic, not a confirmed recurrence.

```mermaid
flowchart TD
    T[Active ungrouped ticket] --> R[Generate recommendations]
    R --> D[Active duplicates]
    R --> A[Active incidents]
    R --> H[Historical incidents]
    D --> G[Administrator may create incident]
    A --> J[Administrator may join open incident]
    H --> I[Historical reference / possible recurrence]
```

Administrators create incidents from at least two distinct, active, ungrouped tickets of the same category. Existing open incidents accept active, ungrouped tickets with matching category. Resolved incidents cannot accept new tickets. Similarity recommendations are advisory: grouping validates eligibility but does not enforce a similarity threshold.

Incident creation, joining and resolution use row-level locks and transactions. Resolving an incident updates its status and all member tickets, records resolution timestamps and creates audit events in one transaction.

## 11. Automated technician assignment

On ticket creation, the backend selects technicians whose skill matches the ticket category. It counts each technician's Open and In Progress tickets and chooses the lowest workload, breaking ties by user ID. If no technician matches, the ticket remains unassigned.

A PostgreSQL transaction-level advisory lock serializes automatic and manual assignment decisions using the same lock key. Administrators may manually assign a valid technician; manual assignment does not require a matching skill or enforce an active-ticket restriction. This mechanism reduces assignment races but does not serialize every operation that changes workload.

## 12. SLA monitoring

| Priority | Deadline from creation |
|---|---:|
| Critical | 2 hours |
| High | 8 hours |
| Medium | 24 hours |
| Low | 72 hours |

For unresolved tickets, elapsed time below 75% of the allowed duration is On track; at or above 75% but before the deadline is At risk; at or after the deadline is Breached. For resolved tickets, resolution at or before the deadline is Met; later resolution is Breached.

SLA calculations use continuous elapsed hours, not business calendars. The status is computed when ticket or dashboard data is requested. No background notification scheduler or machine-learning SLA prediction is implemented.

## 13. Audit logging and dashboards

Audit events store actor ID, ticket ID, action and UTC creation timestamp. Events are recorded for ticket creation, status changes, manual assignment, incident grouping, joining and incident resolution. Audit records are persisted alongside the corresponding business transaction. There is no dedicated audit retrieval endpoint in the current backend.

Dashboards aggregate total tickets, active tickets, resolved/closed tickets, at-risk tickets and breached tickets within the authenticated user's visibility scope. Breached counts can include previously resolved tickets that missed their deadlines.

## 14. REST API reference

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Database connectivity check |
| POST | `/login` | Authenticate and issue token |
| GET | `/tickets` | List visible tickets |
| POST | `/tickets` | Create and automatically assign ticket |
| PATCH | `/tickets/{i}/status` | Update individual ticket status |
| GET | `/technicians` | List technicians (admin) |
| POST | `/tickets/{i}/assign` | Manual assignment (admin) |
| GET | `/tickets/{i}/duplicates` | Find active duplicates (staff) |
| GET | `/tickets/{i}/recommendations` | Incident recommendations (admin) |
| POST | `/incidents` | Create incident (admin) |
| GET | `/incidents` | List incidents (admin) |
| POST | `/incidents/{i}/tickets` | Join existing incident (admin) |
| POST | `/incidents/{i}/resolve` | Resolve incident (admin) |
| GET | `/dashboard` | Role-scoped metrics |

The join endpoint accepts `ticket_id` as a query parameter. Interactive API documentation is available locally at `http://127.0.0.1:8000/docs`.

## 15. Testing and validation

The successful GitHub Actions run reported 55 passed tests (31 API integration cases and 24 logic cases) and one dependency deprecation warning. Tests cover authentication, access restrictions, ticket validation, assignment, status transitions, duplicate detection, incident creation and joining, historical recommendations, dashboard metrics, audit records and SLA boundaries.

Integration tests use the separate `resolvehub_test` database and reject other database names. Passing tests demonstrate the behavior covered by the suite; they do not establish complete code coverage, NLP accuracy or production readiness.

## 16. Continuous integration

```mermaid
flowchart LR
    P[Push or pull request] --> C[GitHub Actions]
    C --> D[PostgreSQL test service]
    D --> B[Install Python dependencies]
    B --> T[Run Pytest]
    T --> N[Install frontend dependencies]
    N --> F[Build frontend]
```

The workflow is stored in `.github/workflows/ci.yml`. The corrected workflow supplies an isolated PostgreSQL integration test environment and required application configuration. The verified run completed successfully, including the frontend build. CI validates the application but does not deploy it.

## 17. Current limitations

- Four-table schema, fixed categories and SLA policies, and one skill per technician.
- Seeded accounts; no user administration, password recovery or token revocation endpoint.
- Lexical similarity thresholds are not calibrated against a labeled dataset; vectorization occurs per request.
- No automatic root-cause confirmation, persistent recommendation review or incident unlinking.
- No dedicated audit retrieval endpoint, database migration framework or background SLA notifications.
- Local development configuration; production deployment, load testing and comprehensive concurrency validation are outside the verified scope.

## 18. Future enhancements

Potential improvements include schema migrations, configurable SLA policies, multi-skill technician profiles, indexed or cached similarity search, labeled NLP evaluation, persistent recommendation feedback, audit history views, user administration, additional concurrency tests and production deployment configuration. These are proposed enhancements, not implemented features.
