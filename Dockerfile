FROM node:22-bookworm-slim AS ui
WORKDIR /ui
ENV NEXT_TELEMETRY_DISABLED=1
COPY web/package*.json ./
RUN npm ci --no-fund --no-audit
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt && useradd -m atlas && install -d -m 700 -o atlas /app/.state
COPY agent/ agent/
COPY knowledge/ knowledge/
COPY results/*.json results/
COPY ui/ ui/
COPY scripts/build_demo.py scripts/
COPY workspace.py studio.py ./
COPY --from=ui /ui/out web/out
COPY web/public/appearance.js web/public/atlas.svg web/public/
RUN python scripts/build_demo.py
USER atlas
EXPOSE 8770
CMD ["uvicorn","workspace:create","--factory","--host","0.0.0.0","--port","8770","--no-proxy-headers"]
