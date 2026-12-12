"""Tests of the Benefits catalogue: persistence, validation and the tax split."""

import csv
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from flexpay.catalogue.logic import split_amount
from flexpay.catalogue.models import CatalogueBenefit

MEAL = {
    "benefit": "meal",
    "provider": "Edenred Ticket Restaurant",
    "monthly_price": "220.00",
}
HEALTH = {"benefit": "health", "provider": "Sanitas", "monthly_price": "45.00"}

SAMPLE_DATA = Path(__file__).parent.parent / "data" / "catalogue.csv"


def stored(benefit: dict, id: int) -> dict:
    """What the API returns for a benefit sent as ``benefit`` and stored with
    this id: the same data, the id and the tax split of its monthly price."""
    split = split_amount(benefit["benefit"], Decimal(benefit["monthly_price"]))
    return benefit | {"id": id, "tax_split": split.model_dump(mode="json")}


def test_create_a_benefit_stores_exact_cents(client, session):
    response = client.post("/api/catalogue/", json=HEALTH)

    assert response.status_code == 201
    assert response.json() == stored(HEALTH, 1)

    with Session(session.get_bind()) as fresh_session:
        assert fresh_session.get(CatalogueBenefit, 1).monthly_price == Decimal("45.00")
        cents = fresh_session.connection().exec_driver_sql(
            "SELECT monthly_price_cents FROM catalogue_benefits WHERE id = 1"
        )
        assert cents.scalar_one() == 4500


def test_list_reads_what_was_created(client):
    assert client.get("/api/catalogue/").json() == []
    client.post("/api/catalogue/", json=MEAL)
    client.post("/api/catalogue/", json=HEALTH)

    response = client.get("/api/catalogue/")

    assert response.status_code == 200
    assert response.json() == [stored(MEAL, 1), stored(HEALTH, 2)]


def test_list_filters_by_benefit(client):
    client.post("/api/catalogue/", json=MEAL)
    client.post("/api/catalogue/", json=HEALTH)

    response = client.get("/api/catalogue/", params={"benefit": "health"})

    assert response.json() == [stored(HEALTH, 2)]


@pytest.mark.parametrize(
    "change",
    [
        {"benefit": "gym"},
        {"provider": ""},
        {"provider": "x" * 101},
        {"monthly_price": "0.00"},
        {"monthly_price": "-5.00"},
        {"monthly_price": "10.005"},
        {"monthly_price": "21474836.48"},
    ],
)
def test_invalid_benefit_is_refused(client, change):
    response = client.post("/api/catalogue/", json=MEAL | change)

    assert response.status_code == 422
    assert client.get("/api/catalogue/").json() == []


@pytest.mark.parametrize(
    ("benefit", "amount", "tax_free", "taxable"),
    [
        ("meal", "250.00", "220.00", "30.00"),
        ("meal", "180.00", "180.00", "0.00"),
        ("transport", "136.36", "136.36", "0.00"),
        ("transport", "150.00", "136.36", "13.64"),
        ("health", "45.00", "41.67", "3.33"),
        ("childcare", "320.00", "320.00", "0.00"),
        ("training", "0.00", "0.00", "0.00"),
    ],
)
def test_split_amount(benefit, amount, tax_free, taxable):
    split = split_amount(benefit, Decimal(amount))

    assert split.tax_free == Decimal(tax_free)
    assert split.taxable == Decimal(taxable)
    assert split.tax_free + split.taxable == Decimal(amount)


def test_tax_split_endpoint(client):
    response = client.get(
        "/api/catalogue/tax-split", params={"benefit": "meal", "amount": "250.00"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "benefit": "meal",
        "amount": "250.00",
        "monthly_limit": "220.00",
        "tax_free": "220.00",
        "taxable": "30.00",
    }


@pytest.mark.parametrize(
    "params",
    [{"benefit": "gym", "amount": "10"}, {"benefit": "meal", "amount": "-1"}],
)
def test_tax_split_refuses_bad_input(client, params):
    response = client.get("/api/catalogue/tax-split", params=params)

    assert response.status_code == 422


def test_sample_data_is_valid(client):
    with SAMPLE_DATA.open(newline="") as file:
        rows = list(csv.DictReader(file))

    for row in rows:
        assert client.post("/api/catalogue/", json=row).status_code == 201
    assert len(client.get("/api/catalogue/").json()) == len(rows)


def test_read_one_benefit(client):
    client.post("/api/catalogue/", json=MEAL)
    client.post("/api/catalogue/", json=HEALTH)

    response = client.get("/api/catalogue/2")

    assert response.status_code == 200
    assert response.json() == stored(HEALTH, 2)


def test_update_a_benefit(client):
    client.post("/api/catalogue/", json=MEAL)
    new_data = {"benefit": "meal", "provider": "Pluxee", "monthly_price": "200.00"}

    response = client.put("/api/catalogue/1", json=new_data)

    assert response.status_code == 200
    assert response.json() == stored(new_data, 1)
    assert client.get("/api/catalogue/1").json() == stored(new_data, 1)


def test_invalid_update_is_refused(client):
    client.post("/api/catalogue/", json=MEAL)

    response = client.put("/api/catalogue/1", json=MEAL | {"monthly_price": "0.00"})

    assert response.status_code == 422
    assert client.get("/api/catalogue/1").json() == stored(MEAL, 1)


def test_delete_a_benefit(client):
    client.post("/api/catalogue/", json=MEAL)
    client.post("/api/catalogue/", json=HEALTH)

    response = client.delete("/api/catalogue/1")

    assert response.status_code == 204
    assert client.get("/api/catalogue/").json() == [stored(HEALTH, 2)]
    assert client.get("/api/catalogue/1").status_code == 404


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_unknown_id_is_404(client, method):
    kwargs = {"json": MEAL} if method == "put" else {}

    response = getattr(client, method)("/api/catalogue/999", **kwargs)

    assert response.status_code == 404
    assert response.json() == {"detail": "Benefit not found"}


@pytest.mark.parametrize("method", ["get", "put", "delete"])
@pytest.mark.parametrize("bad_id", ["0", "99999999999999999999", "abc"])
def test_bad_id_is_422(client, method, bad_id):
    kwargs = {"json": MEAL} if method == "put" else {}

    response = getattr(client, method)(f"/api/catalogue/{bad_id}", **kwargs)

    assert response.status_code == 422


def test_tax_split_is_not_read_as_an_id(client):
    response = client.get(
        "/api/catalogue/tax-split", params={"benefit": "meal", "amount": "10"}
    )

    assert response.status_code == 200


def test_each_benefit_comes_with_its_tax_split(client):
    client.post("/api/catalogue/", json=HEALTH)
    client.post("/api/catalogue/", json=MEAL)

    benefits = client.get("/api/catalogue/").json()

    assert [b["tax_split"] for b in benefits] == [
        {
            "benefit": "health",
            "amount": "45.00",
            "monthly_limit": "41.67",
            "tax_free": "41.67",
            "taxable": "3.33",
        },
        {
            "benefit": "meal",
            "amount": "220.00",
            "monthly_limit": "220.00",
            "tax_free": "220.00",
            "taxable": "0.00",
        },
    ]


def test_tax_split_follows_an_update(client):
    client.post("/api/catalogue/", json=MEAL)

    response = client.put("/api/catalogue/1", json=MEAL | {"monthly_price": "250.00"})

    assert response.json()["tax_split"]["taxable"] == "30.00"
