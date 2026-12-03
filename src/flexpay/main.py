"""The FlexPay API: one FastAPI application with the router of every module.

Run it with `uv run fastapi dev src/flexpay/main.py` (see the README).
Every module's router is already included here, so adding a module never
changes this file: each member only edits their own package.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from flexpay import database
from flexpay.catalogue.router import router as catalogue
from flexpay.employees.router import router as employees
from flexpay.payroll.router import router as payroll
from flexpay.plans.router import router as plans
from flexpay.savings.router import router as savings
from flexpay.spending.router import router as spending


@asynccontextmanager
async def lifespan(app: FastAPI):
    # The routers above import their models, so every table is known by now.
    database.create_tables()
    yield


app = FastAPI(title="FlexPay", lifespan=lifespan)

for router in (employees, catalogue, plans, spending, payroll, savings):
    app.include_router(router)


@app.get("/api/health")
def health() -> dict[str, str]:
    """Whether the API is up: for Docker and Azure health checks."""
    return {"status": "ok"}
