# Pinning the base image gives us full control over the Python version —
# no dependence on Render (or any host)'s auto-detected/default Python,
# which is what caused the pydantic-core/Rust build failures previously.
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# build-essential is only needed if a dependency ever falls back to
# compiling from source; harmless to keep, keeps builds resilient.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN mkdir -p /app/storage/uploads /app/storage/signed

EXPOSE 8000

# $PORT is provided by most PaaS hosts (Render, Railway, etc.); falls
# back to 8000 for local `docker run`.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
