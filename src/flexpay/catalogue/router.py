"""The endpoints of the Benefits catalogue module, under /api/catalogue/."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import select

from flexpay.catalogue.logic import split_amount
from flexpay.catalogue.models import CatalogueBenefit
from flexpay.catalogue.schemas import (
    MAX_CATALOGUE_ID,
    MAX_MONEY,
    CatalogueBenefitIn,
    CatalogueBenefitOut,
    TaxSplit,
)
from flexpay.database import SessionDep
from flexpay.rules import BenefitCode

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_benefit(new: CatalogueBenefitIn, session: SessionDep) -> CatalogueBenefitOut:
    """Add a benefit to the company's catalogue."""
    row = CatalogueBenefit(**new.model_dump())
    session.add(row)
    session.commit()
    session.refresh(row)
    return CatalogueBenefitOut.model_validate(row)


@router.get("/")
def list_benefits(
    session: SessionDep, benefit: BenefitCode | None = None
) -> list[CatalogueBenefitOut]:
    """List the catalogue by id, optionally only one benefit code."""
    query = select(CatalogueBenefit).order_by(CatalogueBenefit.id)
    if benefit is not None:
        query = query.where(CatalogueBenefit.benefit == benefit)
    return [CatalogueBenefitOut.model_validate(row) for row in session.scalars(query)]


@router.get("/tax-split")
def tax_split(
    benefit: BenefitCode,
    amount: Annotated[Decimal, Query(ge=0, le=MAX_MONEY, decimal_places=2)],
) -> TaxSplit:
    """The tax-free and taxable part of a monthly amount of a benefit."""
    return split_amount(benefit, amount)


CatalogueId = Annotated[int, Path(gt=0, le=MAX_CATALOGUE_ID)]


def get_benefit_or_404(session: SessionDep, benefit_id: int) -> CatalogueBenefit:
    """The catalogue benefit with this id, or a 404 error if it does not exist."""
    row = session.get(CatalogueBenefit, benefit_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Benefit not found")
    return row


@router.get("/{benefit_id}")
def read_benefit(benefit_id: CatalogueId, session: SessionDep) -> CatalogueBenefitOut:
    """One benefit of the catalogue, by id."""
    return CatalogueBenefitOut.model_validate(get_benefit_or_404(session, benefit_id))


@router.put("/{benefit_id}")
def update_benefit(
    benefit_id: CatalogueId, changes: CatalogueBenefitIn, session: SessionDep
) -> CatalogueBenefitOut:
    """Replace the data of one benefit of the catalogue."""
    row = get_benefit_or_404(session, benefit_id)
    for field, value in changes.model_dump().items():
        setattr(row, field, value)
    session.commit()
    session.refresh(row)
    return CatalogueBenefitOut.model_validate(row)


@router.delete("/{benefit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_benefit(benefit_id: CatalogueId, session: SessionDep) -> None:
    """Remove one benefit from the catalogue."""
    session.delete(get_benefit_or_404(session, benefit_id))
    session.commit()
