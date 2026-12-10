FROM python:3.11-slim
WORKDIR /app
COPY . .
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 19830
CMD ["python3", "-m", "prismlamp", "--db", "/data/lamp.sqlite", "serve", "--bind", "0.0.0.0"]
