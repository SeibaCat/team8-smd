"""The endpoints of the Benefits catalogue module, under /api/catalogue/."""

from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from flexpay.catalogue.logic import split_amount
from flexpay.catalogue.models import CatalogueBenefit
from flexpay.catalogue.schemas import (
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
