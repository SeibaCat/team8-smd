"""The table of the Employees module: one row per employee."""

from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    department: Mapped[str] = mapped_column(String(100), index=True)
    gross_annual_salary: Mapped[Decimal] = mapped_column(
        "gross_annual_salary_cents", Money
    )
