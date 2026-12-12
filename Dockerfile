# The image of the API: Python 3.12 and uv, the locked dependencies, the code of flexpay.
# Owner: Eric (Docker and configuration).
FROM ghcr.io/astral-sh/uv:0.13.9-python3.12-trixie-slim

WORKDIR /app

# Copy the packages from uv's cache instead of linking them, compile the code once,
# and print the logs as soon as they are written.
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    PYTHONUNBUFFERED=1

# The dependencies first: this layer is rebuilt only when pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Then the code, which changes more often.
COPY README.md ./
COPY src/ src/
RUN uv sync --locked --no-dev

# The programs of the virtual environment (fastapi, python) without `uv run`.
ENV PATH="/app/.venv/bin:$PATH"

# Run as a user without privileges, not as root.
RUN useradd --system --no-create-home flexpay
USER flexpay

EXPOSE 8000
CMD ["fastapi", "run", "src/flexpay/main.py", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
