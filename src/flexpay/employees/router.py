"""The endpoints of the Employees module, under /api/employees/."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status
from sqlalchemy import select

from flexpay.database import SessionDep
from flexpay.employees.logic import total_cost
from flexpay.employees.models import Employee
from flexpay.employees.schemas import (
    MAX_EMPLOYEE_ID,
    EmployeeIn,
    EmployeeOut,
    TotalCost,
)

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_employee(new: EmployeeIn, session: SessionDep) -> EmployeeOut:
    """Adds one employee."""
    row = Employee(**new.model_dump())
    session.add(row)
    session.commit()
    return EmployeeOut.model_validate(row)


@router.get("/")
def list_employees(
    session: SessionDep, department: str | None = None
) -> list[EmployeeOut]:
    """The employees, by id, of one department if given."""
    query = select(Employee).order_by(Employee.id)
    if department is not None:
        query = query.where(Employee.department == department)
    return [EmployeeOut.model_validate(row) for row in session.scalars(query)]


@router.get("/{employee_id}/total-cost")
def employee_total_cost(
    employee_id: Annotated[int, Path(gt=0, le=MAX_EMPLOYEE_ID)],
    session: SessionDep,
) -> TotalCost:
    """The yearly cost of one employee: salary plus employer social security."""
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    return total_cost(employee.id, employee.gross_annual_salary)
