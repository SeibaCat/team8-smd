"""The endpoints of the Benefit plans module, under /api/plans/."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import select

from flexpay.database import SessionDep
from flexpay.employees.models import Employee
from flexpay.plans.logic import get_plan_summary
from flexpay.plans.models import BenefitPlan
from flexpay.plans.schemas import (
    MAX_ID,
    MONTH_PATTERN,
    BenefitPlanIn,
    BenefitPlanOut,
    PlanSummary,
)
from flexpay.rules import BenefitCode

router = APIRouter(prefix="/api/plans", tags=["plans"])

PlanId = Annotated[int, Path(gt=0, le=MAX_ID)]


def check_employee(session: SessionDep, employee_id: int) -> None:
    """Also validate writes on older databases created before the foreign key."""
    if session.get(Employee, employee_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"employee {employee_id} does not exist",
        )


def get_or_404(session: SessionDep, plan_id: int) -> BenefitPlan:
    """Look up a single allocation by its plan id."""
    row = session.get(BenefitPlan, plan_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "benefit plan not found")
    return row


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_plan(new: BenefitPlanIn, session: SessionDep) -> BenefitPlanOut:
    """Save a proposed allocation. The employee summary checks the salary cap."""
    check_employee(session, new.employee_id)
    row = BenefitPlan(**new.model_dump())
    session.add(row)
    session.commit()
    session.refresh(row)
    return BenefitPlanOut.model_validate(row)


@router.get("/")
def list_plans(
    session: SessionDep,
    employee_id: Annotated[int | None, Query(gt=0, le=MAX_ID)] = None,
    benefit: BenefitCode | None = None,
) -> list[BenefitPlanOut]:
    """List saved plans by id, optionally for one employee or benefit."""
    query = select(BenefitPlan).order_by(BenefitPlan.id)
    if employee_id is not None:
        query = query.where(BenefitPlan.employee_id == employee_id)
    if benefit is not None:
        query = query.where(BenefitPlan.benefit == benefit)
    return [BenefitPlanOut.model_validate(row) for row in session.scalars(query)]


@router.get("/employees/{employee_id}/summary")
def plan_summary(
    employee_id: Annotated[int, Path(gt=0, le=MAX_ID)],
    month: Annotated[str, Query(pattern=MONTH_PATTERN, examples=["2026-03"])],
    session: SessionDep,
) -> PlanSummary:
    """Project the current plan from January, with monthly and annual limits.

    A proposal above the salary cap can be edited. Reduce it by monthly_excess
    before using it for payroll. This projection does not read past payslips.
    """
    summary = get_plan_summary(session, employee_id, month)
    if summary is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "employee not found")
    return summary


@router.get("/{plan_id}")
def read_plan(plan_id: PlanId, session: SessionDep) -> BenefitPlanOut:
    """Read one benefit allocation."""
    return BenefitPlanOut.model_validate(get_or_404(session, plan_id))


@router.put("/{plan_id}")
def update_plan(
    plan_id: PlanId, changed: BenefitPlanIn, session: SessionDep
) -> BenefitPlanOut:
    """Replace the allocation while keeping its plan id."""
    row = get_or_404(session, plan_id)
    check_employee(session, changed.employee_id)
    row.employee_id = changed.employee_id
    row.benefit = changed.benefit
    row.monthly_amount = changed.monthly_amount
    session.commit()
    session.refresh(row)
    return BenefitPlanOut.model_validate(row)


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(plan_id: PlanId, session: SessionDep) -> None:
    """Remove just the selected allocation."""
    session.delete(get_or_404(session, plan_id))
    session.commit()
