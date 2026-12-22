FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app
COPY requirements.txt requirements-dev.txt /app/
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . /app/src/c03/

EXPOSE 8000
CMD ["uvicorn", "c03.api:app", "--host", "0.0.0.0", "--port", "8000"]
