
import pytest
from datetime import datetime, timedelta
from types import SimpleNamespace

from main import matches, sla, now


# ==========================================
# SECTION 1: DUPLICATE DETECTION TESTS
# ==========================================

def test_duplicate():
    result = matches(
        "vpn connection failed",
        [(1, "vpn connection failed")]
    )
    assert result[0]["ticket_id"] == 1


def test_empty():
    assert matches("vpn", []) == []


def test_unrelated():
    assert matches(
        "vpn failure",
        [(1, "printer paper")]
    ) == []


def test_identical_similarity_score():
    result = matches(
        "vpn connection failed",
        [(1, "vpn connection failed")]
    )
    assert result[0]["score"] == pytest.approx(1.0)


def test_case_insensitive_matching():
    result = matches(
        "VPN CONNECTION FAILED",
        [(1, "vpn connection failed")]
    )
    assert result[0]["ticket_id"] == 1


def test_empty_text():
    assert matches("", [(1, "")]) == []


def test_stop_words_only():
    assert matches(
        "the and is",
        [(1, "the and is")]
    ) == []


def test_multiple_matching_tickets():
    result = matches(
        "vpn connection failed",
        [
            (1, "vpn connection failed"),
            (2, "vpn connection failed"),
            (3, "printer paper jam")
        ]
    )
    assert {item["ticket_id"] for item in result} == {1, 2}


def test_similarity_ranking():
    result = matches(
        "vpn connection failed",
        [
            (1, "vpn connection failed"),
            (2, "vpn connection")
        ],
        threshold=0.0
    )
    assert result[0]["ticket_id"] == 1
    assert result[0]["score"] >= result[1]["score"]


def test_tie_breaking_by_ticket_id():
    result = matches(
        "vpn connection failed",
        [
            (5, "vpn connection failed"),
            (2, "vpn connection failed")
        ]
    )
    assert [item["ticket_id"] for item in result] == [2, 5]


def test_result_limit():
    candidates = [
        (i, "vpn connection failed")
        for i in range(1, 11)
    ]

    result = matches(
        "vpn connection failed",
        candidates,
        limit=5
    )

    assert len(result) == 5

    unlimited = matches(
        "vpn connection failed",
        candidates,
        limit=None
    )

    assert len(unlimited) == 10


def test_similarity_threshold():
    candidates = [
        (1, "vpn connection failed"),
        (2, "vpn connection")
    ]

    result = matches(
        "vpn connection failed",
        candidates,
        threshold=0.95
    )

    assert len(result) == 1
    assert result[0]["ticket_id"] == 1


# ==========================================
# SECTION 2: SLA CALCULATION TESTS
# ==========================================

def make_ticket(hours=4, resolved=None):
    created = datetime(2026, 12, 8, 10, 0, 0)

    return SimpleNamespace(
        created=created,
        due=created + timedelta(hours=hours),
        resolved=resolved
    )


def test_sla_on_track():
    t = make_ticket()
    assert sla(t, t.created) == "On track"


def test_sla_before_risk_boundary():
    t = make_ticket()

    at = t.created + timedelta(
        hours=2, minutes=59, seconds=59
    )

    assert sla(t, at) == "On track"


def test_sla_exact_risk_boundary():
    t = make_ticket()
    at = t.created + timedelta(hours=3)

    assert sla(t, at) == "At risk"


def test_sla_at_risk():
    t = make_ticket()
    at = t.created + timedelta(hours=3, minutes=30)

    assert sla(t, at) == "At risk"


def test_sla_exact_deadline():
    t = make_ticket()

    assert sla(t, t.due) == "Breached"


def test_sla_after_deadline():
    t = make_ticket()
    at = t.due + timedelta(hours=1)

    assert sla(t, at) == "Breached"


def test_sla_resolved_before_deadline():
    t = make_ticket()
    t.resolved = t.due - timedelta(minutes=30)

    assert sla(t) == "Met"


def test_sla_resolved_at_deadline():
    t = make_ticket()
    t.resolved = t.due

    assert sla(t) == "Met"


def test_sla_resolved_after_deadline():
    t = make_ticket()
    t.resolved = t.due + timedelta(minutes=1)

    assert sla(t) == "Breached"


def test_sla_resolved_status_remains_met():
    t = make_ticket()
    t.resolved = t.due - timedelta(hours=1)

    future = t.due + timedelta(days=2)

    assert sla(t, future) == "Met"


def test_sla_critical_ticket():
    t = make_ticket(hours=2)
    at = t.created + timedelta(minutes=90)

    assert sla(t, at) == "At risk"


def test_sla_low_priority_ticket():
    t = make_ticket(hours=72)
    at = t.created + timedelta(hours=54)

    assert sla(t, at) == "At risk"
