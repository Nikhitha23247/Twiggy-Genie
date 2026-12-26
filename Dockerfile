FROM node:20-alpine AS web
WORKDIR /web
COPY genie_frontend/ ./
RUN npm ci && VITE_API_URL= npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY Backend Backend
COPY --from=web /web/dist genie_frontend/dist
CMD ["sh", "-c", "uvicorn Backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
