"""What the Savings & budgets report API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class SavingsScenarioIn(BaseModel):
    """A savings scenario, as the client sends it: the gross salary of an
    employee and how much of it goes to benefits each month."""

    employee_id: int = Field(gt=0)
    gross_annual_salary: Decimal = Field(gt=0, decimal_places=2)
    monthly_flexible_amount: Decimal = Field(ge=0, decimal_places=2)


class SavingsScenarioOut(SavingsScenarioIn):
    """A stored savings scenario, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
