"""What the Employees API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

MAX_MONEY = Decimal("21474836.47")
MAX_EMPLOYEE_ID = 2_147_483_647


class EmployeeIn(BaseModel):
    """An employee, as the client sends it."""

    name: str = Field(min_length=1, max_length=100)
    department: str = Field(min_length=1, max_length=100)
    gross_annual_salary: Decimal = Field(gt=0, le=MAX_MONEY, decimal_places=2)


class EmployeeOut(EmployeeIn):
    """A stored employee, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class TotalCost(BaseModel):
    """The yearly cost of an employee for the company."""

    employee_id: int
    gross_annual_salary: Decimal
    employer_social_security: Decimal
    total_cost: Decimal
