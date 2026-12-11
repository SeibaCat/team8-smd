"""The endpoints of the Savings & budgets report module, under /api/savings/.

Scenarios:   POST /, GET /, GET /{id}, PUT /{id}, DELETE /{id}, GET /{id}/result
Real data:   GET /employees/{employee_id}   GET /dashboard
Budgets:     POST /budgets/, GET /budgets/, PUT /budgets/{id}, DELETE /budgets/{id}

The fixed paths (/dashboard, /budgets, /employees) come before /{scenario_id},
so FastAPI doesn't try to read "dashboard" as a scenario id.
"""

import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from flexpay.database import SessionDep
from flexpay.employees.models import Employee
from flexpay.savings.logic import compare_tax, dashboard, employee_savings
from flexpay.savings.models import DepartmentBudget, SavingsScenario
from flexpay.savings.schemas import (
    MAX_ID,
    Dashboard,
    DepartmentBudgetIn,
    DepartmentBudgetOut,
    EmployeeSavings,
    SavingsScenarioIn,
    SavingsScenarioOut,
    ScenarioResult,
)

router = APIRouter(prefix="/api/savings", tags=["savings"])

Id = Annotated[int, Path(gt=0, le=MAX_ID)]
Year = Annotated[int | None, Query(ge=2000, le=2100)]


def get_employee(session: SessionDep, employee_id: int) -> Employee:
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"employee {employee_id} does not exist",
        )
    return employee


def fill_scenario(row: SavingsScenario, data: SavingsScenarioIn, session: SessionDep):
    """Copies the data into the row. Without a salary, the employee's is used."""
    employee = get_employee(session, data.employee_id)
    row.employee_id = data.employee_id
    row.gross_annual_salary = data.gross_annual_salary or employee.gross_annual_salary
    row.monthly_flexible_amount = data.monthly_flexible_amount


def get_scenario_or_404(session: SessionDep, scenario_id: int) -> SavingsScenario:
    row = session.get(SavingsScenario, scenario_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "savings scenario not found")
    return row


def get_budget_or_404(session: SessionDep, budget_id: int) -> DepartmentBudget:
    row = session.get(DepartmentBudget, budget_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "department budget not found")
    return row


def save_budget(session: SessionDep, row: DepartmentBudget) -> DepartmentBudgetOut:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"{row.department} already has a budget for {row.year}",
        ) from None
    return DepartmentBudgetOut.model_validate(row)


# ---------- scenarios: create and list ----------


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_scenario(new: SavingsScenarioIn, session: SessionDep) -> SavingsScenarioOut:
    """Records one savings scenario for an existing employee."""
    row = SavingsScenario()
    fill_scenario(row, new, session)
    session.add(row)
    session.commit()
    return SavingsScenarioOut.model_validate(row)


@router.get("/")
def list_scenarios(
    session: SessionDep,
    employee_id: Annotated[int | None, Query(gt=0, le=MAX_ID)] = None,
) -> list[SavingsScenarioOut]:
    """The savings scenarios, in the order they were created, of one employee
    if given."""
    query = select(SavingsScenario).order_by(SavingsScenario.id)
    if employee_id is not None:
        query = query.where(SavingsScenario.employee_id == employee_id)
    return [SavingsScenarioOut.model_validate(row) for row in session.scalars(query)]


# ---------- real data: one employee and the dashboard ----------


@router.get("/dashboard")
def get_dashboard(session: SessionDep, year: Year = None) -> Dashboard:
    """Savings per employee, per department and for the company, with benefit
    spending, net pay and budget vs actual. The current year by default."""
    return dashboard(session, year)


@router.get("/employees/{employee_id}")
def get_employee_savings(
    employee_id: Id, session: SessionDep, year: Year = None
) -> EmployeeSavings:
    """What one employee saves in tax with their current benefit plan."""
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "employee not found")
    return employee_savings(session, employee, year or datetime.date.today().year)


# ---------- department budgets ----------


@router.post("/budgets/", status_code=status.HTTP_201_CREATED)
def create_budget(new: DepartmentBudgetIn, session: SessionDep) -> DepartmentBudgetOut:
    """Sets the flexible-benefit budget of a department for a year (one per year)."""
    row = DepartmentBudget(**new.model_dump())
    session.add(row)
    return save_budget(session, row)


@router.get("/budgets/")
def list_budgets(session: SessionDep, year: Year = None) -> list[DepartmentBudgetOut]:
    """The budgets by year and department, of one year if given."""
    query = select(DepartmentBudget).order_by(
        DepartmentBudget.year, DepartmentBudget.department
    )
    if year is not None:
        query = query.where(DepartmentBudget.year == year)
    return [DepartmentBudgetOut.model_validate(row) for row in session.scalars(query)]


@router.put("/budgets/{budget_id}")
def update_budget(
    budget_id: Id, changes: DepartmentBudgetIn, session: SessionDep
) -> DepartmentBudgetOut:
    """Replaces one budget."""
    row = get_budget_or_404(session, budget_id)
    for field, value in changes.model_dump().items():
        setattr(row, field, value)
    return save_budget(session, row)


@router.delete("/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(budget_id: Id, session: SessionDep) -> None:
    """Deletes one budget."""
    session.delete(get_budget_or_404(session, budget_id))
    session.commit()


# ---------- one scenario: read, update, delete, result ----------


@router.get("/{scenario_id}")
def read_scenario(scenario_id: Id, session: SessionDep) -> SavingsScenarioOut:
    """One savings scenario, by id."""
    return SavingsScenarioOut.model_validate(get_scenario_or_404(session, scenario_id))


@router.put("/{scenario_id}")
def update_scenario(
    scenario_id: Id, changes: SavingsScenarioIn, session: SessionDep
) -> SavingsScenarioOut:
    """Replaces the data of one scenario."""
    row = get_scenario_or_404(session, scenario_id)
    fill_scenario(row, changes, session)
    session.commit()
    return SavingsScenarioOut.model_validate(row)


@router.delete("/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(scenario_id: Id, session: SessionDep) -> None:
    """Deletes one scenario."""
    session.delete(get_scenario_or_404(session, scenario_id))
    session.commit()


@router.get("/{scenario_id}/result")
def scenario_result(scenario_id: Id, session: SessionDep) -> ScenarioResult:
    """The calculated result: income tax without the plan and with it."""
    row = get_scenario_or_404(session, scenario_id)
    comparison = compare_tax(row.gross_annual_salary, row.monthly_flexible_amount * 12)
    return ScenarioResult(
        scenario_id=row.id, employee_id=row.employee_id, **comparison.model_dump()
    )
