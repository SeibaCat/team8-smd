"""What the Savings & budgets report API receives and returns."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

# Same upper limits as the other modules: what a 32-bit integer holds, for an id
# and for an amount in cents (PostgreSQL refuses more with "integer out of range").
MAX_ID = 2_147_483_647
MAX_MONEY = Decimal("21474836.47")


class SavingsScenarioIn(BaseModel):
    """A savings scenario, as the client sends it: an employee, their gross
    salary and how much of it goes to benefits each month.

    Without a salary, the employee's salary in the Employees module is used.
    """

    employee_id: int = Field(gt=0, le=MAX_ID)
    gross_annual_salary: Decimal | None = Field(
        default=None, gt=0, le=MAX_MONEY, decimal_places=2
    )
    monthly_flexible_amount: Decimal = Field(ge=0, le=MAX_MONEY, decimal_places=2)


class SavingsScenarioOut(BaseModel):
    """A stored savings scenario, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    gross_annual_salary: Decimal
    monthly_flexible_amount: Decimal


class TaxComparison(BaseModel):
    """Income tax on a salary without benefits and with them."""

    gross_annual_salary: Decimal
    annual_flexible_amount: Decimal
    annual_salary_cap: Decimal  # 30 % of the gross salary
    within_salary_cap: bool
    annual_tax_free: Decimal  # what is taken out of the taxable base
    taxable_base_without_plan: Decimal
    income_tax_without_plan: Decimal
    taxable_base_with_plan: Decimal
    income_tax_with_plan: Decimal
    annual_saving: Decimal
    monthly_saving: Decimal


class ScenarioResult(TaxComparison):
    """The calculated result of one savings scenario."""

    scenario_id: int
    employee_id: int


class EmployeeSavings(TaxComparison):
    """The real saving of one employee, from Employees and Benefit plans, with
    what they spent (Benefit spending) and were paid (Payroll) in the year."""

    employee_id: int
    name: str
    department: str
    benefit_spending: Decimal = Decimal("0.00")
    net_pay_paid: Decimal = Decimal("0.00")


class DepartmentBudgetIn(BaseModel):
    """The flexible-benefit budget of one department for one year."""

    department: str = Field(min_length=1, max_length=100)
    year: int = Field(ge=2000, le=2100)
    annual_budget: Decimal = Field(ge=0, le=MAX_MONEY, decimal_places=2)


class DepartmentBudgetOut(DepartmentBudgetIn):
    """A stored department budget, with its id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class DepartmentSummary(BaseModel):
    """One department on the dashboard: its savings and its budget vs actual."""

    department: str
    employees: int
    gross_annual_salaries: Decimal
    annual_flexible_amount: Decimal  # actual: what its plans add up to in a year
    annual_saving: Decimal
    benefit_spending: Decimal
    net_pay_paid: Decimal
    annual_budget: Decimal | None  # None when no budget is set for the year
    budget_remaining: Decimal | None
    over_budget: bool


class CompanySummary(BaseModel):
    """The whole company on the dashboard."""

    employees: int
    gross_annual_salaries: Decimal
    annual_flexible_amount: Decimal
    annual_saving: Decimal
    benefit_spending: Decimal
    net_pay_paid: Decimal


class Dashboard(BaseModel):
    """Savings per employee, per department and for the whole company."""

    year: int
    company: CompanySummary
    departments: list[DepartmentSummary]
    employees: list[EmployeeSavings]
