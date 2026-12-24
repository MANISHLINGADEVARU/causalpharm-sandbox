# Isolated Docker Sandbox for CausalPharm-Sandbox MCP & Agent Runtime
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# System libs required by RDKit rendering
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxrender1 \
    libxext6 \
    libexpat1 \
    && rm -rf /var/lib/apt/lists/*

# Non-root sandbox user for strict isolation
RUN useradd --create-home --shell /bin/bash --uid 10001 sandbox
WORKDIR /app

COPY pyproject.toml README.md ./
COPY causalpharm ./causalpharm

RUN pip install --upgrade pip && pip install .

RUN mkdir -p /app/outputs && chown -R sandbox:sandbox /app
USER sandbox

EXPOSE 8080

# Default entrypoint runs the FastMCP tool server inside the isolated container
ENTRYPOINT ["causalpharm"]
CMD ["mcp-server", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8080"]
