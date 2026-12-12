"""The endpoints of the Payroll module, under /api/payroll/."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from flexpay.database import SessionDep
from flexpay.payroll.models import Payslip
from flexpay.payroll.schemas import MAX_ID, MONTH_PATTERN, PayslipIn, PayslipOut
from flexpay.plans.logic import get_payroll_plan

router = APIRouter(prefix="/api/payroll", tags=["payroll"])

PayslipId = Annotated[int, Path(gt=0, le=MAX_ID)]


def save(session: SessionDep, row: Payslip) -> PayslipOut:
    """Commits the payslip, or answers 409 if its employee already has one for
    that month."""
    # Read before committing: a rollback reloads the row as it was before.
    conflict = f"employee {row.employee_id} already has a payslip for {row.month}"
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, conflict) from None
    return PayslipOut.model_validate(row)


def fill_in(session: SessionDep, row: Payslip, payslip: PayslipIn) -> None:
    """Sets whose payslip it is and for which month, with the salary from
    Employees and the benefit plan from Plans as they are now (the
    cross-module feature). Answers 422 if the employee doesn't exist or their
    plan is over the 30 % cap."""
    try:
        plan = get_payroll_plan(session, payslip.employee_id, payslip.month)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    row.employee_id = payslip.employee_id
    row.month = payslip.month
    row.gross_annual_salary = plan.gross_annual_salary
    row.monthly_flexible_amount = plan.monthly_total
    row.monthly_tax_free = plan.monthly_tax_free
    row.annual_tax_free = plan.annual_tax_free


def get_or_404(session: SessionDep, payslip_id: int) -> Payslip:
    row = session.get(Payslip, payslip_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "payslip not found")
    return row


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_payslip(new: PayslipIn, session: SessionDep) -> PayslipOut:
    """Records the payslip of one employee for one month, with their salary and
    benefit plan as they are now, and returns it with the pay calculated:
    taxable base, income tax and net pay."""
    row = Payslip()
    fill_in(session, row, new)
    session.add(row)
    return save(session, row)


@router.get("/")
def list_payslips(
    session: SessionDep,
    employee_id: Annotated[int | None, Query(gt=0, le=MAX_ID)] = None,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
) -> list[PayslipOut]:
    """The payslips, oldest month first, of one employee or one month if given."""
    query = select(Payslip).order_by(Payslip.month, Payslip.id)
    if employee_id is not None:
        query = query.where(Payslip.employee_id == employee_id)
    if month is not None:
        query = query.where(Payslip.month == month)
    return [PayslipOut.model_validate(row) for row in session.scalars(query)]


@router.get("/{payslip_id}")
def read_payslip(payslip_id: PayslipId, session: SessionDep) -> PayslipOut:
    """One payslip, with the pay calculated."""
    return PayslipOut.model_validate(get_or_404(session, payslip_id))


@router.put("/{payslip_id}")
def update_payslip(
    payslip_id: PayslipId, changed: PayslipIn, session: SessionDep
) -> PayslipOut:
    """Replaces a payslip, taking the salary and the benefit plan again as they
    are now, and returns it with the pay calculated again."""
    row = get_or_404(session, payslip_id)
    fill_in(session, row, changed)
    return save(session, row)


@router.delete("/{payslip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payslip(payslip_id: PayslipId, session: SessionDep) -> None:
    """Deletes a payslip."""
    session.delete(get_or_404(session, payslip_id))
    session.commit()
