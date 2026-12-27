# --- Frontend build ---
FROM node:20-slim AS frontend
WORKDIR /app
COPY src/web/package*.json ./
RUN npm ci
COPY src/web/ ./
RUN npm run build

# --- Python runtime ---
FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

RUN python3 src/search/sqlite_load.py

# Copy the Vite build output into the static file directory
COPY --from=frontend /app/dist ./src/web/dist

EXPOSE 8002
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8002"]
