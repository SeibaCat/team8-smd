"""Current recurring allocations under FlexPay's simplified project rules.

Project the same plan from January through December. A new calculation uses
today's allocations. A payslip should keep the values used when it was issued.
"""

from collections import defaultdict
from decimal import ROUND_DOWN, Decimal
from re import fullmatch

from sqlalchemy import select
from sqlalchemy.orm import Session

from flexpay import rules
from flexpay.catalogue.logic import split_amount
from flexpay.catalogue.models import CatalogueBenefit
from flexpay.employees.models import Employee
from flexpay.plans.models import BenefitPlan
from flexpay.plans.schemas import MONTH_PATTERN, BenefitBreakdown, PlanSummary
from flexpay.rules import BenefitCode

MONTHS = 12
ZERO = Decimal("0.00")


def benefit_breakdown(
    benefit: BenefitCode, amount: Decimal, month_number: int, providers: list[str]
) -> BenefitBreakdown:
    """Apply both caps once to the combined monthly allocation of this code."""
    split = split_amount(benefit, amount)
    monthly_free = split.tax_free
    annual_free = monthly_free * MONTHS
    annual_limit = rules.ANNUAL_TAX_FREE_LIMIT[benefit]
    if annual_limit is not None:
        annual_free = min(annual_free, annual_limit)

    # For example, 11 months of health at 41.67 leave 41.63 for December.
    remaining = max(ZERO, annual_free - monthly_free * (month_number - 1))
    tax_free = min(monthly_free, remaining)
    return BenefitBreakdown(
        benefit=benefit,
        catalogue_providers=providers,
        monthly_limit=split.monthly_limit,
        annual_limit=annual_limit,
        monthly_total=amount,
        monthly_tax_free=tax_free,
        monthly_taxable=amount - tax_free,
        annual_tax_free=annual_free,
    )


def get_plan_summary(
    session: Session, employee_id: int, month: str
) -> PlanSummary | None:
    """Return a projection, including over-limit drafts, or None for no employee."""
    if not fullmatch(MONTH_PATTERN, month):
        raise ValueError("month must be YYYY-MM")
    month_number = int(month[-2:])
    employee = session.get(Employee, employee_id)
    if employee is None:
        return None

    # Read exact Money values. Combining rows first prevents repeated exemptions.
    totals: dict[BenefitCode, Decimal] = defaultdict(lambda: ZERO)
    allocations = select(BenefitPlan.benefit, BenefitPlan.monthly_amount).where(
        BenefitPlan.employee_id == employee_id
    )
    for code, amount in session.execute(allocations):
        totals[code] += amount

    # Providers are options. Joining them to the plan would multiply allocations.
    providers: dict[str, list[str]] = defaultdict(list)
    offers = (
        select(CatalogueBenefit.benefit, CatalogueBenefit.provider)
        .where(CatalogueBenefit.benefit.in_(totals.keys()))
        .distinct()
        .order_by(CatalogueBenefit.provider)
    )
    for code, provider in session.execute(offers):
        providers[code].append(provider)

    benefits = [
        benefit_breakdown(code, totals[code], month_number, providers[code])
        for code in sorted(totals)
    ]
    total = sum(totals.values(), ZERO)
    tax_free = sum((b.monthly_tax_free for b in benefits), ZERO)
    annual_free = sum((b.annual_tax_free for b in benefits), ZERO)
    salary = employee.gross_annual_salary
    # Round a maximum down. Rounding up could allow more than the exact cap.
    cap = salary * rules.MAX_FLEXIBLE_SHARE
    maximum = (cap / MONTHS).quantize(rules.CENT, rounding=ROUND_DOWN)

    return PlanSummary(
        employee_id=employee_id,
        month=month,
        gross_annual_salary=salary,
        monthly_total=total,
        monthly_tax_free=tax_free,
        monthly_taxable=total - tax_free,
        annual_total=total * MONTHS,
        annual_tax_free=annual_free,
        annual_taxable=total * MONTHS - annual_free,
        annual_salary_cap=cap.quantize(rules.CENT, rounding=ROUND_DOWN),
        monthly_maximum=maximum,
        within_salary_cap=total * MONTHS <= cap,
        monthly_excess=max(ZERO, total - maximum),
        benefits=benefits,
    )


def get_payroll_plan(session: Session, employee_id: int, month: str) -> PlanSummary:
    """Return a valid plan for Payroll or raise ValueError.

    Use monthly_total for the cash deduction, monthly_tax_free for the monthly
    taxable base and annual_tax_free for the projected yearly taxable base.
    """
    plan = get_plan_summary(session, employee_id, month)
    if plan is None:
        raise ValueError(f"employee {employee_id} does not exist")
    if not plan.within_salary_cap:
        raise ValueError(
            f"employee {employee_id} exceeds the salary cap by "
            f"{plan.monthly_excess} per month (maximum {plan.monthly_maximum})"
        )
    return plan
