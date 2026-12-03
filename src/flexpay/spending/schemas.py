"""What the Benefit spending API receives and returns."""

import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# TODO: import the benefit codes from flexpay.rules once Raul's rules.py is merged.
BenefitCode = Literal["meal", "transport", "health", "childcare", "training"]


class TransactionIn(BaseModel):
    """A purchase paid with a benefit, as the client sends it."""

    employee_id: int = Field(gt=0)
    benefit: BenefitCode
    date: datetime.date
    merchant: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, decimal_places=2)


class TransactionOut(TransactionIn):
    """A stored purchase, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
