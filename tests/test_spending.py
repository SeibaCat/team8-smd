"""Tests of Benefit spending: the monthly tax split, and the API on a database
in memory."""

import csv
import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from flexpay.spending.logic import split_by_month, tax_free_part
from flexpay.spending.schemas import TransactionIn

SAMPLE_DATA = Path(__file__).parent.parent / "data" / "spending.csv"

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


def purchase(benefit: str, date: str, amount: str) -> TransactionIn:
    return TransactionIn(
        employee_id=1,
        benefit=benefit,
        date=datetime.date.fromisoformat(date),
        merchant="Shop",
        amount=Decimal(amount),
    )


# --- The calculated result: tax-free and taxable, per month --------------------


@pytest.mark.parametrize(
    ("benefit", "spent", "used", "tax_free"),
    [
        ("meal", "250.00", "0", "220.00"),  # over the €220 a month
        ("meal", "180.00", "0", "180.00"),  # under it: all tax free
        ("transport", "136.36", "1499.96", "0.04"),  # the €1,500 a year is used up
        ("health", "41.67", "500.00", "0.00"),  # nothing left this year
        ("childcare", "900.00", "5000.00", "900.00"),  # no limit
    ],
)
def test_tax_free_part(benefit, spent, used, tax_free):
    assert tax_free_part(benefit, Decimal(spent), Decimal(used)) == Decimal(tax_free)


def test_purchases_of_a_month_are_added_before_the_limit():
    months = split_by_month(
        [
            purchase("meal", "2026-03-02", "150.00"),
            purchase("meal", "2026-03-20", "100.00"),
            purchase("training", "2026-03-10", "49.00"),
        ]
    )

    [march] = months
    assert march.month == "2026-03"
    meal, training = march.benefits
    assert (meal.spent, meal.tax_free, meal.taxable) == (
        Decimal("250.00"),
        Decimal("220.00"),
        Decimal("30.00"),
    )
    assert (training.tax_free, training.taxable) == (Decimal("49.00"), 0)
    assert (march.spent, march.tax_free, march.taxable) == (
        Decimal("299.00"),
        Decimal("269.00"),
        Decimal("30.00"),
    )


def test_each_month_has_its_own_limit():
    months = split_by_month(
        [
            purchase("meal", "2026-04-01", "230.00"),
            purchase("meal", "2026-03-01", "230.00"),
        ]
    )

    assert [m.month for m in months] == ["2026-03", "2026-04"]  # oldest first
    assert [m.taxable for m in months] == [Decimal("10.00"), Decimal("10.00")]


def test_the_yearly_limit_of_transport_runs_out_in_december():
    months = split_by_month(
        purchase("transport", f"2026-{month:02}-01", "136.36") for month in range(1, 13)
    )

    assert [m.tax_free for m in months[:11]] == [Decimal("136.36")] * 11
    assert (months[11].tax_free, months[11].taxable) == (
        Decimal("0.04"),
        Decimal("136.32"),
    )
    assert sum(m.tax_free for m in months) == Decimal("1500.00")


def test_no_purchases_no_months():
    assert split_by_month([]) == []


def test_sample_data_is_valid():
    with SAMPLE_DATA.open(newline="") as file:
        rows = [TransactionIn.model_validate(row) for row in csv.DictReader(file)]

    assert len(rows) == 10


# --- The API ---------------------------------------------------------------------


@pytest.fixture
def employees(client):
    """Employees 1 and 2, as the Employees module stores them."""
    for name in ("Ana", "Luis"):
        employee = {"name": name, "department": "Sales", "gross_annual_salary": "30000"}
        assert client.post("/api/employees/", json=employee).status_code == 201


def test_create_a_transaction(client, employees):
    response = client.post("/api/spending/", json=LUNCH)

    assert response.status_code == 201
    assert response.json() == LUNCH | {"id": 1}


def test_list_reads_what_was_created(client, employees):
    client.post("/api/spending/", json=LUNCH)
    client.post("/api/spending/", json=METRO)

    response = client.get("/api/spending/")

    assert response.status_code == 200
    assert response.json() == [METRO | {"id": 2}, LUNCH | {"id": 1}]  # by date


@pytest.mark.parametrize(
    ("params", "ids"),
    [
        ({"employee_id": 1}, [1]),
        ({"benefit": "transport"}, [2]),
        ({"year": 2026}, [2, 1]),
        ({"year": 2025}, []),
        ({}, [2, 1]),
    ],
)
def test_filter_the_list(client, employees, params, ids):
    client.post("/api/spending/", json=LUNCH)
    client.post("/api/spending/", json=METRO)

    response = client.get("/api/spending/", params=params)

    assert [t["id"] for t in response.json()] == ids


@pytest.mark.parametrize(
    "change",
    [
        {"amount": "11.005"},  # a fraction of a cent
        {"amount": "-11.00"},  # not a purchase
        {"amount": "21474836.48"},  # more cents than PostgreSQL's INTEGER holds
        {"benefit": "gym"},  # not a benefit code
        {"date": "02/03/2026"},  # not an ISO date
        {"merchant": ""},
        {"employee_id": 3},  # not an employee
    ],
)
def test_invalid_data_is_422(client, employees, change):
    response = client.post("/api/spending/", json=LUNCH | change)

    assert response.status_code == 422
    assert client.get("/api/spending/").json() == []


def test_read_one(client, employees):
    client.post("/api/spending/", json=LUNCH)

    assert client.get("/api/spending/1").json() == LUNCH | {"id": 1}
    assert client.get("/api/spending/2").status_code == 404


def test_update(client, employees):
    client.post("/api/spending/", json=LUNCH)
    changed = LUNCH | {"merchant": "Rodilla", "amount": "9.50", "employee_id": 2}

    response = client.put("/api/spending/1", json=changed)

    assert response.status_code == 200
    assert client.get("/api/spending/1").json() == changed | {"id": 1}


@pytest.mark.parametrize(
    ("transaction_id", "change", "code"),
    [(2, {}, 404), (1, {"employee_id": 3}, 422), (1, {"amount": "0"}, 422)],
)
def test_update_refused(client, employees, transaction_id, change, code):
    client.post("/api/spending/", json=LUNCH)

    response = client.put(f"/api/spending/{transaction_id}", json=LUNCH | change)

    assert response.status_code == code
    assert client.get("/api/spending/1").json() == LUNCH | {"id": 1}  # unchanged


def test_delete(client, employees):
    client.post("/api/spending/", json=LUNCH)
    client.post("/api/spending/", json=METRO)

    assert client.delete("/api/spending/1").status_code == 204
    assert client.delete("/api/spending/1").status_code == 404
    assert [t["id"] for t in client.get("/api/spending/").json()] == [2]


def test_split_of_an_employee_by_month(client, employees):
    for date, amount in [("2026-03-02", "150.00"), ("2026-03-20", "100.00")]:
        client.post("/api/spending/", json=LUNCH | {"date": date, "amount": amount})
    client.post("/api/spending/", json=LUNCH | {"date": "2026-04-01"})
    client.post("/api/spending/", json=LUNCH | {"date": "2025-12-31"})  # other year
    client.post("/api/spending/", json=METRO)  # other employee

    response = client.get("/api/spending/employees/1/split", params={"year": 2026})

    assert response.status_code == 200
    split = response.json()
    assert (split["spent"], split["tax_free"], split["taxable"]) == (
        "261.00",
        "231.00",
        "30.00",
    )
    assert [(m["month"], m["taxable"]) for m in split["months"]] == [
        ("2026-03", "30.00"),
        ("2026-04", "0.00"),
    ]
    assert split["months"][0]["benefits"] == [
        {
            "benefit": "meal",
            "spent": "250.00",
            "monthly_limit": "220.00",
            "tax_free": "220.00",
            "taxable": "30.00",
        }
    ]


def test_split_of_an_employee_without_purchases(client, employees):
    split = client.get("/api/spending/employees/2/split?year=2026").json()

    assert (split["months"], split["spent"]) == ([], "0.00")


def test_split_of_an_unknown_employee_is_404(client):
    assert client.get("/api/spending/employees/9/split").status_code == 404
