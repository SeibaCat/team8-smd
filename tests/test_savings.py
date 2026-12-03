"""Tests of the Savings & budgets report API, on a database in memory."""

import pytest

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


def test_create_a_scenario(client):
    response = client.post("/api/savings/", json=ANA)

    assert response.status_code == 201
    assert response.json() == ANA | {"id": 1}


def test_list_reads_what_was_created(client):
    client.post("/api/savings/", json=ANA)
    client.post("/api/savings/", json=LUIS)

    response = client.get("/api/savings/")

    assert response.status_code == 200
    assert response.json() == [ANA | {"id": 1}, LUIS | {"id": 2}]


@pytest.mark.parametrize(("params", "ids"), [({"employee_id": 2}, [2]), ({}, [1, 2])])
def test_filter_by_employee(client, params, ids):
    client.post("/api/savings/", json=ANA)
    client.post("/api/savings/", json=LUIS)

    response = client.get("/api/savings/", params=params)

    assert [s["id"] for s in response.json()] == ids


@pytest.mark.parametrize(
    "change",
    [
        {"gross_annual_salary": "30000.005"},  # a fraction of a cent
        {"gross_annual_salary": "0.00"},  # no salary
        {"monthly_flexible_amount": "-50.00"},  # a negative flexible amount
        {"employee_id": 0},  # not an employee id
    ],
)
def test_invalid_data_is_422(client, change):
    response = client.post("/api/savings/", json=ANA | change)

    assert response.status_code == 422
    assert client.get("/api/savings/").json() == []
