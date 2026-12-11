"""Tests of Benefit plans: database persistence, exact money and validation."""

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from flexpay.employees.models import Employee
from flexpay.plans.logic import benefit_breakdown, get_payroll_plan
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


@pytest.fixture
def client(client):
    """Plans now belong to existing employees, including in the CRUD tests."""
    for name in ("Ana", "Luis"):
        employee = {
            "name": name,
            "department": "Sales",
            "gross_annual_salary": "30000.00",
        }
        assert client.post("/api/employees/", json=employee).status_code == 201
    return client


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


# --- Employee plans, benefit caps and the Payroll interface ------------------

SUMMARY = "/api/plans/employees/1/summary"
MARCH = {"month": "2026-03"}


def test_unknown_employee_cannot_create_or_take_over_a_plan(client, session):
    unknown = MEAL | {"employee_id": 99}
    assert client.post("/api/plans/", json=unknown).status_code == 422
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    assert client.put("/api/plans/1", json=unknown).status_code == 422
    assert client.get("/api/plans/").json() == [MEAL | {"id": 1}]
    response = client.get("/api/plans/employees/99/summary", params=MARCH)
    assert response.status_code == 404
    with pytest.raises(ValueError, match="does not exist"):
        get_payroll_plan(session, 99, "2026-03")


@pytest.mark.parametrize("month", ["2026-00", "2026-13", "2026-3", "2026-03-01"])
def test_invalid_summary_month(client, month):
    assert client.get(SUMMARY, params={"month": month}).status_code == 422


def test_no_allocations_is_a_valid_zero_plan(client, session):
    assert client.post("/api/plans/", json=TRANSPORT).status_code == 201
    plan = get_payroll_plan(session, 1, "2026-03")
    assert plan.monthly_total == plan.monthly_tax_free == Decimal("0.00")
    assert plan.within_salary_cap
    assert plan.benefits == []


def test_group_meals_before_applying_cap_and_keep_providers_separate(client, session):
    for provider in ("B", "A"):
        offer = {"benefit": "meal", "provider": provider, "monthly_price": "180.00"}
        assert client.post("/api/catalogue/", json=offer).status_code == 201
    for amount in ("120.00", "130.00"):
        plan = MEAL | {"monthly_amount": amount}
        assert client.post("/api/plans/", json=plan).status_code == 201
    assert client.post("/api/plans/", json=TRANSPORT).status_code == 201

    response = client.get(SUMMARY, params=MARCH)
    assert response.status_code == 200
    data = response.json()
    assert data["monthly_total"] == "250.00"
    assert data["monthly_tax_free"] == "220.00"
    assert data["monthly_taxable"] == "30.00"
    assert data["annual_total"] == "3000.00"
    assert data["annual_tax_free"] == "2640.00"
    assert data["annual_taxable"] == "360.00"
    assert len(data["benefits"]) == 1
    assert data["benefits"][0]["catalogue_providers"] == ["A", "B"]
    assert data["benefits"][0]["monthly_limit"] == "220.00"

    plan = get_payroll_plan(session, 1, "2026-03")
    gross = plan.gross_annual_salary / 12
    assert gross - plan.monthly_tax_free == Decimal("2280.00")
    assert gross - plan.monthly_total == Decimal("2250.00")


@pytest.mark.parametrize(
    ("benefit", "amount", "december_free", "annual_free"),
    [
        ("meal", "250.00", "220.00", "2640.00"),
        ("transport", "140.00", "0.04", "1500.00"),
        ("health", "45.00", "41.63", "500.00"),
        ("childcare", "315.00", "315.00", "3780.00"),
        ("training", "12.31", "12.31", "147.72"),
        ("health", "0.01", "0.01", "0.12"),
    ],
)
def test_months_reconcile_to_annual_exemption(
    benefit, amount, december_free, annual_free
):
    months = [
        benefit_breakdown(benefit, Decimal(amount), month, []) for month in range(1, 13)
    ]
    assert months[-1].monthly_tax_free == Decimal(december_free)
    assert sum(row.monthly_tax_free for row in months) == Decimal(annual_free)
    for row in months:
        assert row.annual_tax_free == Decimal(annual_free)
        assert row.monthly_tax_free + row.monthly_taxable == Decimal(amount)


def test_december_uses_remaining_allowances_for_each_benefit(client):
    for code, amount in (("transport", "140.00"), ("health", "45.00")):
        plan = MEAL | {"benefit": code, "monthly_amount": amount}
        assert client.post("/api/plans/", json=plan).status_code == 201
    december = client.get(SUMMARY, params={"month": "2026-12"}).json()
    assert december["monthly_tax_free"] == "41.67"
    assert december["monthly_taxable"] == "143.33"
    assert december["annual_tax_free"] == "2000.00"
    january = client.get(SUMMARY, params={"month": "2027-01"}).json()
    assert january["monthly_tax_free"] == "178.03"


def test_salary_cap_counts_the_full_allocation_and_rechecks_after_edits(
    client, session
):
    assert client.post("/api/plans/", json=MEAL).status_code == 201
    health = MEAL | {"benefit": "health", "monthly_amount": "550.00"}
    assert client.post("/api/plans/", json=health).status_code == 201
    plan = get_payroll_plan(session, 1, "2026-03")
    assert plan.monthly_total == plan.monthly_maximum == Decimal("750.00")
    assert plan.annual_total == plan.annual_salary_cap == Decimal("9000.00")

    changed = health | {"monthly_amount": "550.01"}
    assert client.put("/api/plans/2", json=changed).status_code == 200
    summary = client.get(SUMMARY, params=MARCH).json()
    assert not summary["within_salary_cap"]
    assert summary["monthly_excess"] == "0.01"
    with pytest.raises(ValueError, match="exceeds the salary cap"):
        get_payroll_plan(session, 1, "2026-03")

    assert client.delete("/api/plans/2").status_code == 204
    assert get_payroll_plan(session, 1, "2026-03").monthly_total == Decimal("200.00")


@pytest.mark.parametrize("salary", ["30000.20", "30000.39"])
def test_maximum_never_rounds_up_past_the_exact_salary_cap(client, salary):
    employee = {"name": "Eva", "department": "IT", "gross_annual_salary": salary}
    employee_id = client.post("/api/employees/", json=employee).json()["id"]
    plan = {
        "employee_id": employee_id,
        "benefit": "training",
        "monthly_amount": "750.01",
    }
    assert client.post("/api/plans/", json=plan).status_code == 201
    response = client.get(f"/api/plans/employees/{employee_id}/summary", params=MARCH)
    assert response.json()["monthly_maximum"] == "750.00"
    assert response.json()["monthly_excess"] == "0.01"
    assert not response.json()["within_salary_cap"]


def test_missing_month_and_invalid_employee_id(client):
    assert client.get(SUMMARY).status_code == 422
    assert client.get("/api/plans/employees/0/summary", params=MARCH).status_code == 422


def test_a_salary_change_rechecks_the_current_plan(client, session):
    proposed = MEAL | {"benefit": "childcare", "monthly_amount": "700.00"}
    assert client.post("/api/plans/", json=proposed).status_code == 201
    assert get_payroll_plan(session, 1, "2026-03").within_salary_cap
    session.get(Employee, 1).gross_annual_salary = Decimal("24000.00")
    session.commit()

    data = client.get(SUMMARY, params=MARCH).json()
    assert data["monthly_maximum"] == "600.00"
    assert data["monthly_excess"] == "100.00"
    assert data["benefits"][0]["annual_limit"] is None
    assert data["benefits"][0]["catalogue_providers"] == []
    assert not data["within_salary_cap"]
