"""The endpoints of the Benefits catalogue module, under /api/catalogue/.

TODO: `POST /` creates an item and `GET /` lists them, both reading and
writing the database. Example: `src/flexpay/spending/router.py`.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/catalogue", tags=["catalogue"])
