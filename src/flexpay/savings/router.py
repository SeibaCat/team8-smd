"""The endpoints of the Savings & budgets report module, under /api/savings/.

TODO: `POST /` creates an item and `GET /` lists them, both reading and
writing the database. Example: `src/flexpay/spending/router.py`.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/savings", tags=["savings"])
