"""The endpoints of the Payroll module, under /api/payroll/.

TODO: `POST /` creates an item and `GET /` lists them, both reading and
writing the database. Example: `src/flexpay/spending/router.py`.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/payroll", tags=["payroll"])
