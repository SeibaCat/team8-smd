"""The endpoints of the Benefit plans module, under /api/plans/."""

from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from flexpay.database import SessionDep
from flexpay.plans.models import BenefitPlan
from flexpay.plans.schemas import (
    MAX_EMPLOYEE_ID,
    BenefitCode,
    BenefitPlanIn,
    BenefitPlanOut,
)

router = APIRouter(prefix="/api/plans", tags=["plans"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_plan(new: BenefitPlanIn, session: SessionDep) -> BenefitPlanOut:
    """Save an employee's monthly allocation to one benefit."""
    row = BenefitPlan(**new.model_dump())
    session.add(row)
    session.commit()
    session.refresh(row)
    return BenefitPlanOut.model_validate(row)


@router.get("/")
def list_plans(
    session: SessionDep,
    employee_id: Annotated[int | None, Query(gt=0, le=MAX_EMPLOYEE_ID)] = None,
    benefit: BenefitCode | None = None,
) -> list[BenefitPlanOut]:
    """List saved plans by id, optionally for one employee or benefit."""
    query = select(BenefitPlan).order_by(BenefitPlan.id)
    if employee_id is not None:
        query = query.where(BenefitPlan.employee_id == employee_id)
    if benefit is not None:
        query = query.where(BenefitPlan.benefit == benefit)
    return [BenefitPlanOut.model_validate(row) for row in session.scalars(query)]
