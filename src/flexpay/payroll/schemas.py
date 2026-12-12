"""What the Payroll API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from flexpay import rules

# Ids are SQL INTEGER columns: PostgreSQL's 32-bit range.
MAX_ID = 2_147_483_647

MONTHS_PER_YEAR = 12

# A month is ISO "YYYY-MM".
MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


class PayslipIn(BaseModel):
    """A payslip, as the client sends it: whose and which month. The salary and
    the flexible amount come from Employees and Benefit plans."""

    employee_id: int = Field(gt=0, le=MAX_ID)
    month: str = Field(pattern=MONTH_PATTERN, examples=["2026-03"])


class PayslipOut(PayslipIn):
    """A stored payslip, with the salary and the benefit plan it was made with,
    and the pay calculated from them, for the month:
    gross salary -> taxable base -> income tax -> net pay.

    Only the tax-free part of the plan comes off the taxable base: the rest is
    taxed like salary. Income tax is the yearly IRPF of the yearly taxable base,
    divided by 12. The whole plan is paid as benefits, so the net pay, the cash
    the employee gets, is the gross salary minus the plan and the income tax.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    gross_annual_salary: Decimal
    # The total of the benefit plan, and the part of it that is not taxed.
    monthly_flexible_amount: Decimal
    monthly_tax_free: Decimal
    annual_tax_free: Decimal

    @computed_field
    @property
    def monthly_gross_salary(self) -> Decimal:
        return rules.round_money(self.gross_annual_salary / MONTHS_PER_YEAR)

    @computed_field
    @property
    def monthly_taxable_base(self) -> Decimal:
        return self.monthly_gross_salary - self.monthly_tax_free

    @computed_field
    @property
    def monthly_income_tax(self) -> Decimal:
        annual_taxable_base = self.gross_annual_salary - self.annual_tax_free
        annual_tax = rules.income_tax(annual_taxable_base)
        return rules.round_money(annual_tax / MONTHS_PER_YEAR)

    @computed_field
    @property
    def net_pay(self) -> Decimal:
        return (
            self.monthly_gross_salary
            - self.monthly_flexible_amount
            - self.monthly_income_tax
        )
