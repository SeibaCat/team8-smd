"""The table of the Savings & budgets report module: one row per savings
scenario, a gross salary and the part of it paid as benefits each month."""

from decimal import Decimal

from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class SavingsScenario(Base):
    __tablename__ = "savings_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    # A link by id, not a foreign key yet: Employees is joined at Milestone 3.
    employee_id: Mapped[int] = mapped_column(index=True)
    gross_annual_salary: Mapped[Decimal] = mapped_column(
        "gross_annual_salary_cents", Money
    )
    monthly_flexible_amount: Mapped[Decimal] = mapped_column(
        "monthly_flexible_amount_cents", Money
    )
