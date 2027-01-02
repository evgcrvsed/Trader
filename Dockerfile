# Собираем интерфейс. В готовый образ попадёт только результат, сам Node.js там не нужен
FROM node:24-alpine AS frontend

WORKDIR /frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend .
RUN npm run build


FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN useradd --create-home bot && mkdir data && chown bot data

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend .
COPY --from=frontend /backend/static static

USER bot

ENTRYPOINT ["python", "main.py"]
