"""Where Payroll gets its inputs from: the salary from Employees and the
flexible amount from Benefit plans (the cross-module feature).

A payslip keeps both as they were when it was made, so it still shows what the
employee was paid that month after their salary or plan changes.
"""

from decimal import ROUND_DOWN, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from flexpay import rules
from flexpay.employees.models import Employee
from flexpay.plans.models import BenefitPlan

MONTHS_PER_YEAR = 12


class PayslipInputError(ValueError):
    """The employee doesn't exist, or their plan can't be paid."""


def salary_and_flexible_amount(
    session: Session, employee_id: int
) -> tuple[Decimal, Decimal]:
    """The gross annual salary of the employee, from Employees, and the total of
    their benefit plan per month, from Plans.

    Raises PayslipInputError if the employee doesn't exist, or if their plan is
    over the 30 % cap.
    """
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise PayslipInputError(f"employee {employee_id} does not exist")

    plans = select(BenefitPlan.monthly_amount).where(
        BenefitPlan.employee_id == employee_id
    )
    flexible_amount = sum(session.scalars(plans), Decimal("0.00"))

    cap = rules.max_flexible_amount(employee.gross_annual_salary)
    if flexible_amount * MONTHS_PER_YEAR > cap:
        # Rounded down, so the amount given is always within the cap.
        monthly_cap = (cap / MONTHS_PER_YEAR).quantize(rules.CENT, ROUND_DOWN)
        raise PayslipInputError(
            f"the benefit plan of employee {employee_id} is over the 30 % cap: "
            f"{flexible_amount} a month, at most {monthly_cap}"
        )
    return employee.gross_annual_salary, flexible_amount
