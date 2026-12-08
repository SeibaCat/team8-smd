"""The endpoints of the Employees module, under /api/employees/."""

from fastapi import APIRouter, status
from sqlalchemy import select

from flexpay.database import SessionDep
from flexpay.employees.models import Employee
from flexpay.employees.schemas import EmployeeIn, EmployeeOut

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
