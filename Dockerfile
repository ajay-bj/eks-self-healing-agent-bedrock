FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd -r -g 10001 agent && useradd -r -u 10001 -g agent -d /app -s /sbin/nologin agent

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

USER 10001
EXPOSE 8000
CMD ["python", "-m", "src.main"]
