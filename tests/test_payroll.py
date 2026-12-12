"""Tests of the Payroll API, on a database in memory."""

import pytest

ANA = {
    "employee_id": 1,
    "month": "2026-03",
    "gross_annual_salary": "30000.00",
    "monthly_flexible_amount": "200.00",
}
# 30,000 / 12 = 2,500.00 gross a month; 200 to benefits leaves 2,300.00 taxable.
# Yearly base 30,000 - 2,400 = 27,600: IRPF 12,450 x 19 % + 7,750 x 24 %
# + 7,400 x 30 % = 6,445.50, so 537.13 a month; net 2,300.00 - 537.13.
ANA_PAY = {
    "monthly_gross_salary": "2500.00",
    "monthly_taxable_base": "2300.00",
    "monthly_income_tax": "537.13",
    "net_pay": "1762.87",
}
LUIS = {
    "employee_id": 2,
    "month": "2026-02",
    "gross_annual_salary": "45000.00",
    "monthly_flexible_amount": "0.00",
}
# No benefits: IRPF of 45,000 is 12,351.50 a year, 1,029.29 a month.
LUIS_PAY = {
    "monthly_gross_salary": "3750.00",
    "monthly_taxable_base": "3750.00",
    "monthly_income_tax": "1029.29",
    "net_pay": "2720.71",
}


def test_create_a_payslip_calculates_the_pay(client):
    response = client.post("/api/payroll/", json=ANA)

    assert response.status_code == 201
    assert response.json() == ANA | ANA_PAY | {"id": 1}


def test_list_reads_what_was_created(client):
    client.post("/api/payroll/", json=ANA)
    client.post("/api/payroll/", json=LUIS)

    response = client.get("/api/payroll/")

    assert response.status_code == 200
    assert response.json() == [
        LUIS | LUIS_PAY | {"id": 2},  # oldest month first
        ANA | ANA_PAY | {"id": 1},
    ]


def test_benefits_lower_the_income_tax(client):
    with_plan = client.post("/api/payroll/", json=ANA).json()
    without = client.post(
        "/api/payroll/", json=ANA | {"month": "2026-04", "monthly_flexible_amount": "0"}
    ).json()

    # IRPF of 30,000 is 7,165.50 a year, 597.13 a month: 60 less with the plan.
    assert without["monthly_income_tax"] == "597.13"
    assert with_plan["monthly_income_tax"] == "537.13"


@pytest.mark.parametrize(
    ("params", "ids"),
    [({"employee_id": 1}, [1]), ({"month": "2026-02"}, [2]), ({}, [2, 1])],
)
def test_filter_the_list(client, params, ids):
    client.post("/api/payroll/", json=ANA)
    client.post("/api/payroll/", json=LUIS)

    response = client.get("/api/payroll/", params=params)

    assert [p["id"] for p in response.json()] == ids


def test_one_payslip_per_employee_and_month(client):
    client.post("/api/payroll/", json=ANA)

    response = client.post("/api/payroll/", json=ANA)

    assert response.status_code == 409
    assert len(client.get("/api/payroll/").json()) == 1


def test_flexible_amount_up_to_the_30_percent_cap(client):
    # 30 % of 30,000 is 9,000 a year: 750.00 a month.
    response = client.post(
        "/api/payroll/", json=ANA | {"monthly_flexible_amount": "750.00"}
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    "change",
    [
        {"monthly_flexible_amount": "750.01"},  # over the 30 % cap
        {"monthly_flexible_amount": "-1.00"},  # a negative flexible amount
        {"gross_annual_salary": "30000.005"},  # a fraction of a cent
        {"gross_annual_salary": "0.00"},  # no salary
        {"month": "2026-13"},  # not a month
        {"month": "2026-03-01"},  # a date, not a month
        {"employee_id": 0},  # not an employee id
    ],
)
def test_invalid_data_is_422(client, change):
    response = client.post("/api/payroll/", json=ANA | change)

    assert response.status_code == 422
    assert client.get("/api/payroll/").json() == []


def test_read_one_payslip(client):
    client.post("/api/payroll/", json=ANA)

    response = client.get("/api/payroll/1")

    assert response.status_code == 200
    assert response.json() == ANA | ANA_PAY | {"id": 1}


def test_update_a_payslip_recalculates_the_pay(client):
    client.post("/api/payroll/", json=LUIS)

    response = client.put("/api/payroll/1", json=ANA)

    assert response.status_code == 200
    assert response.json() == ANA | ANA_PAY | {"id": 1}
    assert client.get("/api/payroll/").json() == [ANA | ANA_PAY | {"id": 1}]


def test_update_onto_a_month_already_paid_is_409(client):
    client.post("/api/payroll/", json=ANA)
    client.post("/api/payroll/", json=LUIS)

    response = client.put("/api/payroll/2", json=ANA)

    assert response.status_code == 409
    assert response.json()["detail"] == "employee 1 already has a payslip for 2026-03"
    assert client.get("/api/payroll/2").json() == LUIS | LUIS_PAY | {"id": 2}


def test_update_with_invalid_data_is_422(client):
    client.post("/api/payroll/", json=ANA)

    response = client.put("/api/payroll/1", json=ANA | {"month": "2026-13"})

    assert response.status_code == 422
    assert client.get("/api/payroll/1").json() == ANA | ANA_PAY | {"id": 1}


def test_delete_a_payslip(client):
    client.post("/api/payroll/", json=ANA)

    response = client.delete("/api/payroll/1")

    assert response.status_code == 204
    assert client.get("/api/payroll/1").status_code == 404
    assert client.get("/api/payroll/").json() == []


@pytest.mark.parametrize(
    ("method", "body"), [("GET", None), ("PUT", ANA), ("DELETE", None)]
)
def test_a_payslip_that_does_not_exist_is_404(client, method, body):
    response = client.request(method, "/api/payroll/99", json=body)

    assert response.status_code == 404


@pytest.mark.parametrize("payslip_id", ["0", "99999999999999999999"])
def test_an_invalid_payslip_id_is_422(client, payslip_id):
    response = client.get(f"/api/payroll/{payslip_id}")

    assert response.status_code == 422
