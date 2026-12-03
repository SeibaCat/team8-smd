"""The endpoints of the Benefit spending module, under /api/spending/.

TODO: `POST /` creates an item and `GET /` lists them, both reading and
writing the database. Example: `src/flexpay/spending/router.py`.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/spending", tags=["spending"])
