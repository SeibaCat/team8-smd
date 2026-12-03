"""Settings, read from environment variables (see .env.example).

Owner: Eric (Docker and configuration). Code reads settings from here, never
from os.environ directly, so there is one place to see what can be configured.
"""

import os

# SQLite file by default; PostgreSQL in Docker Compose from Milestone 3.
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///flexpay.db")
