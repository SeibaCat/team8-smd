"""Tests of the shared rules: the values match the README's tables."""

from decimal import Decimal

import pytest

from flexpay import rules


def test_every_benefit_has_a_name_and_both_limits():
    for code in rules.BENEFIT_CODES:
        assert code in rules.BENEFIT_NAMES
        assert code in rules.MONTHLY_TAX_FREE_LIMIT
        assert code in rules.ANNUAL_TAX_FREE_LIMIT


def test_tax_free_limits():
    assert rules.MONTHLY_TAX_FREE_LIMIT["meal"] == Decimal("220.00")
    assert rules.MONTHLY_TAX_FREE_LIMIT["transport"] == Decimal("136.36")
    assert rules.MONTHLY_TAX_FREE_LIMIT["health"] == Decimal("41.67")
    assert rules.ANNUAL_TAX_FREE_LIMIT["transport"] == Decimal("1500.00")
    assert rules.ANNUAL_TAX_FREE_LIMIT["health"] == Decimal("500.00")
    assert rules.ANNUAL_TAX_FREE_LIMIT["childcare"] is None


def test_valid_benefit():
    assert rules.is_valid_benefit("meal")
    assert not rules.is_valid_benefit("gym")


def test_max_flexible_amount_is_30_percent():
    assert rules.max_flexible_amount(Decimal("30000")) == Decimal("9000.00")


@pytest.mark.parametrize(
    ("base", "tax"),
    [
        (Decimal("0"), Decimal("0.00")),
        (Decimal("-100"), Decimal("0.00")),
        (Decimal("12450"), Decimal("2365.50")),
        (Decimal("30000"), Decimal("7165.50")),
        (Decimal("400000"), Decimal("172901.50")),
    ],
)
def test_income_tax(base, tax):
    assert rules.income_tax(base) == tax
