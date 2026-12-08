
import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import select, delete
from pwdlib import PasswordHash

from main import (
    Settings, make_app, Base,
    User, Ticket, Incident, Audit
)


PASSWORD = "ResolveHub-Test-2026!"


@pytest.fixture(scope="module")
def environment():
    settings = Settings()

    # Never run integration tests on the main database.
    if settings.DB_NAME != "resolvehub_test":
        pytest.fail("Unsafe database: use resolvehub_test")

    app = make_app()
    engine = app.state.engine
    factory = app.state.factory

    Base.metadata.create_all(engine)

    prefix = uuid4().hex[:10]
    hashed = PasswordHash.recommended().hash(PASSWORD)

    users = {}

    accounts = [
        ("admin", "admin", ""),
        ("employee", "employee", ""),
        ("employee2", "employee", ""),
        ("tech1", "technician", "Network"),
        ("tech2", "technician", "Network"),
        ("hardware", "technician", "Hardware"),
    ]

    with factory() as session:
        for name, role, skill in accounts:
            user = User(
                email=f"{prefix}-{name}@test.local",
                password=hashed,
                role=role,
                skill=skill
            )

            session.add(user)
            session.flush()

            users[name] = {
                "id": user.id,
                "email": user.email
            }

        session.commit()

    try:
        with TestClient(app) as client:
            headers = {}

            for name, user in users.items():
                response = client.post(
                    "/login",
                    json={
                        "email": user["email"],
                        "password": PASSWORD
                    }
                )

                assert response.status_code == 200

                headers[name] = {
                    "Authorization":
                        "Bearer " + response.json()["token"]
                }

            yield {
                "client": client,
                "headers": headers,
                "users": users,
                "factory": factory,
                "prefix": prefix
            }

    finally:
        # Remove only records belonging to test users.
        user_ids = [u["id"] for u in users.values()]

        with factory() as session:
            tickets = list(session.scalars(
                select(Ticket).where(
                    Ticket.creator.in_(user_ids)
                )
            ))

            ticket_ids = [t.id for t in tickets]

            incident_ids = {
                t.incident_id for t in tickets
                if t.incident_id is not None
            }

            session.execute(
                delete(Audit).where(
                    Audit.ticket_id.in_(ticket_ids)
                )
            )

            session.execute(
                delete(Ticket).where(
                    Ticket.id.in_(ticket_ids)
                )
            )

            for incident_id in incident_ids:
                remaining = session.scalar(
                    select(Ticket.id).where(
                        Ticket.incident_id == incident_id
                    ).limit(1)
                )

                if remaining is None:
                    session.execute(
                        delete(Incident).where(
                            Incident.id == incident_id
                        )
                    )

            session.execute(
                delete(User).where(User.id.in_(user_ids))
            )

            session.commit()

        engine.dispose()


def request(env, method, path, role="admin", **kwargs):
    return env["client"].request(
        method,
        path,
        headers=env["headers"][role],
        **kwargs
    )


def create_ticket(
    env,
    title="VPN connection repeatedly disconnecting",
    category="Network",
    priority="High",
    role="employee",
    description=None
):
    response = request(
        env,
        "POST",
        "/tickets",
        role=role,
        json={
            "title": title,
            "description": description or (
                "The company VPN disconnects repeatedly "
                "while accessing internal applications."
            ),
            "category": category,
            "priority": priority
        }
    )

    assert response.status_code == 201, response.text
    return response.json()


def group_tickets(env, ids):
    response = request(
        env,
        "POST",
        "/incidents",
        json={
            "title": "Integration test VPN incident",
            "ticket_ids": ids
        }
    )

    assert response.status_code == 201, response.text
    return response.json()["id"]


def get_ticket(env, ticket_id):
    response = request(env, "GET", "/tickets")

    assert response.status_code == 200

    return next(
        t for t in response.json()
        if t["id"] == ticket_id
    )


# ----------------------------------------
# Health and authentication
# ----------------------------------------

def test_health(environment):
    response = environment["client"].get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_valid_login(environment):
    response = environment["client"].post(
        "/login",
        json={
            "email": environment["users"]["admin"]["email"],
            "password": PASSWORD
        }
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    assert response.json()["token"]


def test_invalid_password(environment):
    response = environment["client"].post(
        "/login",
        json={
            "email": environment["users"]["admin"]["email"],
            "password": "incorrect-password"
        }
    )

    assert response.status_code == 401


def test_unknown_user(environment):
    response = environment["client"].post(
        "/login",
        json={
            "email": "nonexistent@test.invalid",
            "password": PASSWORD
        }
    )

    assert response.status_code == 401


def test_missing_token(environment):
    response = environment["client"].get("/tickets")

    assert response.status_code == 401


def test_invalid_token(environment):
    response = environment["client"].get(
        "/tickets",
        headers={"Authorization": "Bearer invalid-token"}
    )

    assert response.status_code == 401


# ----------------------------------------
# Role-based access
# ----------------------------------------

def test_admin_technicians(environment):
    response = request(
        environment, "GET", "/technicians"
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_employee_admin_access_denied(environment):
    response = request(
        environment, "GET", "/technicians",
        role="employee"
    )

    assert response.status_code == 403


def test_employee_ticket_visibility(environment):
    own = create_ticket(environment)

    other = create_ticket(
        environment,
        role="employee2"
    )

    response = request(
        environment, "GET", "/tickets",
        role="employee"
    )

    assert response.status_code == 200

    ids = {t["id"] for t in response.json()}

    assert own["id"] in ids
    assert other["id"] not in ids


def test_technician_ticket_visibility(environment):
    ticket = create_ticket(environment)

    response = request(
        environment,
        "POST",
        f"/tickets/{ticket['id']}/assign",
        json={
            "user_id":
                environment["users"]["tech1"]["id"]
        }
    )

    assert response.status_code == 200

    response = request(
        environment, "GET", "/tickets",
        role="tech1"
    )

    assert response.status_code == 200

    assert all(
        t["assignee"] ==
        environment["users"]["tech1"]["id"]
        for t in response.json()
    )

    assert ticket["id"] in {
        t["id"] for t in response.json()
    }


# ----------------------------------------
# Ticket creation and validation
# ----------------------------------------

def test_create_ticket(environment):
    ticket = create_ticket(environment)

    assert ticket["status"] == "Open"
    assert ticket["priority"] == "High"
    assert ticket["category"] == "Network"
    assert ticket["sla"] == "On track"


@pytest.mark.parametrize(
    "category,priority",
    [
        ("InvalidCategory", "High"),
        ("Network", "InvalidPriority")
    ]
)
def test_invalid_ticket(environment, category, priority):
    response = request(
        environment,
        "POST",
        "/tickets",
        role="employee",
        json={
            "title": "Validation test",
            "description": "Invalid ticket validation",
            "category": category,
            "priority": priority
        }
    )

    assert response.status_code == 422


def test_short_title(environment):
    response = request(
        environment,
        "POST",
        "/tickets",
        json={
            "title": "A",
            "description": "Test description",
            "category": "Network",
            "priority": "High"
        }
    )

    assert response.status_code == 422


# ----------------------------------------
# Technician assignment
# ----------------------------------------

def test_automatic_assignment(environment):
    ticket = create_ticket(
        environment,
        title="Laptop battery issue",
        category="Hardware",
        description="Laptop battery drains rapidly."
    )

    assert ticket["assignee"] is not None

    with environment["factory"]() as session:
        technician = session.get(
            User, ticket["assignee"]
        )

        assert technician.role == "technician"
        assert technician.skill == "Hardware"


def test_manual_assignment(environment):
    ticket = create_ticket(environment)

    technician_id = environment["users"]["tech2"]["id"]

    response = request(
        environment,
        "POST",
        f"/tickets/{ticket['id']}/assign",
        json={"user_id": technician_id}
    )

    assert response.status_code == 200
    assert response.json()["assignee"] == technician_id


def test_invalid_assignment(environment):
    ticket = create_ticket(environment)

    response = request(
        environment,
        "POST",
        f"/tickets/{ticket['id']}/assign",
        json={
            "user_id":
                environment["users"]["employee"]["id"]
        }
    )

    assert response.status_code == 422


# ----------------------------------------
# Ticket lifecycle
# ----------------------------------------

def test_valid_status_transitions(environment):
    ticket = create_ticket(environment)
    ticket_id = ticket["id"]

    for status in ["In Progress", "Resolved", "Closed"]:
        response = request(
            environment,
            "PATCH",
            f"/tickets/{ticket_id}/status",
            json={"status": status}
        )

        assert response.status_code == 200
        assert response.json()["status"] == status


def test_invalid_status_transition(environment):
    ticket = create_ticket(environment)

    response = request(
        environment,
        "PATCH",
        f"/tickets/{ticket['id']}/status",
        json={"status": "Closed"}
    )

    assert response.status_code == 409


def test_employee_status_denied(environment):
    ticket = create_ticket(environment)

    response = request(
        environment,
        "PATCH",
        f"/tickets/{ticket['id']}/status",
        role="employee",
        json={"status": "In Progress"}
    )

    assert response.status_code == 403


# ----------------------------------------
# Duplicate detection
# ----------------------------------------

def test_duplicate_detection(environment):
    title = "VPN gateway failure " + environment["prefix"]

    first = create_ticket(environment, title=title)
    second = create_ticket(environment, title=title)

    response = request(
        environment,
        "GET",
        f"/tickets/{second['id']}/duplicates"
    )

    assert response.status_code == 200

    assert any(
        item["ticket_id"] == first["id"]
        and item["score"] >= 0.55
        for item in response.json()
    )


def test_different_category_excluded(environment):
    first = create_ticket(
        environment,
        category="Hardware"
    )

    second = create_ticket(
        environment,
        category="Network"
    )

    response = request(
        environment,
        "GET",
        f"/tickets/{second['id']}/duplicates"
    )

    assert response.status_code == 200

    assert first["id"] not in {
        item["ticket_id"]
        for item in response.json()
    }


# ----------------------------------------
# Incident management
# ----------------------------------------

def test_incident_grouping(environment):
    first = create_ticket(environment)
    second = create_ticket(environment)

    incident_id = group_tickets(
        environment,
        [first["id"], second["id"]]
    )

    assert get_ticket(
        environment, first["id"]
    )["incident_id"] == incident_id

    assert get_ticket(
        environment, second["id"]
    )["incident_id"] == incident_id


def test_mixed_category_grouping(environment):
    first = create_ticket(environment)
    second = create_ticket(
        environment, category="Hardware"
    )

    response = request(
        environment,
        "POST",
        "/incidents",
        json={
            "title": "Invalid mixed category incident",
            "ticket_ids": [first["id"], second["id"]]
        }
    )

    assert response.status_code == 409


def test_duplicate_ticket_ids(environment):
    ticket = create_ticket(environment)

    response = request(
        environment,
        "POST",
        "/incidents",
        json={
            "title": "Duplicate ID validation",
            "ticket_ids": [ticket["id"], ticket["id"]]
        }
    )

    assert response.status_code == 409


def test_join_existing_incident(environment):
    first = create_ticket(environment)
    second = create_ticket(environment)
    third = create_ticket(environment)

    incident_id = group_tickets(
        environment,
        [first["id"], second["id"]]
    )

    response = request(
        environment,
        "POST",
        f"/incidents/{incident_id}/tickets",
        params={"ticket_id": third["id"]}
    )

    assert response.status_code == 200

    assert get_ticket(
        environment, third["id"]
    )["incident_id"] == incident_id


def test_incident_resolution(environment):
    first = create_ticket(environment)
    second = create_ticket(environment)

    incident_id = group_tickets(
        environment,
        [first["id"], second["id"]]
    )

    response = request(
        environment,
        "POST",
        f"/incidents/{incident_id}/resolve"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "Resolved"

    for ticket in [first, second]:
        updated = get_ticket(
            environment, ticket["id"]
        )

        assert updated["status"] == "Resolved"
        assert updated["resolved"] is not None


# ----------------------------------------
# Intelligent recommendations
# ----------------------------------------

def test_active_incident_recommendation(environment):
    title = "VPN tunnel instability " + environment["prefix"]

    first = create_ticket(environment, title=title)
    second = create_ticket(environment, title=title)

    incident_id = group_tickets(
        environment,
        [first["id"], second["id"]]
    )

    third = create_ticket(environment, title=title)

    response = request(
        environment,
        "GET",
        f"/tickets/{third['id']}/recommendations"
    )

    assert response.status_code == 200

    assert any(
        item["incident_id"] == incident_id
        for item in response.json()["active_incidents"]
    )


def test_historical_incident_recommendation(environment):
    title = "VPN recurring gateway issue " + environment["prefix"]

    first = create_ticket(environment, title=title)
    second = create_ticket(environment, title=title)

    incident_id = group_tickets(
        environment,
        [first["id"], second["id"]]
    )

    response = request(
        environment,
        "POST",
        f"/incidents/{incident_id}/resolve"
    )

    assert response.status_code == 200

    third = create_ticket(environment, title=title)

    response = request(
        environment,
        "GET",
        f"/tickets/{third['id']}/recommendations"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["possible_recurring_issue"] is True

    assert any(
        item["incident_id"] == incident_id
        for item in data["historical_incidents"]
    )


# ----------------------------------------
# Dashboard and audit logs
# ----------------------------------------

def test_dashboard(environment):
    response = request(
        environment,
        "GET",
        "/dashboard",
        role="employee"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == (
        data["active"] + data["resolved"]
    )

    assert data["at_risk"] >= 0
    assert data["breached"] >= 0


def test_audit_log(environment):
    ticket = create_ticket(environment)

    with environment["factory"]() as session:
        audit = session.scalar(
            select(Audit).where(
                Audit.ticket_id == ticket["id"],
                Audit.action == "Created"
            )
        )

        assert audit is not None

        assert audit.actor == (
            environment["users"]["employee"]["id"]
        )
