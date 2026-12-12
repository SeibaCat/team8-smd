"""The table of the Benefit spending module: one row per purchase paid with a
benefit (a lunch with the meal card, a monthly transport pass...)."""

import datetime
from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class Transaction(Base):
    __tablename__ = "spending_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    # The employee of the Employees module: the router checks that they exist.
    employee_id: Mapped[int] = mapped_column(index=True)
    benefit: Mapped[str] = mapped_column(String(20))
    date: Mapped[datetime.date]
    merchant: Mapped[str] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column("amount_cents", Money)
