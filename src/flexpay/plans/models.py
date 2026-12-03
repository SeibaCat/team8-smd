"""The monthly amount an employee allocates to one benefit."""

from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class BenefitPlan(Base):
    __tablename__ = "benefit_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Employees and the catalogue are linked at Milestone 3.
    employee_id: Mapped[int] = mapped_column(index=True)
    benefit: Mapped[str] = mapped_column(String(20))
    monthly_amount: Mapped[Decimal] = mapped_column("monthly_amount_cents", Money)
