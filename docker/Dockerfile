# ==============================================================================
# Dockerfile for NYC-Taxi-BI (CSC12107 - Seminar Topic 1-3)
# Unified Python 3.11 image with DuckDB + dbt-duckdb + Mage.ai
# ==============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    REQUIRE_USER_AUTHENTICATION=0 \
    MAGE_PRESENTERS_DIRECTORY=/home/src/etl/mage_taxi

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /home/src

COPY requirements.txt /tmp/requirements.txt
RUN pip install --upgrade pip && pip install -r /tmp/requirements.txt

EXPOSE 6789

CMD ["mage", "start", "etl/mage_taxi"]
