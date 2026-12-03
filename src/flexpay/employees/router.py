"""The endpoints of the Employees module, under /api/employees/.

TODO: `POST /` creates an item and `GET /` lists them, both reading and
writing the database. Example: `src/flexpay/spending/router.py`.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/employees", tags=["employees"])
