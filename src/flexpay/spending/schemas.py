"""What the Benefit spending API receives and returns."""

import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from flexpay.rules import BenefitCode

# The largest values a PostgreSQL INTEGER holds: an id, and an amount in cents.
MAX_ID = 2_147_483_647
MAX_MONEY = Decimal("21474836.47")


class TransactionIn(BaseModel):
    """A purchase paid with a benefit, as the client sends it."""

    employee_id: int = Field(gt=0, le=MAX_ID)
    benefit: BenefitCode
    date: datetime.date
    merchant: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, le=MAX_MONEY, decimal_places=2)


class TransactionOut(TransactionIn):
    """A stored purchase, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class BenefitSplit(BaseModel):
    """What was spent on one benefit in one month, split into its tax-free part
    and the taxable rest."""

    benefit: BenefitCode
    spent: Decimal
    monthly_limit: Decimal | None  # None: no limit
    tax_free: Decimal
    taxable: Decimal


class MonthSplit(BaseModel):
    """The spending of one month (YYYY-MM), per benefit and in total."""

    month: str
    benefits: list[BenefitSplit]
    spent: Decimal
    tax_free: Decimal
    taxable: Decimal


class SpendingSplit(BaseModel):
    """The calculated result of the module: the spending of one employee in one
    year, split into tax-free and taxable, month by month."""

    employee_id: int
    year: int
    months: list[MonthSplit]
    spent: Decimal
    tax_free: Decimal
    taxable: Decimal
