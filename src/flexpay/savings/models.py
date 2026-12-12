"""The tables of the Savings & budgets report module.

- SavingsScenario: a "what if" for one employee, a gross salary and the part of
  it paid as benefits each month.
- DepartmentBudget: how much a department plans to spend on flexible benefits
  in a year, compared on the dashboard with what its employees' plans add up to.
"""

from decimal import Decimal

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class SavingsScenario(Base):
    __tablename__ = "savings_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    # A scenario is only a simulation: it goes when its employee is deleted.
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), index=True
    )
    gross_annual_salary: Mapped[Decimal] = mapped_column(
        "gross_annual_salary_cents", Money
    )
    monthly_flexible_amount: Mapped[Decimal] = mapped_column(
        "monthly_flexible_amount_cents", Money
    )


class DepartmentBudget(Base):
    __tablename__ = "department_budgets"
    __table_args__ = (UniqueConstraint("department", "year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # The same department name as in Employees (a text, not a table of its own).
    department: Mapped[str] = mapped_column(String(100), index=True)
    year: Mapped[int]
    annual_budget: Mapped[Decimal] = mapped_column("annual_budget_cents", Money)
