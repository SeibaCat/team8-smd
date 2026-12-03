"""What the Benefit plans API receives and returns."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# TODO: import the benefit codes from flexpay.rules once Raul's rules.py is merged.
BenefitCode = Literal["meal", "transport", "health", "childcare", "training"]

# The shared employee_id column uses SQL INTEGER, including PostgreSQL's range.
MAX_EMPLOYEE_ID = 2_147_483_647


class BenefitPlanIn(BaseModel):
    """An employee's monthly allocation to a benefit, in euros."""

    employee_id: int = Field(gt=0, le=MAX_EMPLOYEE_ID)
    benefit: BenefitCode
    # Money stores cents in SQL INTEGER, including PostgreSQL's 32-bit range.
    monthly_amount: Decimal = Field(gt=0, le=Decimal("21474836.47"), decimal_places=2)


class BenefitPlanOut(BenefitPlanIn):
    """A stored allocation, with its generated id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
