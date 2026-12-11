# Debian 13 (trixie) ships OpenSSL 3.5, which is required for ML-KEM hybrid groups.
FROM python:3.12-slim-trixie

RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 # fail the build loudly if the CLI is older than 3.5
 && openssl version && openssl version | grep -Eq "OpenSSL 3\.([5-9]|[1-9][0-9])"

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app

RUN useradd -r -u 10001 scanner
USER scanner

# Single worker on purpose: scan queue + rate limiter live in process memory.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
