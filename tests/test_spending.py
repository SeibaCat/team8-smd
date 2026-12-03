"""Tests of the Benefit spending API, on a database in memory."""

import pytest

LUNCH = {
    "employee_id": 1,
    "benefit": "meal",
    "date": "2026-03-02",
    "merchant": "Vips Castellana",
    "amount": "11.00",
}
METRO = {
    "employee_id": 2,
    "benefit": "transport",
    "date": "2026-03-01",
    "merchant": "Abono Transporte",
    "amount": "54.60",
}


def test_create_a_transaction(client):
    response = client.post("/api/spending/", json=LUNCH)

    assert response.status_code == 201
    assert response.json() == LUNCH | {"id": 1}


def test_list_reads_what_was_created(client):
    client.post("/api/spending/", json=LUNCH)
    client.post("/api/spending/", json=METRO)

    response = client.get("/api/spending/")

    assert response.status_code == 200
    assert response.json() == [METRO | {"id": 2}, LUNCH | {"id": 1}]  # by date


@pytest.mark.parametrize(
    ("params", "ids"),
    [({"employee_id": 1}, [1]), ({"benefit": "transport"}, [2]), ({}, [2, 1])],
)
def test_filter_the_list(client, params, ids):
    client.post("/api/spending/", json=LUNCH)
    client.post("/api/spending/", json=METRO)

    response = client.get("/api/spending/", params=params)

    assert [t["id"] for t in response.json()] == ids


@pytest.mark.parametrize(
    "change",
    [
        {"amount": "11.005"},  # a fraction of a cent
        {"amount": "-11.00"},  # not a purchase
        {"benefit": "gym"},  # not a benefit code
        {"date": "02/03/2026"},  # not an ISO date
    ],
)
def test_invalid_data_is_422(client, change):
    response = client.post("/api/spending/", json=LUNCH | change)

    assert response.status_code == 422
    assert client.get("/api/spending/").json() == []
