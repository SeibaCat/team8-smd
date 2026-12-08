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
