"""Shared rules (owner: Raul).

The values from the README's "Shared rules (simplified)" section, in one place.
Every module imports them from here; nobody copies them. Changes go through the
owner in a pull request.

Money is always ``Decimal`` in euros, never ``float``. In the database it is
stored with the ``Money`` column type from ``flexpay.database``.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal, get_args

# --- Money -------------------------------------------------------------------

CENT = Decimal("0.01")


def round_money(amount: Decimal) -> Decimal:
    """Round a euro amount to the cent, half up."""
    return Decimal(amount).quantize(CENT, rounding=ROUND_HALF_UP)


# --- Benefits ----------------------------------------------------------------

# Modules refer to a benefit by its code. Use ``BenefitCode`` as the type of a
# field in a schema, so the API refuses any other code.
BenefitCode = Literal["meal", "transport", "health", "childcare", "training"]
BENEFIT_CODES: tuple[str, ...] = get_args(BenefitCode)

BENEFIT_NAMES = {
    "meal": "Meal card",
    "transport": "Public transport",
    "health": "Health insurance",
    "childcare": "Childcare",
    "training": "Job-related training",
}

WORKING_DAYS_PER_MONTH = 20
MEAL_DAILY_LIMIT = Decimal("11.00")

# Tax-free limit per month for each benefit; ``None`` means no limit.
# Health is €500 per insured person per year, so per month it is 500 / 12.
MONTHLY_TAX_FREE_LIMIT: dict[str, Decimal | None] = {
    "meal": MEAL_DAILY_LIMIT * WORKING_DAYS_PER_MONTH,  # €220.00
    "transport": Decimal("136.36"),
    "health": round_money(Decimal(500) / 12),  # €41.67 per insured person
    "childcare": None,
    "training": None,
}

# Tax-free limit per year for each benefit; ``None`` means no limit.
ANNUAL_TAX_FREE_LIMIT: dict[str, Decimal | None] = {
    "meal": MEAL_DAILY_LIMIT * WORKING_DAYS_PER_MONTH * 12,  # €2,640.00
    "transport": Decimal("1500.00"),
    "health": Decimal("500.00"),  # per insured person
    "childcare": None,
    "training": None,
}

# All benefits together can't exceed 30 % of the gross annual salary.
MAX_FLEXIBLE_SHARE = Decimal("0.30")

# Employer social security, flat (used by Employees for total cost).
EMPLOYER_SOCIAL_SECURITY_RATE = Decimal("0.30")


def is_valid_benefit(code: str) -> bool:
    """True if ``code`` is one of the five benefit codes."""
    return code in BENEFIT_CODES


def max_flexible_amount(gross_annual_salary: Decimal) -> Decimal:
    """Most an employee can put into benefits per year (30 % of gross)."""
    return round_money(Decimal(gross_annual_salary) * MAX_FLEXIBLE_SHARE)


# --- Income tax (IRPF, simplified) -------------------------------------------

# (upper limit of the bracket in €/year, rate); ``None`` = no upper limit.
IRPF_BRACKETS: tuple[tuple[Decimal | None, Decimal], ...] = (
    (Decimal(12450), Decimal("0.19")),
    (Decimal(20200), Decimal("0.24")),
    (Decimal(35200), Decimal("0.30")),
    (Decimal(60000), Decimal("0.37")),
    (Decimal(300000), Decimal("0.45")),
    (None, Decimal("0.47")),
)


def income_tax(taxable_base: Decimal) -> Decimal:
    """Yearly income tax for a yearly taxable base, bracket by bracket.

    Example: 30,000 -> 12,450 x 19 % + 7,750 x 24 % + 9,800 x 30 % = 7,165.50
    """
    base = max(Decimal(taxable_base), Decimal(0))
    tax = Decimal(0)
    lower = Decimal(0)
    for upper, rate in IRPF_BRACKETS:
        if upper is None or base <= upper:
            tax += (base - lower) * rate
            break
        tax += (upper - lower) * rate
        lower = upper
    return round_money(tax)
