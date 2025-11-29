FROM python:3.11-slim

WORKDIR /app

ARG CN_API_TOKEN
ENV CN_API_TOKEN=$CN_API_TOKEN

RUN apt-get update && apt-get install -y \
    gcc \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src
COPY environments/ ./environments
COPY app.py .
COPY .env .
COPY start.sh .
COPY start-dev.sh .
RUN chmod +x start.sh start-dev.sh

ENV PYTHONPATH=/app

EXPOSE 8000

CMD ["./start.sh"]
