"""The calculated result of Benefit spending: the split of what an employee spent
into its tax-free and taxable parts, month by month, with the limits of
flexpay.rules.

A month's spending on a benefit is tax free up to the benefit's monthly limit,
and only while the yearly limit is not used up: public transport is €136.36 a
month but €1,500 a year, so the 12th month of €136.36 leaves only €0.04 tax free.
Health is for one insured person. The calculation is plain Python on the rows,
so it works the same on SQLite and PostgreSQL.
"""

import datetime
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from typing import Protocol

from flexpay.rules import ANNUAL_TAX_FREE_LIMIT, BENEFIT_CODES, MONTHLY_TAX_FREE_LIMIT
from flexpay.spending.schemas import BenefitSplit, MonthSplit

ZERO = Decimal("0.00")


class Purchase(Protocol):
    """What the calculation needs from a purchase: a stored Transaction or a
    TransactionIn."""

    benefit: str
    date: datetime.date
    amount: Decimal


def tax_free_part(benefit: str, spent: Decimal, used_this_year: Decimal) -> Decimal:
    """The tax-free part of one month's spending on one benefit: up to the
    monthly limit and up to what is left of the yearly limit.

    Example: meal, €250 in a month -> €220 tax free (the rest, €30, is taxable).
    """
    monthly = MONTHLY_TAX_FREE_LIMIT[benefit]
    yearly = ANNUAL_TAX_FREE_LIMIT[benefit]
    tax_free = spent if monthly is None else min(spent, monthly)
    if yearly is not None:
        tax_free = min(tax_free, max(yearly - used_this_year, ZERO))
    return tax_free


def split_by_month(purchases: Iterable[Purchase]) -> list[MonthSplit]:
    """The purchases of one employee in one year, split month by month (oldest
    month first; months without purchases are left out)."""
    spent: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for purchase in purchases:
        spent[purchase.date.strftime("%Y-%m")][purchase.benefit] += purchase.amount

    used: dict[str, Decimal] = defaultdict(Decimal)  # tax free so far, per benefit
    months = []
    for month in sorted(spent):
        benefits = []
        for benefit in BENEFIT_CODES:  # always in the same order
            if benefit not in spent[month]:
                continue
            amount = spent[month][benefit]
            tax_free = tax_free_part(benefit, amount, used[benefit])
            used[benefit] += tax_free
            benefits.append(
                BenefitSplit(
                    benefit=benefit,
                    spent=amount,
                    monthly_limit=MONTHLY_TAX_FREE_LIMIT[benefit],
                    tax_free=tax_free,
                    taxable=amount - tax_free,
                )
            )
        months.append(
            MonthSplit(
                month=month,
                benefits=benefits,
                spent=sum((b.spent for b in benefits), ZERO),
                tax_free=sum((b.tax_free for b in benefits), ZERO),
                taxable=sum((b.taxable for b in benefits), ZERO),
            )
        )
    return months
