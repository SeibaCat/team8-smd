"""The endpoints of the Benefit plans module, under /api/plans/.

TODO: `POST /` creates an item and `GET /` lists them, both reading and
writing the database. Example: `src/flexpay/spending/router.py`.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/plans", tags=["plans"])
