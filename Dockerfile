FROM python:3.12.8-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Invariant suite first (fails the run on any violation), then the end-to-end pipeline + benchmark.
CMD ["sh", "-c", "python -m pytest -q && python -m bondengine run"]
