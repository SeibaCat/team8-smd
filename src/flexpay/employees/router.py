"""The endpoints of the Employees module, under /api/employees/."""

from fastapi import APIRouter, HTTPException, status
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


def get_employee_or_404(session: SessionDep, employee_id: int) -> Employee:
    """The employee with this id, or a 404 error if it does not exist."""
    row = session.get(Employee, employee_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Employee not found")
    return row


@router.get("/{employee_id}")
def read_employee(employee_id: int, session: SessionDep) -> EmployeeOut:
    """One employee, by id."""
    return EmployeeOut.model_validate(get_employee_or_404(session, employee_id))


@router.put("/{employee_id}")
def update_employee(
    employee_id: int, changes: EmployeeIn, session: SessionDep
) -> EmployeeOut:
    """Replaces the data of one employee."""
    row = get_employee_or_404(session, employee_id)
    for field, value in changes.model_dump().items():
        setattr(row, field, value)
    session.commit()
    return EmployeeOut.model_validate(row)


@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee(employee_id: int, session: SessionDep) -> None:
    """Deletes one employee."""
    session.delete(get_employee_or_404(session, employee_id))
    session.commit()
