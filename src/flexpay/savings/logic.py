"""The calculated results of the Savings & budgets report module.

- compare_tax: income tax on a salary without the flexible plan and with it.
- employee_savings: the same comparison for a real employee, with the salary
  from Employees and the tax-free part of their plan from Benefit plans.
- dashboard: the cross-module feature of Milestone 3. It combines Employees,
  Benefit plans, Benefit spending and Payroll per employee, per department and
  for the whole company, and compares each department with its budget.

Every amount is a Decimal; the rules (income tax, 30 % cap) come from rules.py.
"""

import datetime
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import extract, select
from sqlalchemy.orm import Session

from flexpay import rules
from flexpay.employees.models import Employee
from flexpay.payroll.models import Payslip
from flexpay.payroll.schemas import PayslipOut
from flexpay.plans.logic import get_plan_summary
from flexpay.savings.models import DepartmentBudget
from flexpay.savings.schemas import (
    CompanySummary,
    Dashboard,
    DepartmentSummary,
    EmployeeSavings,
    TaxComparison,
)
from flexpay.spending.models import Transaction

MONTHS = 12
ZERO = Decimal("0.00")


def compare_tax(
    gross_annual_salary: Decimal,
    annual_flexible_amount: Decimal,
    annual_tax_free: Decimal | None = None,
) -> TaxComparison:
    """Income tax without the plan and with it, for one year.

    `annual_tax_free` is what leaves the taxable base. A scenario doesn't know
    which benefits it uses, so by default the whole flexible amount is tax
    free (the README's €2,500 - €200 example). Never more than the 30 % cap.

    Example: €30,000 with €200 a month -> €2,400 a year, within the €9,000 cap.
    Without: tax on €30,000 = €7,165.50. With: tax on €27,600 = €6,445.50.
    Saving: €720.00 a year, €60.00 a month.
    """
    cap = rules.max_flexible_amount(gross_annual_salary)
    tax_free = annual_flexible_amount if annual_tax_free is None else annual_tax_free
    tax_free = min(tax_free, cap)

    tax_without = rules.income_tax(gross_annual_salary)
    base_with = gross_annual_salary - tax_free
    tax_with = rules.income_tax(base_with)
    saving = tax_without - tax_with
    return TaxComparison(
        gross_annual_salary=gross_annual_salary,
        annual_flexible_amount=annual_flexible_amount,
        annual_salary_cap=cap,
        within_salary_cap=annual_flexible_amount <= cap,
        annual_tax_free=tax_free,
        taxable_base_without_plan=gross_annual_salary,
        income_tax_without_plan=tax_without,
        taxable_base_with_plan=base_with,
        income_tax_with_plan=tax_with,
        annual_saving=saving,
        monthly_saving=rules.round_money(saving / MONTHS),
    )


def employee_savings(
    session: Session, employee: Employee, year: int
) -> EmployeeSavings:
    """The real saving of one employee: their salary (Employees) and the
    tax-free part of their current plan over a year (Benefit plans)."""
    plan = get_plan_summary(session, employee.id, f"{year}-01")
    annual_total = plan.annual_total if plan else ZERO
    annual_tax_free = plan.annual_tax_free if plan else ZERO
    comparison = compare_tax(
        employee.gross_annual_salary, annual_total, annual_tax_free
    )
    return EmployeeSavings(
        employee_id=employee.id,
        name=employee.name,
        department=employee.department,
        **comparison.model_dump(),
    )


def spending_by_employee(session: Session, year: int) -> dict[int, Decimal]:
    """What each employee spent with their benefits in the year (Benefit spending)."""
    query = select(Transaction.employee_id, Transaction.amount).where(
        extract("year", Transaction.date) == year
    )
    totals: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for employee_id, amount in session.execute(query):
        totals[employee_id] += amount
    return dict(totals)


def net_pay_by_employee(session: Session, year: int) -> dict[int, Decimal]:
    """The net pay of the payslips of the year, per employee (Payroll)."""
    payslips = session.scalars(
        select(Payslip).where(Payslip.month.startswith(f"{year}-"))
    )
    totals: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for payslip in payslips:
        totals[payslip.employee_id] += PayslipOut.model_validate(payslip).net_pay
    return dict(totals)


def dashboard(session: Session, year: int | None = None) -> Dashboard:
    """Savings per employee, per department and for the whole company, and each
    department's flexible-benefit budget against what its plans add up to."""
    year = year or datetime.date.today().year
    employees = session.scalars(select(Employee).order_by(Employee.id)).all()
    spent = spending_by_employee(session, year)
    net_pay = net_pay_by_employee(session, year)

    rows = []
    for employee in employees:
        row = employee_savings(session, employee, year)
        row.benefit_spending = spent.get(employee.id, ZERO)
        row.net_pay_paid = net_pay.get(employee.id, ZERO)
        rows.append(row)

    budgets = {
        b.department: b.annual_budget
        for b in session.scalars(
            select(DepartmentBudget).where(DepartmentBudget.year == year)
        )
    }
    departments = []
    for name in sorted({r.department for r in rows} | set(budgets)):
        members = [r for r in rows if r.department == name]
        actual = sum((r.annual_flexible_amount for r in members), ZERO)
        budget = budgets.get(name)
        departments.append(
            DepartmentSummary(
                department=name,
                employees=len(members),
                gross_annual_salaries=sum(
                    (r.gross_annual_salary for r in members), ZERO
                ),
                annual_flexible_amount=actual,
                annual_saving=sum((r.annual_saving for r in members), ZERO),
                benefit_spending=sum((r.benefit_spending for r in members), ZERO),
                net_pay_paid=sum((r.net_pay_paid for r in members), ZERO),
                annual_budget=budget,
                budget_remaining=None if budget is None else budget - actual,
                over_budget=budget is not None and actual > budget,
            )
        )

    company = CompanySummary(
        employees=len(rows),
        gross_annual_salaries=sum((r.gross_annual_salary for r in rows), ZERO),
        annual_flexible_amount=sum((r.annual_flexible_amount for r in rows), ZERO),
        annual_saving=sum((r.annual_saving for r in rows), ZERO),
        benefit_spending=sum((r.benefit_spending for r in rows), ZERO),
        net_pay_paid=sum((r.net_pay_paid for r in rows), ZERO),
    )
    return Dashboard(
        year=year, company=company, departments=departments, employees=rows
    )
