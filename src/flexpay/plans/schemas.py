"""What the Benefit plans API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from flexpay.rules import BenefitCode

# Plan and employee ids must fit in a PostgreSQL INTEGER.
MAX_ID = 2_147_483_647
MONTH_PATTERN = r"^[0-9]{4}-(0[1-9]|1[0-2])$"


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


class BenefitBreakdown(BaseModel):
    """One exemption per benefit, even if the employee has several rows."""

    benefit: BenefitCode
    catalogue_providers: list[str]
    monthly_limit: Decimal | None
    annual_limit: Decimal | None
    monthly_total: Decimal
    monthly_tax_free: Decimal
    monthly_taxable: Decimal
    annual_tax_free: Decimal


class PlanSummary(BaseModel):
    """Projection if the employee repeats the current plan for 12 months."""

    employee_id: int
    month: str
    gross_annual_salary: Decimal
    monthly_total: Decimal
    monthly_tax_free: Decimal
    monthly_taxable: Decimal
    annual_total: Decimal
    annual_tax_free: Decimal
    annual_taxable: Decimal
    annual_salary_cap: Decimal
    monthly_maximum: Decimal
    within_salary_cap: bool
    monthly_excess: Decimal
    benefits: list[BenefitBreakdown]
