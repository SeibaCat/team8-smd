"""Tests of the Employees API, on a database in memory."""

import pytest

ANA = {
    "name": "Ana Lopez",
    "department": "Engineering",
    "gross_annual_salary": "42000.00",
}
LUIS = {
    "name": "Luis Garcia",
    "department": "Sales",
    "gross_annual_salary": "36500.50",
}


def test_create_an_employee(client):
    response = client.post("/api/employees/", json=ANA)

    assert response.status_code == 201
    assert response.json() == ANA | {"id": 1}


def test_list_reads_what_was_created(client):
    client.post("/api/employees/", json=ANA)
    client.post("/api/employees/", json=LUIS)

    response = client.get("/api/employees/")

    assert response.status_code == 200
    assert response.json() == [ANA | {"id": 1}, LUIS | {"id": 2}]


def test_filter_by_department(client):
    client.post("/api/employees/", json=ANA)
    client.post("/api/employees/", json=LUIS)

    response = client.get("/api/employees/", params={"department": "Sales"})

    assert [e["id"] for e in response.json()] == [2]


@pytest.mark.parametrize(
    "change",
    [
        {"gross_annual_salary": "-1.00"},  # not a salary
        {"gross_annual_salary": "42000.005"},  # a fraction of a cent
        {"gross_annual_salary": "99999999999999999999"},  # too big to store
        {"name": ""},  # no name
    ],
)
def test_invalid_data_is_422(client, change):
    response = client.post("/api/employees/", json=ANA | change)

    assert response.status_code == 422
    assert client.get("/api/employees/").json() == []


def test_total_cost_is_salary_plus_30_percent(client):
    client.post("/api/employees/", json=ANA)

    response = client.get("/api/employees/1/total-cost")

    assert response.status_code == 200
    assert response.json() == {
        "employee_id": 1,
        "gross_annual_salary": "42000.00",
        "employer_social_security": "12600.00",
        "total_cost": "54600.00",
    }


def test_total_cost_of_unknown_employee_is_404(client):
    response = client.get("/api/employees/99/total-cost")

    assert response.status_code == 404


def test_total_cost_of_a_huge_id_is_422(client):
    response = client.get("/api/employees/99999999999999999999/total-cost")

    assert response.status_code == 422
