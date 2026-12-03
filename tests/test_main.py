"""Tests of the shared parts: the application and the Money column type."""

from decimal import Decimal

import pytest
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class Wallet(Base):
    """A table that exists only in the tests, to try the Money type."""

    __tablename__ = "test_wallets"

    id: Mapped[int] = mapped_column(primary_key=True)
    balance: Mapped[Decimal] = mapped_column("balance_cents", Money)


def test_the_api_is_up(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_money_is_stored_as_whole_cents(session):
    session.add(Wallet(balance=Decimal("12.50")))
    session.commit()

    stored = session.connection().exec_driver_sql(
        "SELECT balance_cents FROM test_wallets"
    )
    assert stored.scalar_one() == 1250
    assert session.get(Wallet, 1).balance == Decimal("12.50")


@pytest.mark.parametrize(
    ("amount", "error"), [(Decimal("0.005"), ValueError), (12.5, TypeError)]
)
def test_a_fraction_of_a_cent_or_a_float_is_refused(amount, error):
    with pytest.raises(error):
        Money().process_bind_param(amount, dialect=None)
