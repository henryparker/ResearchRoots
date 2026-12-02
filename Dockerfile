FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RESEARCHROOTS_ROOT=/app
WORKDIR /app
COPY requirements-stage4.lock.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements-stage4.lock.txt
COPY src ./src
COPY config ./config
COPY data/snapshots ./data/snapshots
COPY evaluation ./evaluation
RUN pip install --no-cache-dir --no-deps . && useradd --uid 10001 --create-home app && mkdir /app/state && chown app /app/state
USER app

FROM runtime AS mcp
ENV RESEARCHROOTS_MCP_TRANSPORT=streamable-http RESEARCHROOTS_MCP_HOST=0.0.0.0 RESEARCHROOTS_MCP_PORT=8001
EXPOSE 8001
CMD ["python", "-m", "researchroots.mcp_server"]

FROM runtime AS agent
ENV RESEARCHROOTS_AGENT_HOST=0.0.0.0
EXPOSE 8000
CMD ["python", "-m", "researchroots.service"]
