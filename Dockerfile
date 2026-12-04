FROM python:3.11-slim

# LibreOffice (Word -> PDF uchun)
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-writer \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD gunicorn -w 1 -b 0.0.0.0:$PORT --timeout 180 app:app
