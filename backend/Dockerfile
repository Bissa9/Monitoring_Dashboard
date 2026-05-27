FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data

ENV FLASK_APP=wsgi.py
ENV PYTHONUNBUFFERED=1

EXPOSE 5001

ENV PORT=5001
CMD ["python", "-c", "import os; from wsgi import app; app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5001)))"]
