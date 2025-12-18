# Static Content Translation Service

> FastAPI service that turns Excel content into multilingual MongoDB documents via a batched, cancellable translation pipeline.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![Gunicorn](https://img.shields.io/badge/Gunicorn-499848?logo=gunicorn&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![CircleCI](https://img.shields.io/badge/CircleCI-343434?logo=circleci&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-ECR%20%7C%20EKS-FF9900?logo=amazonaws&logoColor=white)

## Overview

Static Content Translation Service is a backend that lets content teams maintain site copy in plain Excel workbooks and publish it in many languages. Each sheet holds namespace, key and English text rows. The service reads the workbook, translates every entry into the requested target languages through an external machine-translation API, and stores one MongoDB document per sheet and language.

The translation client is built for long-running jobs. It batches texts, falls back to per-item calls when a batch fails, retries with configurable delays and timeouts, and honours a thread-safe cancellation flag tied to SIGTERM/SIGINT and the app lifespan. Jobs stop cleanly during a rollout instead of being cut off mid-write. The service ships as a Gunicorn/Uvicorn container and is deployed by CircleCI to AWS ECR and EKS.

## Features

- **Excel ingestion**
  - Upload a multi-sheet workbook of `Namespace / Key / English text` rows, with optional notes.
  - Give a comma-separated list of target languages.
  - One document is stored per sheet and language, for example `Homepage_fr`.
  - An optional `replace_indicator` replaces existing documents with the same identifier.
- **Amenities and things-to-do**
  - Dedicated upload endpoints for amenities and things-to-do content, with the same translation pipeline.
- **Translation retrieval**
  - GET endpoints serve static, dynamic (per property), amenities and things-to-do translations from MongoDB.
  - The static endpoint reports which of the requested languages were found and which are missing.
- **Single-text translation**
  - A Pydantic-validated endpoint translates one text on demand.
  - It reports whether the text was chunked, how many chunks were processed, and the response time.
- **Resilient translation client**
  - Smart batching groups texts for the batch API and falls back to individual calls on failure.
  - Retries, delays, rate limiting and timeouts are configurable.
- **Graceful shutdown**
  - A `threading.Event` cancellation flag is set on SIGTERM/SIGINT and checked by long-running jobs.
  - `/health` reports a degraded state while the service is shutting down.
- **Operations**
  - Per-environment configuration (local, dev, staging, prod) selected via `ENV`, covering CORS and translation tuning.
  - MongoDB access goes through a pooled client with configurable timeouts.
  - A Dockerfile, production and development Compose files, a Gunicorn start script and a CircleCI pipeline are included.

## Architecture

The service is a monolithic REST API. `app.py` builds a FastAPI app with CORS and a lifespan hook, and mounts three routers: single translation, uploads and fetching. Upload handlers parse Excel with pandas and pass texts to helpers that loop over the target languages. The helpers call the batch translator, which talks to the external translation API. Results go to MongoDB.

```mermaid
flowchart LR
    n_client(["API client / content editors"])
    subgraph sg2["Backend"]
        n_api["FastAPI app with routers"]
        n_batcher["Batch translator and retry logic"]
    end
    subgraph sg3["Data"]
        n_mongo[("MongoDB")]
    end
    subgraph sg4["Infrastructure"]
        n_cicd["CircleCI to ECR and EKS"]
    end
    subgraph sg5["External services"]
        n_translator_api{{"External M2M translation API"}}
    end
    n_client -->|Upload Excel / fetch translation| n_api
    n_api -->|Texts per target language| n_batcher
    n_batcher -->|HTTP single and batch translate| n_translator_api
    n_api -->|Store and read per-language docu| n_mongo
    n_cicd -->|Build image and deploy| n_api
```

### How it works

1. A client uploads an Excel file and a list of target languages to `/static-translation/upload-excel/`. The amenities and things-to-do uploads work the same way.
2. The API parses each sheet with pandas and extracts the namespace, key and English text.
3. For each language, the helpers send the texts to the batch translator. It groups them into batches, retries failures, and falls back to single-item calls if a batch fails.
4. Translated content is nested as `namespace -> key -> text` and written to MongoDB as one document per sheet and language.
5. Clients read the results back through the `/fetch-translation/...` endpoints.
6. If the process receives SIGTERM/SIGINT, the shared cancellation event stops in-flight jobs and the health check reports a degraded state.

## Tech Stack

| Layer | Technology |
|-------|------------|
| Language | Python |
| Web framework | FastAPI, Pydantic |
| Servers | Uvicorn, Gunicorn |
| Database | MongoDB (PyMongo) |
| Data processing | pandas, openpyxl |
| HTTP client | requests |
| Configuration | python-dotenv, per-environment config modules |
| Containers | Docker, Docker Compose |
| CI/CD and cloud | CircleCI, AWS ECR, AWS EKS |

## Project Structure

```
.
├── app.py                    # FastAPI app, lifespan, signal handling, health check
├── src/
│   ├── api/
│   │   ├── translation.py        # POST /translate/
│   │   ├── st_translation.py     # Excel, amenities, things-to-do uploads
│   │   └── fetch_translation.py  # GET translation endpoints
│   └── utils/
│       ├── translator.py         # External API client, retries, cancellation
│       ├── batch_translator.py   # Batching with per-item fallback
│       ├── helpers.py            # Per-language translation processing
│       ├── database.py           # MongoDB wrapper
│       └── logger.py
├── environments/             # Per-environment configuration
├── Dockerfile
├── docker-compose.yml        # Production (Gunicorn)
├── docker-compose.dev.yml    # Development (Uvicorn, reload)
├── start.sh / start-dev.sh
├── .circleci/config.yml      # Build, push to ECR, deploy to EKS
├── requirements.txt
└── .env.example
```

## Getting Started

### Prerequisites

- Python 3.10+
- A MongoDB instance
- Access to the external translation API
- Docker (optional)

### Installation

```bash
git clone https://github.com/zain-mirza-1060/excel-translation-api.git
cd excel-translation-api
pip install -r requirements.txt
```

> `requirements.txt` includes a private utilities dependency (`cuddly-nest-utils`) that is not publicly available. You will need access to it, or you will need to adapt the import, before the install succeeds.

### Environment Variables

Copy the template and fill in your values:

```bash
cp .env.example .env
```

| Variable | Description | Required |
|----------|-------------|----------|
| `ENV` | Environment name (local, dev, staging, prod) | No |
| `DATABASE_PASSWORD` | MongoDB password substituted into the URI | No |
| `SECRET` | Secret value from the env template | No |
| `MONGO_URI` | MongoDB connection string | No |
| `MONGO_HOST` | MongoDB host | No |
| `MONGO_PORT` | MongoDB port | No |
| `MONGO_USER` | MongoDB user | No |
| `MONGO_PASSWORD` | MongoDB password | No |
| `MONGO_DB_NAME` | Database name | No |
| `MONGO_COLLECTION` | Collection name | No |
| `MONGO_SERVER_SELECTION_TIMEOUT` | Server selection timeout | No |
| `MONGO_CONNECT_TIMEOUT` | Connect timeout | No |
| `MONGO_SOCKET_TIMEOUT` | Socket timeout | No |
| `MONGO_MAX_POOL_SIZE` | Connection pool size | No |
| `TRANSLATION_TIMEOUT` | Translation request timeout in seconds | No |

Variables are marked optional because the per-environment config modules supply defaults. In practice you need a reachable MongoDB connection.

### Running locally

```bash
uvicorn app:app --reload --port 8000
```

Interactive API docs are served by FastAPI at `http://localhost:8000/docs`.

With Docker Compose (production-style, Gunicorn with Uvicorn workers):

```bash
docker-compose up --build -d
```

For development with hot reload:

```bash
docker-compose -f docker-compose.dev.yml up --build
```

### Running tests

The repository does not include an automated test suite yet.

### Building / Deployment

```bash
docker build -t cn-translations .
```

The CircleCI pipeline in `.circleci/config.yml` builds the image, pushes it to AWS ECR and rolls it out to EKS.

## Usage

Upload an Excel workbook for translation:

```bash
curl -X POST http://localhost:8000/static-translation/upload-excel/ \
  -F "file=@content.xlsx" \
  -F "languages=fr,de,es" \
  -F "replace_indicator=true"
```

Fetch the stored translations:

```bash
curl "http://localhost:8000/fetch-translation/static/Homepage?languages=fr,de"
```

Translate a single text:

```bash
curl -X POST http://localhost:8000/translate/ \
  -H "Content-Type: application/json" \
  -d '{"text": "Welcome home", "source_lang": "en", "target_lang": "fr"}'
```

Main routes:

| Method | Route | Purpose |
|--------|-------|---------|
| POST | `/translate/` | Translate a single text |
| POST | `/static-translation/upload-excel/` | Upload and translate static content |
| POST | `/static-translation/upload-amenities/` | Upload and translate amenities |
| POST | `/static-translation/upload-things-to-do/` | Upload and translate things-to-do |
| GET | `/fetch-translation/static/{identifier}` | Fetch static translations |
| GET | `/fetch-translation/dynamic/{property_id}` | Fetch property translations |
| GET | `/fetch-translation/amenities` | Fetch amenities translations |
| GET | `/fetch-translation/things-to-do` | Fetch things-to-do translations |
| GET | `/health` | Health check |

## License

Released under the MIT License, see [LICENSE](LICENSE).
