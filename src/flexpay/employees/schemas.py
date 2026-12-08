"""What the Employees API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class EmployeeIn(BaseModel):
    """An employee, as the client sends it."""

    name: str = Field(min_length=1, max_length=100)
    department: str = Field(min_length=1, max_length=100)
    gross_annual_salary: Decimal = Field(gt=0, decimal_places=2)


class EmployeeOut(EmployeeIn):
    """A stored employee, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
