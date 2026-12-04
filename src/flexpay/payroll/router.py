"""The endpoints of the Payroll module, under /api/payroll/."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from flexpay.database import SessionDep
from flexpay.payroll.models import Payslip
from flexpay.payroll.schemas import (
    MAX_EMPLOYEE_ID,
    MONTH_PATTERN,
    PayslipIn,
    PayslipOut,
)

router = APIRouter(prefix="/api/payroll", tags=["payroll"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_payslip(new: PayslipIn, session: SessionDep) -> PayslipOut:
    """Records the payslip of one employee for one month, and returns it with
    the pay calculated: taxable base, income tax and net pay."""
    row = Payslip(**new.model_dump())
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"employee {new.employee_id} already has a payslip for {new.month}",
        ) from None
    return PayslipOut.model_validate(row)


@router.get("/")
def list_payslips(
    session: SessionDep,
    employee_id: Annotated[int | None, Query(gt=0, le=MAX_EMPLOYEE_ID)] = None,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
) -> list[PayslipOut]:
    """The payslips, oldest month first, of one employee or one month if given."""
    query = select(Payslip).order_by(Payslip.month, Payslip.id)
    if employee_id is not None:
        query = query.where(Payslip.employee_id == employee_id)
    if month is not None:
        query = query.where(Payslip.month == month)
    return [PayslipOut.model_validate(row) for row in session.scalars(query)]
