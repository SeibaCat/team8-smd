"""The calculated result of the Benefits catalogue: the tax-free and taxable
part of a monthly amount of a benefit, using the limits in flexpay.rules."""

from decimal import Decimal

from flexpay.catalogue.schemas import TaxSplit
from flexpay.rules import MONTHLY_TAX_FREE_LIMIT, BenefitCode


def split_amount(benefit: BenefitCode, amount: Decimal) -> TaxSplit:
    """Split a monthly amount into its tax-free part, up to the benefit's monthly
    limit, and the taxable rest. Health is for one insured person.

    Example: meal, €250 -> €220 tax-free and €30 taxable.
    """
    limit = MONTHLY_TAX_FREE_LIMIT[benefit]
    tax_free = amount if limit is None else min(amount, limit)
    return TaxSplit(
        benefit=benefit,
        amount=amount,
        monthly_limit=limit,
        tax_free=tax_free,
        taxable=amount - tax_free,
    )
