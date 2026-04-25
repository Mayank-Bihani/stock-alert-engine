FROM python:3.10-slim

WORKDIR /app

# Install system dependencies first
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install in batches to avoid timeout
RUN pip install --no-cache-dir --timeout=200 \
    fastapi==0.109.0 \
    uvicorn==0.27.0 \
    python-dotenv==1.0.0 \
    pydantic==2.5.3 \
    email-validator==2.1.0

RUN pip install --no-cache-dir --timeout=200 \
    sqlalchemy==2.0.23 \
    greenlet==3.0.1 \
    asyncpg==0.29.0 \
    psycopg2-binary==2.9.9 \
    alembic==1.13.1

RUN pip install --no-cache-dir --timeout=200 \
    redis==5.0.1 \
    celery==5.3.6 \
    kombu==5.3.4 \
    billiard==4.2.0 \
    amqp==5.2.0

RUN pip install --no-cache-dir --timeout=200 \
    httpx==0.26.0 \
    passlib[bcrypt]==1.7.4 \
    python-jose[cryptography]==3.3.0 \
    bcrypt==4.1.2

RUN pip install --no-cache-dir --timeout=200 \
    yfinance==0.2.36 \
    pandas==2.1.4 \
    numpy==1.26.3

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]