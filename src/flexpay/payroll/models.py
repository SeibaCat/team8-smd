"""The table of the Payroll module: one row per payslip, the pay of one employee
for one month."""

from decimal import Decimal

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class Payslip(Base):
    __tablename__ = "payroll_payslips"
    # An employee is paid once a month.
    __table_args__ = (UniqueConstraint("employee_id", "month"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # The employee, from Employees: Payroll checks that it exists.
    employee_id: Mapped[int] = mapped_column(index=True)
    # The month paid, ISO "YYYY-MM".
    month: Mapped[str] = mapped_column(String(7))
    # Taken from Employees and Benefit plans when the payslip is made, and kept
    # as they were: a payslip shows what was paid that month.
    gross_annual_salary: Mapped[Decimal] = mapped_column(
        "gross_annual_salary_cents", Money
    )
    monthly_flexible_amount: Mapped[Decimal] = mapped_column(
        "monthly_flexible_amount_cents", Money
    )
