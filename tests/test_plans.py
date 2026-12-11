"""Tests of Benefit plans: database persistence, exact money and validation."""

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from flexpay.plans.models import BenefitPlan

MEAL = {
    "employee_id": 1,
    "benefit": "meal",
    "monthly_amount": "200.00",
}
TRANSPORT = {
    "employee_id": 2,
    "benefit": "transport",
    "monthly_amount": "54.60",
}


@pytest.mark.parametrize(
    ("amount", "expected_cents"),
    [("54.60", 5460), ("0.01", 1), ("21474836.47", 2147483647)],
)
def test_create_plan_commits_exact_money(client, session, amount, expected_cents):
    plan = TRANSPORT | {"monthly_amount": amount}
    response = client.post("/api/plans/", json=plan)

    assert response.status_code == 201
    assert response.json() == plan | {"id": 1}

    # A new session must see the row: it cannot live only in the POST's session.
    with Session(session.get_bind()) as fresh_session:
        saved = fresh_session.get(BenefitPlan, 1)
        assert saved is not None
        assert saved.monthly_amount == Decimal(amount)
        cents = (
            fresh_session.connection()
            .exec_driver_sql(
                "SELECT monthly_amount_cents FROM benefit_plans WHERE id = 1"
            )
            .scalar_one()
        )
        assert type(cents) is int
        assert cents == expected_cents


def test_list_returns_saved_plans(client):
    assert client.get("/api/plans/").json() == []
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    assert client.post("/api/plans/", json=TRANSPORT).status_code == 201

    response = client.get("/api/plans/")

    assert response.status_code == 200
    assert response.json() == [MEAL | {"id": 1}, TRANSPORT | {"id": 2}]


@pytest.mark.parametrize(
    ("params", "ids"),
    [
        ({"employee_id": 1}, [1, 3]),
        ({"benefit": "transport"}, [2, 3]),
        ({"employee_id": 1, "benefit": "transport"}, [3]),
        ({"employee_id": 99}, []),
    ],
)
def test_filter_plans(client, params, ids):
    for plan in (MEAL, TRANSPORT, TRANSPORT | {"employee_id": 1}):
        assert client.post("/api/plans/", json=plan).status_code == 201

    response = client.get("/api/plans/", params=params)

    assert response.status_code == 200
    assert [plan["id"] for plan in response.json()] == ids


@pytest.mark.parametrize(
    "change",
    [
        {"employee_id": 0},
        {"employee_id": -1},
        {"employee_id": 10**30},
        {"benefit": "gym"},
        {"monthly_amount": "0.00"},
        {"monthly_amount": "-1.00"},
        {"monthly_amount": "10.005"},
        {"monthly_amount": "NaN"},
        {"monthly_amount": "21474836.48"},
        {"monthly_amount": "1e40"},
    ],
)
def test_invalid_plan_does_not_change_saved_data(client, change):
    assert client.post("/api/plans/", json=TRANSPORT).status_code == 201

    response = client.post("/api/plans/", json=MEAL | change)

    assert response.status_code == 422
    assert client.get("/api/plans/").json() == [TRANSPORT | {"id": 1}]


@pytest.mark.parametrize(
    "params", [{"employee_id": 0}, {"employee_id": 10**30}, {"benefit": "gym"}]
)
def test_invalid_filters_are_rejected(client, params):
    response = client.get("/api/plans/", params=params)

    assert response.status_code == 422


def test_plans_and_spending_use_separate_tables(client):
    purchase = {
        "employee_id": 1,
        "benefit": "meal",
        "date": "2026-03-02",
        "merchant": "Cafe",
        "amount": "11.00",
    }
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    assert client.get("/api/spending/").json() == []
    assert client.post("/api/spending/", json=purchase).status_code == 201

    assert client.get("/api/plans/").json() == [MEAL | {"id": 1}]
    assert client.get("/api/spending/").json() == [purchase | {"id": 1}]


def test_read_one_plan_by_plan_id(client):
    # One employee can have more than one allocation.
    second = TRANSPORT | {"employee_id": 1}
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    assert client.post("/api/plans/", json=second).status_code == 201

    response = client.get("/api/plans/2")

    assert response.status_code == 200
    assert response.json() == second | {"id": 2}


def test_update_replaces_one_plan_and_commits_exact_amount(client, session):
    assert client.post("/api/plans/", json=MEAL).status_code == 201

    response = client.put("/api/plans/1", json=TRANSPORT)

    assert response.status_code == 200
    assert response.json() == TRANSPORT | {"id": 1}
    assert client.get("/api/plans/?employee_id=1").json() == []
    assert client.get("/api/plans/?employee_id=2").json() == [TRANSPORT | {"id": 1}]
    with Session(session.get_bind()) as fresh_session:
        saved = fresh_session.get(BenefitPlan, 1)
        assert saved.monthly_amount == Decimal("54.60")
        assert saved.benefit == "transport"
        assert saved.employee_id == 2


@pytest.mark.parametrize(
    "body",
    [
        TRANSPORT | {"monthly_amount": "54.601"},
        TRANSPORT | {"benefit": "gym"},
        TRANSPORT | {"employee_id": 0},
        {"monthly_amount": "100.00"},
    ],
)
def test_invalid_update_preserves_the_original_plan(client, body):
    assert client.post("/api/plans/", json=MEAL).status_code == 201

    response = client.put("/api/plans/1", json=body)

    assert response.status_code == 422
    assert client.get("/api/plans/1").json() == MEAL | {"id": 1}


def test_delete_removes_only_the_requested_plan(client, session):
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    assert client.post("/api/plans/", json=TRANSPORT).status_code == 201

    response = client.delete("/api/plans/1")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/api/plans/1").status_code == 404
    assert client.get("/api/plans/").json() == [TRANSPORT | {"id": 2}]
    with Session(session.get_bind()) as fresh_session:
        assert fresh_session.get(BenefitPlan, 1) is None


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
@pytest.mark.parametrize(
    ("plan_id", "expected_status"), [(99, 404), (0, 422), (2_147_483_648, 422)]
)
def test_missing_or_invalid_plan_id(client, method, plan_id, expected_status):
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    body = TRANSPORT if method == "PUT" else None

    response = client.request(method, f"/api/plans/{plan_id}", json=body)

    assert response.status_code == expected_status
    assert client.get("/api/plans/").json() == [MEAL | {"id": 1}]
