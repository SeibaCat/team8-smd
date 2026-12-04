"""What the Payroll API receives and returns."""

from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from flexpay import rules

# employee_id and Money are SQL INTEGER columns: PostgreSQL's 32-bit range.
MAX_EMPLOYEE_ID = 2_147_483_647
MAX_MONEY = Decimal("21474836.47")

MONTHS_PER_YEAR = 12

# A month is ISO "YYYY-MM".
MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


class PayslipIn(BaseModel):
    """A payslip, as the client sends it: whose, which month, the gross salary
    and how much of it goes to benefits each month."""

    employee_id: int = Field(gt=0, le=MAX_EMPLOYEE_ID)
    month: str = Field(pattern=MONTH_PATTERN, examples=["2026-03"])
    gross_annual_salary: Decimal = Field(gt=0, le=MAX_MONEY, decimal_places=2)
    monthly_flexible_amount: Decimal = Field(ge=0, le=MAX_MONEY, decimal_places=2)

    @model_validator(mode="after")
    def flexible_amount_within_the_cap(self) -> Self:
        """All benefits together can't exceed 30 % of the gross annual salary."""
        cap = rules.max_flexible_amount(self.gross_annual_salary)
        if self.monthly_flexible_amount * MONTHS_PER_YEAR > cap:
            raise ValueError(
                f"the flexible amount is over the cap: at most {cap} a year, "
                f"{rules.round_money(cap / MONTHS_PER_YEAR)} a month"
            )
        return self


class PayslipOut(PayslipIn):
    """A stored payslip, with its id and the pay calculated from it:
    gross salary -> taxable base -> income tax -> net pay, for the month.

    Income tax is the yearly IRPF of the yearly taxable base, divided by 12.
    The flexible amount is paid as benefits, so it is not in the net pay.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int

    @computed_field
    @property
    def monthly_gross_salary(self) -> Decimal:
        return rules.round_money(self.gross_annual_salary / MONTHS_PER_YEAR)

    @computed_field
    @property
    def monthly_taxable_base(self) -> Decimal:
        return self.monthly_gross_salary - self.monthly_flexible_amount

    @computed_field
    @property
    def monthly_income_tax(self) -> Decimal:
        annual_taxable_base = (
            self.gross_annual_salary - self.monthly_flexible_amount * MONTHS_PER_YEAR
        )
        annual_tax = rules.income_tax(annual_taxable_base)
        return rules.round_money(annual_tax / MONTHS_PER_YEAR)

    @computed_field
    @property
    def net_pay(self) -> Decimal:
        return self.monthly_taxable_base - self.monthly_income_tax
