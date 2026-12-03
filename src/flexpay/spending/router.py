"""The endpoints of the Benefit spending module, under /api/spending/."""

from fastapi import APIRouter, status
from sqlalchemy import select

from flexpay.database import SessionDep
from flexpay.spending.models import Transaction
from flexpay.spending.schemas import BenefitCode, TransactionIn, TransactionOut

router = APIRouter(prefix="/api/spending", tags=["spending"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_transaction(new: TransactionIn, session: SessionDep) -> TransactionOut:
    """Records one purchase paid with a benefit."""
    row = Transaction(**new.model_dump())
    session.add(row)
    session.commit()
    return TransactionOut.model_validate(row)


@router.get("/")
def list_transactions(
    session: SessionDep,
    employee_id: int | None = None,
    benefit: BenefitCode | None = None,
) -> list[TransactionOut]:
    """The purchases, oldest first, of one employee or one benefit if given."""
    query = select(Transaction).order_by(Transaction.date, Transaction.id)
    if employee_id is not None:
        query = query.where(Transaction.employee_id == employee_id)
    if benefit is not None:
        query = query.where(Transaction.benefit == benefit)
    return [TransactionOut.model_validate(row) for row in session.scalars(query)]
