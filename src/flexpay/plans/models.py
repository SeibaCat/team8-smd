"""The monthly amount an employee allocates to one benefit."""

from decimal import Decimal

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class BenefitPlan(Base):
    __tablename__ = "benefit_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    # A benefit code can have several providers in the catalogue.
    benefit: Mapped[str] = mapped_column(String(20))
    monthly_amount: Mapped[Decimal] = mapped_column("monthly_amount_cents", Money)
