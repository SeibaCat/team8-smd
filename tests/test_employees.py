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


def test_read_one_employee(client):
    client.post("/api/employees/", json=ANA)

    response = client.get("/api/employees/1")

    assert response.status_code == 200
    assert response.json() == ANA | {"id": 1}


def test_read_unknown_employee_is_404(client):
    response = client.get("/api/employees/999")

    assert response.status_code == 404


def test_update_an_employee(client):
    client.post("/api/employees/", json=ANA)

    response = client.put("/api/employees/1", json=LUIS)

    assert response.status_code == 200
    assert response.json() == LUIS | {"id": 1}
    assert client.get("/api/employees/1").json() == LUIS | {"id": 1}


def test_delete_an_employee_with_plans_is_409(client):
    client.post("/api/employees/", json=ANA)
    plan = {"employee_id": 1, "benefit": "meal", "monthly_amount": "100.00"}
    client.post("/api/plans/", json=plan)

    response = client.delete("/api/employees/1")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "employee 1 still has benefit plans, delete them first"
    )
    assert client.get("/api/employees/1").status_code == 200


def test_delete_an_employee_after_deleting_their_plans(client):
    client.post("/api/employees/", json=ANA)
    plan = {"employee_id": 1, "benefit": "meal", "monthly_amount": "100.00"}
    client.post("/api/plans/", json=plan)
    client.delete("/api/plans/1")

    response = client.delete("/api/employees/1")

    assert response.status_code == 204


def test_update_unknown_employee_is_404(client):
    response = client.put("/api/employees/999", json=ANA)

    assert response.status_code == 404


def test_update_with_invalid_data_is_422(client):
    client.post("/api/employees/", json=ANA)

    response = client.put("/api/employees/1", json=ANA | {"name": ""})

    assert response.status_code == 422
    assert client.get("/api/employees/1").json() == ANA | {"id": 1}


def test_delete_an_employee(client):
    client.post("/api/employees/", json=ANA)
    client.post("/api/employees/", json=LUIS)

    response = client.delete("/api/employees/1")

    assert response.status_code == 204
    assert client.get("/api/employees/").json() == [LUIS | {"id": 2}]


def test_delete_unknown_employee_is_404(client):
    response = client.delete("/api/employees/999")

    assert response.status_code == 404


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_a_huge_id_is_422(client, method):
    kwargs = {"json": ANA} if method == "put" else {}

    response = getattr(client, method)("/api/employees/99999999999999999999", **kwargs)

    assert response.status_code == 422
