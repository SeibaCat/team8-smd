"""The endpoints of the Benefit spending module, under /api/spending/."""

import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import Select, select

from flexpay.database import SessionDep
from flexpay.employees.models import Employee
from flexpay.rules import BenefitCode
from flexpay.spending.logic import ZERO, split_by_month
from flexpay.spending.models import Transaction
from flexpay.spending.schemas import (
    MAX_ID,
    SpendingSplit,
    TransactionIn,
    TransactionOut,
)

router = APIRouter(prefix="/api/spending", tags=["spending"])

TransactionId = Annotated[int, Path(gt=0, le=MAX_ID)]
Year = Annotated[int | None, Query(ge=2000, le=2100)]


def check_employee(session: SessionDep, employee_id: int) -> None:
    """A purchase belongs to an employee of the Employees module: 422 otherwise."""
    if session.get(Employee, employee_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"employee {employee_id} does not exist",
        )


def get_or_404(session: SessionDep, transaction_id: int) -> Transaction:
    """The purchase with this id, or a 404 error."""
    row = session.get(Transaction, transaction_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "transaction not found")
    return row


def in_year(query: Select, year: int) -> Select:
    """Only the purchases made in that year."""
    return query.where(
        Transaction.date >= datetime.date(year, 1, 1),
        Transaction.date < datetime.date(year + 1, 1, 1),
    )


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_transaction(new: TransactionIn, session: SessionDep) -> TransactionOut:
    """Records one purchase paid with a benefit."""
    check_employee(session, new.employee_id)
    row = Transaction(**new.model_dump())
    session.add(row)
    session.commit()
    return TransactionOut.model_validate(row)


@router.get("/")
def list_transactions(
    session: SessionDep,
    employee_id: Annotated[int | None, Query(gt=0, le=MAX_ID)] = None,
    benefit: BenefitCode | None = None,
    year: Year = None,
) -> list[TransactionOut]:
    """The purchases, oldest first, of one employee, benefit or year if given."""
    query = select(Transaction).order_by(Transaction.date, Transaction.id)
    if employee_id is not None:
        query = query.where(Transaction.employee_id == employee_id)
    if benefit is not None:
        query = query.where(Transaction.benefit == benefit)
    if year is not None:
        query = in_year(query, year)
    return [TransactionOut.model_validate(row) for row in session.scalars(query)]


@router.get("/employees/{employee_id}/split")
def spending_split(
    employee_id: Annotated[int, Path(gt=0, le=MAX_ID)],
    session: SessionDep,
    year: Year = None,
) -> SpendingSplit:
    """The calculated result: what one employee spent in a year (this year by
    default), split into tax-free and taxable, month by month."""
    if session.get(Employee, employee_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "employee not found")
    year = year or datetime.date.today().year
    query = in_year(select(Transaction), year).where(
        Transaction.employee_id == employee_id
    )
    months = split_by_month(session.scalars(query))
    return SpendingSplit(
        employee_id=employee_id,
        year=year,
        months=months,
        spent=sum((m.spent for m in months), ZERO),
        tax_free=sum((m.tax_free for m in months), ZERO),
        taxable=sum((m.taxable for m in months), ZERO),
    )


@router.get("/{transaction_id}")
def read_transaction(
    transaction_id: TransactionId, session: SessionDep
) -> TransactionOut:
    """One purchase, by id."""
    return TransactionOut.model_validate(get_or_404(session, transaction_id))


@router.put("/{transaction_id}")
def update_transaction(
    transaction_id: TransactionId, changes: TransactionIn, session: SessionDep
) -> TransactionOut:
    """Replaces the data of one purchase."""
    row = get_or_404(session, transaction_id)
    check_employee(session, changes.employee_id)
    for field, value in changes.model_dump().items():
        setattr(row, field, value)
    session.commit()
    return TransactionOut.model_validate(row)


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: TransactionId, session: SessionDep) -> None:
    """Deletes one purchase."""
    session.delete(get_or_404(session, transaction_id))
    session.commit()
