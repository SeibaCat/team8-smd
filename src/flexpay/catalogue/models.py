"""The table of the Benefits catalogue module: one row per benefit the company
offers (a meal card from Edenred, health insurance from Sanitas...)."""

from decimal import Decimal

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from flexpay.database import Base, Money


class CatalogueBenefit(Base):
    __tablename__ = "catalogue_benefits"

    id: Mapped[int] = mapped_column(primary_key=True)
    # One of the codes in flexpay.rules.BENEFIT_CODES.
    benefit: Mapped[str] = mapped_column(String(20), index=True)
    provider: Mapped[str] = mapped_column(String(100))
    monthly_price: Mapped[Decimal] = mapped_column("monthly_price_cents", Money)
