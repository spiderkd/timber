FROM node:22-bookworm-slim AS frontend-builder

RUN corepack enable && corepack prepare pnpm@10.7.1 --activate

WORKDIR /app/nextjs-frontend
COPY nextjs-frontend/package.json nextjs-frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY nextjs-frontend/ ./
RUN pnpm run build


FROM python:3.12-bookworm AS runner

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app/fastapi_backend
COPY fastapi_backend/pyproject.toml fastapi_backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY fastapi_backend/ ./

COPY --from=frontend-builder /app/nextjs-frontend /app/nextjs-frontend
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN sed -i 's/\r$//' /app/docker-entrypoint.sh && chmod +x /app/docker-entrypoint.sh

EXPOSE 3000

CMD ["bash", "/app/docker-entrypoint.sh"]
