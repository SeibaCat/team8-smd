"""What the Benefit plans API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from flexpay.rules import BenefitCode

# Plan and employee ids must fit in a PostgreSQL INTEGER.
MAX_ID = 2_147_483_647


class BenefitPlanIn(BaseModel):
    """An employee's monthly allocation to a benefit, in euros."""

    employee_id: int = Field(gt=0, le=MAX_ID)
    benefit: BenefitCode
    # Money stores cents in SQL INTEGER, including PostgreSQL's 32-bit range.
    monthly_amount: Decimal = Field(gt=0, le=Decimal("21474836.47"), decimal_places=2)


class BenefitPlanOut(BenefitPlanIn):
    """A stored allocation, with its generated id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
