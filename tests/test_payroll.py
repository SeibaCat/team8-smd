"""Tests of the Payroll API, on a database in memory.

A payslip takes the salary from Employees and the flexible amount from Benefit
plans, so the tests create employees and plans through their own APIs first.
"""

from decimal import Decimal

import pytest

from flexpay.employees.models import Employee

# Employee 1 earns 30,000 a year and has two benefits: 120 + 80 = 200 a month.
ANA = {"name": "Ana", "department": "Sales", "gross_annual_salary": "30000.00"}
ANA_PLANS = [
    {"employee_id": 1, "benefit": "meal", "monthly_amount": "120.00"},
    {"employee_id": 1, "benefit": "transport", "monthly_amount": "80.00"},
]
# Employee 2 earns 45,000 a year and has no benefit plan.
LUIS = {"name": "Luis", "department": "IT", "gross_annual_salary": "45000.00"}

ANA_MARCH = {"employee_id": 1, "month": "2026-03"}
LUIS_FEBRUARY = {"employee_id": 2, "month": "2026-02"}

# 30,000 / 12 = 2,500.00 gross a month; 200 to benefits leaves 2,300.00 taxable.
# Yearly base 30,000 - 2,400 = 27,600: IRPF 12,450 x 19 % + 7,750 x 24 %
# + 7,400 x 30 % = 6,445.50, so 537.13 a month; net 2,300.00 - 537.13.
ANA_PAY = {
    "gross_annual_salary": "30000.00",
    "monthly_flexible_amount": "200.00",
    "monthly_tax_free": "200.00",
    "annual_tax_free": "2400.00",
    "monthly_gross_salary": "2500.00",
    "monthly_taxable_base": "2300.00",
    "monthly_income_tax": "537.13",
    "net_pay": "1762.87",
}
# No benefits: IRPF of 45,000 is 12,351.50 a year, 1,029.29 a month.
LUIS_PAY = {
    "gross_annual_salary": "45000.00",
    "monthly_flexible_amount": "0.00",
    "monthly_tax_free": "0.00",
    "annual_tax_free": "0.00",
    "monthly_gross_salary": "3750.00",
    "monthly_taxable_base": "3750.00",
    "monthly_income_tax": "1029.29",
    "net_pay": "2720.71",
}


@pytest.fixture
def client(client):
    """The API client, with Ana and Luis and Ana's benefit plan already saved."""
    for employee in (ANA, LUIS):
        assert client.post("/api/employees/", json=employee).status_code == 201
    for plan in ANA_PLANS:
        assert client.post("/api/plans/", json=plan).status_code == 201
    return client


# --- The salary and the flexible amount come from Employees and Plans ---------


def test_create_a_payslip_takes_the_salary_and_the_plan_total(client):
    response = client.post("/api/payroll/", json=ANA_MARCH)

    assert response.status_code == 201
    assert response.json() == ANA_MARCH | ANA_PAY | {"id": 1}


def test_an_employee_without_a_plan_has_no_flexible_amount(client):
    response = client.post("/api/payroll/", json=LUIS_FEBRUARY)

    assert response.status_code == 201
    assert response.json() == LUIS_FEBRUARY | LUIS_PAY | {"id": 1}


def test_benefits_lower_the_income_tax(client):
    # Bea earns the same as Ana, without benefits.
    client.post("/api/employees/", json=ANA | {"name": "Bea"})

    with_plan = client.post("/api/payroll/", json=ANA_MARCH).json()
    without = client.post("/api/payroll/", json={"employee_id": 3, "month": "2026-03"})

    # IRPF of 30,000 is 7,165.50 a year, 597.13 a month: 60 less with the plan.
    assert without.json()["monthly_income_tax"] == "597.13"
    assert with_plan["monthly_income_tax"] == "537.13"


def test_only_the_tax_free_part_lowers_the_taxable_base(client):
    # Meal is tax-free up to 220 a month: of 250, 30 is taxed like salary.
    client.post(
        "/api/plans/",
        json={"employee_id": 2, "benefit": "meal", "monthly_amount": "250.00"},
    )

    response = client.post("/api/payroll/", json=LUIS_FEBRUARY)

    # Yearly base 45,000 - 12 x 220 = 42,360: IRPF 11,374.70, 947.89 a month.
    # The whole 250 is paid as benefits, so the cash is 3,750 - 250 - 947.89.
    assert response.json() == LUIS_FEBRUARY | {"id": 1} | {
        "gross_annual_salary": "45000.00",
        "monthly_flexible_amount": "250.00",
        "monthly_tax_free": "220.00",
        "annual_tax_free": "2640.00",
        "monthly_gross_salary": "3750.00",
        "monthly_taxable_base": "3530.00",
        "monthly_income_tax": "947.89",
        "net_pay": "2552.11",
    }


@pytest.mark.parametrize(
    ("month", "monthly_tax_free"), [("2026-03", "41.67"), ("2026-12", "41.63")]
)
def test_the_yearly_limit_of_health_is_kept_in_december(
    client, month, monthly_tax_free
):
    # Health is tax-free up to 500 a year: 41.67 a month, and 41.63 in December.
    client.post(
        "/api/plans/",
        json={"employee_id": 2, "benefit": "health", "monthly_amount": "50.00"},
    )

    response = client.post("/api/payroll/", json={"employee_id": 2, "month": month})

    assert response.json()["monthly_tax_free"] == monthly_tax_free
    assert response.json()["annual_tax_free"] == "500.00"


def test_an_employee_that_does_not_exist_is_422(client):
    response = client.post(
        "/api/payroll/", json={"employee_id": 99, "month": "2026-03"}
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "employee 99 does not exist"
    assert client.get("/api/payroll/").json() == []


def test_a_plan_up_to_the_30_percent_cap(client):
    # 30 % of 30,000 is 9,000 a year: 750.00 a month, 550 more than Ana has.
    client.post(
        "/api/plans/",
        json={"employee_id": 1, "benefit": "health", "monthly_amount": "550.00"},
    )

    response = client.post("/api/payroll/", json=ANA_MARCH)

    assert response.status_code == 201
    assert response.json()["monthly_flexible_amount"] == "750.00"


def test_a_plan_over_the_30_percent_cap_is_422(client):
    client.post(
        "/api/plans/",
        json={"employee_id": 1, "benefit": "health", "monthly_amount": "550.01"},
    )

    response = client.post("/api/payroll/", json=ANA_MARCH)

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "employee 1 exceeds the salary cap by 0.01 per month (maximum 750.00)"
    )
    assert client.get("/api/payroll/").json() == []


def test_a_payslip_keeps_the_salary_and_plan_of_its_month(client, session):
    client.post("/api/payroll/", json=ANA_MARCH)

    # Later, Ana gets a raise and a new benefit.
    session.get(Employee, 1).gross_annual_salary = Decimal("36000.00")
    session.commit()
    client.post(
        "/api/plans/",
        json={"employee_id": 1, "benefit": "health", "monthly_amount": "40.00"},
    )

    assert client.get("/api/payroll/1").json() == ANA_MARCH | ANA_PAY | {"id": 1}
    april = client.post("/api/payroll/", json={"employee_id": 1, "month": "2026-04"})
    assert april.json()["gross_annual_salary"] == "36000.00"
    assert april.json()["monthly_flexible_amount"] == "240.00"


def test_update_takes_the_salary_and_plan_again(client):
    client.post("/api/payroll/", json=ANA_MARCH)
    client.post(
        "/api/plans/",
        json={"employee_id": 1, "benefit": "health", "monthly_amount": "40.00"},
    )

    response = client.put("/api/payroll/1", json=ANA_MARCH)

    assert response.status_code == 200
    assert response.json()["monthly_flexible_amount"] == "240.00"


def test_update_to_an_employee_that_does_not_exist_is_422(client):
    client.post("/api/payroll/", json=ANA_MARCH)

    response = client.put(
        "/api/payroll/1", json={"employee_id": 99, "month": "2026-03"}
    )

    assert response.status_code == 422
    assert client.get("/api/payroll/1").json() == ANA_MARCH | ANA_PAY | {"id": 1}


# --- Create, read, update and delete -------------------------------------------


def test_list_reads_what_was_created(client):
    client.post("/api/payroll/", json=ANA_MARCH)
    client.post("/api/payroll/", json=LUIS_FEBRUARY)

    response = client.get("/api/payroll/")

    assert response.status_code == 200
    assert response.json() == [
        LUIS_FEBRUARY | LUIS_PAY | {"id": 2},  # oldest month first
        ANA_MARCH | ANA_PAY | {"id": 1},
    ]


@pytest.mark.parametrize(
    ("params", "ids"),
    [({"employee_id": 1}, [1]), ({"month": "2026-02"}, [2]), ({}, [2, 1])],
)
def test_filter_the_list(client, params, ids):
    client.post("/api/payroll/", json=ANA_MARCH)
    client.post("/api/payroll/", json=LUIS_FEBRUARY)

    response = client.get("/api/payroll/", params=params)

    assert [p["id"] for p in response.json()] == ids


def test_one_payslip_per_employee_and_month(client):
    client.post("/api/payroll/", json=ANA_MARCH)

    response = client.post("/api/payroll/", json=ANA_MARCH)

    assert response.status_code == 409
    assert len(client.get("/api/payroll/").json()) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"month": "2026-13"},  # not a month
        {"month": "2026-03-01"},  # a date, not a month
        {"employee_id": 0},  # not an employee id
        {"employee_id": 99999999999999999999},  # too big to be an id
    ],
)
def test_invalid_data_is_422(client, change):
    response = client.post("/api/payroll/", json=ANA_MARCH | change)

    assert response.status_code == 422
    assert client.get("/api/payroll/").json() == []


def test_read_one_payslip(client):
    client.post("/api/payroll/", json=ANA_MARCH)

    response = client.get("/api/payroll/1")

    assert response.status_code == 200
    assert response.json() == ANA_MARCH | ANA_PAY | {"id": 1}


def test_update_a_payslip_recalculates_the_pay(client):
    client.post("/api/payroll/", json=LUIS_FEBRUARY)

    response = client.put("/api/payroll/1", json=ANA_MARCH)

    assert response.status_code == 200
    assert response.json() == ANA_MARCH | ANA_PAY | {"id": 1}
    assert client.get("/api/payroll/").json() == [ANA_MARCH | ANA_PAY | {"id": 1}]


def test_update_onto_a_month_already_paid_is_409(client):
    client.post("/api/payroll/", json=ANA_MARCH)
    client.post("/api/payroll/", json=LUIS_FEBRUARY)

    response = client.put("/api/payroll/2", json=ANA_MARCH)

    assert response.status_code == 409
    assert response.json()["detail"] == "employee 1 already has a payslip for 2026-03"
    assert client.get("/api/payroll/2").json() == LUIS_FEBRUARY | LUIS_PAY | {"id": 2}


def test_update_with_invalid_data_is_422(client):
    client.post("/api/payroll/", json=ANA_MARCH)

    response = client.put("/api/payroll/1", json=ANA_MARCH | {"month": "2026-13"})

    assert response.status_code == 422
    assert client.get("/api/payroll/1").json() == ANA_MARCH | ANA_PAY | {"id": 1}


def test_delete_a_payslip(client):
    client.post("/api/payroll/", json=ANA_MARCH)

    response = client.delete("/api/payroll/1")

    assert response.status_code == 204
    assert client.get("/api/payroll/1").status_code == 404
    assert client.get("/api/payroll/").json() == []


@pytest.mark.parametrize(
    ("method", "body"), [("GET", None), ("PUT", ANA_MARCH), ("DELETE", None)]
)
def test_a_payslip_that_does_not_exist_is_404(client, method, body):
    response = client.request(method, "/api/payroll/99", json=body)

    assert response.status_code == 404


@pytest.mark.parametrize("payslip_id", ["0", "99999999999999999999"])
def test_an_invalid_payslip_id_is_422(client, payslip_id):
    response = client.get(f"/api/payroll/{payslip_id}")

    assert response.status_code == 422
