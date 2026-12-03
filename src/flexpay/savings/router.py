"""The endpoints of the Savings & budgets report module, under /api/savings/."""

from fastapi import APIRouter, status
from sqlalchemy import select

from flexpay.database import SessionDep
from flexpay.savings.models import SavingsScenario
from flexpay.savings.schemas import SavingsScenarioIn, SavingsScenarioOut

router = APIRouter(prefix="/api/savings", tags=["savings"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_scenario(new: SavingsScenarioIn, session: SessionDep) -> SavingsScenarioOut:
    """Records one savings scenario."""
    row = SavingsScenario(**new.model_dump())
    session.add(row)
    session.commit()
    return SavingsScenarioOut.model_validate(row)


@router.get("/")
def list_scenarios(
    session: SessionDep, employee_id: int | None = None
) -> list[SavingsScenarioOut]:
    """The savings scenarios, in the order they were created, of one employee
    if given."""
    query = select(SavingsScenario).order_by(SavingsScenario.id)
    if employee_id is not None:
        query = query.where(SavingsScenario.employee_id == employee_id)
    return [SavingsScenarioOut.model_validate(row) for row in session.scalars(query)]
