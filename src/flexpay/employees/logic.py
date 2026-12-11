"""The calculated result of the Employees module: the yearly cost of an employee
for the company, using the social security rate in flexpay.rules."""

from decimal import Decimal

from flexpay.employees.schemas import TotalCost
from flexpay.rules import EMPLOYER_SOCIAL_SECURITY_RATE, round_money


def total_cost(employee_id: int, gross_annual_salary: Decimal) -> TotalCost:
    """The gross annual salary plus the employer's social security.

    Example: €42,000.00 -> €12,600.00 social security -> €54,600.00 in total.
    """
    social_security = round_money(gross_annual_salary * EMPLOYER_SOCIAL_SECURITY_RATE)
    return TotalCost(
        employee_id=employee_id,
        gross_annual_salary=gross_annual_salary,
        employer_social_security=social_security,
        total_cost=gross_annual_salary + social_security,
    )
