FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# La semilla solo se ejecuta si HELPDESK_DEMO=1.
CMD ["sh", "-c", "python -m migrations.run && exec python -m scripts.start_server"]
