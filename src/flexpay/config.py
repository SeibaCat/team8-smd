"""Settings, read from environment variables (see .env.example).

Owner: Eric (Docker and configuration). Code reads settings from here, never
from os.environ directly, so there is one place to see what can be configured.
"""

import os

# A SQLite file by default; PostgreSQL in Docker Compose, which sets it to
# postgresql+psycopg://flexpay:<password>@db:5432/flexpay (see compose.yaml).
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///flexpay.db")
