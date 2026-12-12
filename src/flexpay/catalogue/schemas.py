"""What the Benefits catalogue API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from flexpay.rules import BenefitCode

# Money stores cents in SQL INTEGER, including PostgreSQL's 32-bit range.
MAX_MONEY = Decimal("21474836.47")
# The largest id a SQL INTEGER primary key can hold.
MAX_CATALOGUE_ID = 2_147_483_647


class CatalogueBenefitIn(BaseModel):
    """A benefit the company offers, as the client sends it."""

    benefit: BenefitCode
    provider: str = Field(min_length=1, max_length=100)
    monthly_price: Decimal = Field(gt=0, le=MAX_MONEY, decimal_places=2)


class CatalogueBenefitOut(CatalogueBenefitIn):
    """A stored benefit, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class TaxSplit(BaseModel):
    """How much of a monthly amount of a benefit is tax-free and how much is
    taxed as salary."""

    benefit: BenefitCode
    amount: Decimal
    # None when the benefit has no tax-free limit.
    monthly_limit: Decimal | None
    tax_free: Decimal
    taxable: Decimal
