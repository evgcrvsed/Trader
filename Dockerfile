FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN useradd --create-home bot && mkdir data && chown bot data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app .

USER bot

ENTRYPOINT ["python", "main.py"]
