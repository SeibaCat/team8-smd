"""Tests of the Savings & budgets report module: its logic and its API.

Expected amounts are worked out by hand with the IRPF scale in the README:
tax on €30,000 = 12,450 x 19 % + 7,750 x 24 % + 9,800 x 30 % = €7,165.50.
"""

from decimal import Decimal

import pytest

from flexpay.savings.logic import compare_tax

YEAR = 2026

ANA_EMPLOYEE = {"name": "Ana", "department": "Sales", "gross_annual_salary": "30000.00"}
LUIS_EMPLOYEE = {"name": "Luis", "department": "IT", "gross_annual_salary": "45000.00"}

ANA = {
    "employee_id": 1,
    "gross_annual_salary": "30000.00",
    "monthly_flexible_amount": "200.00",
}
LUIS = {
    "employee_id": 2,
    "gross_annual_salary": "45000.00",
    "monthly_flexible_amount": "0.00",
}


@pytest.fixture
def employees(client):
    """Ana (id 1, Sales, €30,000) and Luis (id 2, IT, €45,000) in Employees."""
    for employee in (ANA_EMPLOYEE, LUIS_EMPLOYEE):
        assert client.post("/api/employees/", json=employee).status_code == 201
    return client


# ---------- the logic ----------


def test_tax_with_and_without_the_plan():
    # €200 a month -> €2,400 a year: tax on €27,600 = 2,365.50 + 1,860 + 2,220
    result = compare_tax(Decimal("30000.00"), Decimal("2400.00"))

    assert result.income_tax_without_plan == Decimal("7165.50")
    assert result.taxable_base_with_plan == Decimal("27600.00")
    assert result.income_tax_with_plan == Decimal("6445.50")
    assert result.annual_saving == Decimal("720.00")
    assert result.monthly_saving == Decimal("60.00")
    assert result.within_salary_cap


def test_no_flexible_amount_saves_nothing():
    result = compare_tax(Decimal("45000.00"), Decimal("0.00"))

    assert result.annual_saving == Decimal("0.00")
    assert result.income_tax_with_plan == result.income_tax_without_plan


def test_never_more_than_the_30_percent_cap_is_tax_free():
    # €10,000 is over the cap of €30,000 x 30 % = €9,000: only €9,000 counts.
    result = compare_tax(Decimal("30000.00"), Decimal("10000.00"))

    assert result.annual_salary_cap == Decimal("9000.00")
    assert not result.within_salary_cap
    assert result.annual_tax_free == Decimal("9000.00")
    assert result.taxable_base_with_plan == Decimal("21000.00")


def test_only_the_tax_free_part_of_benefits_lowers_the_tax():
    # €3,000 of benefits, of which only €1,500 is tax free (e.g. transport cap)
    result = compare_tax(Decimal("30000.00"), Decimal("3000.00"), Decimal("1500.00"))

    assert result.annual_tax_free == Decimal("1500.00")
    assert result.taxable_base_with_plan == Decimal("28500.00")
    # 1,500 x 30 % (the bracket of €28,500 to €30,000)
    assert result.annual_saving == Decimal("450.00")


# ---------- scenarios: create, read, update, delete ----------


def test_create_a_scenario(employees):
    response = employees.post("/api/savings/", json=ANA)

    assert response.status_code == 201
    assert response.json() == ANA | {"id": 1}


def test_without_a_salary_the_employee_salary_is_used(employees):
    response = employees.post(
        "/api/savings/", json={"employee_id": 2, "monthly_flexible_amount": "100.00"}
    )

    assert response.status_code == 201
    assert response.json()["gross_annual_salary"] == "45000.00"


def test_list_reads_what_was_created(employees):
    employees.post("/api/savings/", json=ANA)
    employees.post("/api/savings/", json=LUIS)

    response = employees.get("/api/savings/")

    assert response.status_code == 200
    assert response.json() == [ANA | {"id": 1}, LUIS | {"id": 2}]


@pytest.mark.parametrize(("params", "ids"), [({"employee_id": 2}, [2]), ({}, [1, 2])])
def test_filter_by_employee(employees, params, ids):
    employees.post("/api/savings/", json=ANA)
    employees.post("/api/savings/", json=LUIS)

    response = employees.get("/api/savings/", params=params)

    assert [s["id"] for s in response.json()] == ids


def test_read_update_and_delete_a_scenario(employees):
    employees.post("/api/savings/", json=ANA)

    assert employees.get("/api/savings/1").json() == ANA | {"id": 1}

    changed = ANA | {"monthly_flexible_amount": "300.00"}
    response = employees.put("/api/savings/1", json=changed)
    assert response.status_code == 200
    assert employees.get("/api/savings/1").json() == changed | {"id": 1}

    assert employees.delete("/api/savings/1").status_code == 204
    assert employees.get("/api/savings/1").status_code == 404
    assert employees.get("/api/savings/").json() == []


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", "/api/savings/9"),
        ("delete", "/api/savings/9"),
        ("get", "/api/savings/9/result"),
    ],
)
def test_missing_scenario_is_404(employees, method, url):
    assert getattr(employees, method)(url).status_code == 404


def test_update_a_missing_scenario_is_404(employees):
    assert employees.put("/api/savings/9", json=ANA).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"gross_annual_salary": "30000.005"},  # a fraction of a cent
        {"gross_annual_salary": "0.00"},  # no salary
        {"monthly_flexible_amount": "-50.00"},  # a negative flexible amount
        # more cents than PostgreSQL's INTEGER holds (a 500 there, not a 422)
        {"gross_annual_salary": "21474836.48"},
        {"monthly_flexible_amount": "21474836.48"},
        {"employee_id": 0},  # not an employee id
        {"employee_id": 99},  # an employee that doesn't exist
    ],
)
def test_invalid_data_is_422(employees, change):
    response = employees.post("/api/savings/", json=ANA | change)

    assert response.status_code == 422
    assert employees.get("/api/savings/").json() == []


def test_deleting_the_employee_deletes_their_scenarios(employees, session):
    # database.py turns foreign keys on for every SQLite connection; the test
    # database of conftest.py doesn't, so turn them on here the same way.
    session.connection().exec_driver_sql("PRAGMA foreign_keys = ON")
    employees.post("/api/savings/", json=LUIS)

    assert employees.delete("/api/employees/2").status_code == 204
    assert employees.get("/api/savings/").json() == []


# ---------- the calculated result ----------


def test_scenario_result(employees):
    employees.post("/api/savings/", json=ANA)

    response = employees.get("/api/savings/1/result")

    assert response.status_code == 200
    result = response.json()
    assert result["scenario_id"] == 1
    assert result["annual_flexible_amount"] == "2400.00"
    assert result["income_tax_without_plan"] == "7165.50"
    assert result["income_tax_with_plan"] == "6445.50"
    assert result["annual_saving"] == "720.00"
    assert result["monthly_saving"] == "60.00"


# ---------- real data: Employees + Benefit plans ----------


def test_employee_savings_use_their_benefit_plan(employees):
    # Ana: €200 a month of childcare (no limit) -> €2,400 tax free a year
    plan = {"employee_id": 1, "benefit": "childcare", "monthly_amount": "200.00"}
    assert employees.post("/api/plans/", json=plan).status_code == 201

    result = employees.get("/api/savings/employees/1", params={"year": YEAR}).json()

    assert result["name"] == "Ana"
    assert result["annual_flexible_amount"] == "2400.00"
    assert result["annual_tax_free"] == "2400.00"
    assert result["annual_saving"] == "720.00"


def test_employee_savings_of_a_missing_employee_is_404(employees):
    assert employees.get("/api/savings/employees/99").status_code == 404


# ---------- department budgets ----------

SALES_BUDGET = {"department": "Sales", "year": YEAR, "annual_budget": "2000.00"}


def test_budget_create_list_update_delete(client):
    response = client.post("/api/savings/budgets/", json=SALES_BUDGET)
    assert response.status_code == 201
    assert response.json() == SALES_BUDGET | {"id": 1}

    assert client.get("/api/savings/budgets/", params={"year": YEAR}).json() == [
        SALES_BUDGET | {"id": 1}
    ]
    assert client.get("/api/savings/budgets/", params={"year": 2025}).json() == []

    changed = SALES_BUDGET | {"annual_budget": "3000.00"}
    assert client.put("/api/savings/budgets/1", json=changed).json() == changed | {
        "id": 1
    }

    assert client.delete("/api/savings/budgets/1").status_code == 204
    assert client.delete("/api/savings/budgets/1").status_code == 404


def test_one_budget_per_department_and_year(client):
    client.post("/api/savings/budgets/", json=SALES_BUDGET)

    response = client.post("/api/savings/budgets/", json=SALES_BUDGET)

    assert response.status_code == 409


def test_a_budget_too_large_for_the_database_is_422(client):
    # More cents than PostgreSQL's INTEGER holds: refused before it is saved.
    budget = SALES_BUDGET | {"annual_budget": "21474836.48"}

    assert client.post("/api/savings/budgets/", json=budget).status_code == 422
    assert client.get("/api/savings/budgets/").json() == []


# ---------- the dashboard (Employees + Plans + Spending + Payroll) ----------


def test_dashboard_combines_the_modules(employees):
    client = employees
    # Plans: Ana €200/month childcare (€2,400 a year), Luis nothing.
    client.post(
        "/api/plans/",
        json={"employee_id": 1, "benefit": "childcare", "monthly_amount": "200.00"},
    )
    # Spending: Ana spent €150 with her benefits this year, and €99 last year.
    for date, amount in (
        ("2026-02-10", "100.00"),
        ("2026-03-10", "50.00"),
        ("2025-12-10", "99.00"),
    ):
        client.post(
            "/api/spending/",
            json={
                "employee_id": 1,
                "benefit": "childcare",
                "date": date,
                "merchant": "Nursery",
                "amount": amount,
            },
        )
    # Budgets: Sales €2,000 (Ana's plan is €2,400: over budget), IT €500.
    client.post("/api/savings/budgets/", json=SALES_BUDGET)
    client.post(
        "/api/savings/budgets/",
        json={"department": "IT", "year": YEAR, "annual_budget": "500.00"},
    )

    response = client.get("/api/savings/dashboard", params={"year": YEAR})

    assert response.status_code == 200
    board = response.json()
    assert board["year"] == YEAR

    ana, luis = board["employees"]
    assert (ana["name"], ana["annual_saving"], ana["benefit_spending"]) == (
        "Ana",
        "720.00",
        "150.00",
    )
    assert (luis["name"], luis["annual_saving"], luis["benefit_spending"]) == (
        "Luis",
        "0.00",
        "0.00",
    )

    departments = {d["department"]: d for d in board["departments"]}
    assert departments["Sales"]["annual_flexible_amount"] == "2400.00"
    assert departments["Sales"]["budget_remaining"] == "-400.00"
    assert departments["Sales"]["over_budget"] is True
    assert departments["IT"]["budget_remaining"] == "500.00"
    assert departments["IT"]["over_budget"] is False

    company = board["company"]
    assert company["employees"] == 2
    assert company["gross_annual_salaries"] == "75000.00"
    assert company["annual_saving"] == "720.00"
    assert company["benefit_spending"] == "150.00"


def test_dashboard_adds_the_net_pay_of_the_year(employees):
    payslip = {
        "employee_id": 2,
        "month": f"{YEAR}-01",
        "gross_annual_salary": "45000.00",
        "monthly_flexible_amount": "0.00",
    }
    created = employees.post("/api/payroll/", json=payslip)
    if created.status_code == 422:
        # Payroll after PR #20 takes the salary from Employees: send only these.
        created = employees.post(
            "/api/payroll/", json={"employee_id": 2, "month": f"{YEAR}-01"}
        )
    assert created.status_code == 201
    net_pay = created.json()["net_pay"]

    board = employees.get("/api/savings/dashboard", params={"year": YEAR}).json()

    luis = board["employees"][1]
    assert luis["net_pay_paid"] == net_pay
    assert board["company"]["net_pay_paid"] == net_pay
    assert (
        employees.get("/api/savings/dashboard", params={"year": 2025}).json()[
            "company"
        ]["net_pay_paid"]
        == "0.00"
    )


def test_dashboard_with_no_data(client):
    board = client.get("/api/savings/dashboard", params={"year": YEAR}).json()

    assert board["employees"] == []
    assert board["departments"] == []
    assert board["company"]["employees"] == 0
    assert board["company"]["annual_saving"] == "0.00"
