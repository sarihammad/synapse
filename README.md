# Synapse Backend

Synapse is an AI-powered digital twin service that learns from your coding and writing patterns to forecast what "future you" might do. It ingests events, stores structured and vectorized memories, and offers semantic insights and simulations via a FastAPI interface.

## Architecture

```mermaid
graph LR
  API[FastAPI API] -->|publish| Kafka((Kafka))
  Kafka --> Worker[Event Worker]
  Worker -->|persist| Postgres[(PostgreSQL)]
  Worker -->|vectors| Redis[(Redis Vector Store)]
  Worker -->|embeddings| LLM[LangChain + Embeddings]
  API -->|query| Redis
  API -->|read| Postgres
  API -->|insights/simulations| LLM
```

## Tech Stack

- Python 3.11, FastAPI, SQLAlchemy 2.x, Alembic
- PostgreSQL for relational storage
- Redis Stack for vector similarity search
- Kafka (Confluent) for ingestion pipeline
- LangChain + OpenAI (configurable) for embeddings and LLM flows
- Pytest for testing
- Docker & docker-compose for local orchestration

## Core Features

- **Event ingestion**: POST `/api/v1/events/ingest` validates, assigns IDs, and queues events on Kafka.
- **Semantic memory**: Worker persists events in Postgres and embeddings in Redis, enabling vector search.
- **Insights**: Generate focus-specific reports with `/api/v1/insights/generate` backed by LangChain prompts.
- **Future-self simulations**: Query `/api/v1/simulations/future_self` to receive tailored guidance from your modeled future self.

## Getting Started

```bash
cp .env.example .env
docker-compose up --build
```

This launches Postgres, Redis Stack, Kafka+Zookeeper, the FastAPI backend (`http://localhost:8000`), and the event consumer worker.

### Local Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
pytest
```

## API Examples

### Ingest Event
```bash
curl -X POST http://localhost:8000/api/v1/events/ingest \
  -H 'Content-Type: application/json' \
  -d '{
        "user_id": "<uuid>",
        "source": "code",
        "raw_text": "Refactored the async pipeline",
        "metadata": {"repo": "synapse", "file": "backend/app/main.py"}
      }'
```

### Semantic Search
```bash
curl -X POST http://localhost:8000/api/v1/search/memories \
  -H 'Content-Type: application/json' \
  -d '{
        "user_id": "<uuid>",
        "query": "How do I usually refactor code?",
        "top_k": 5
      }'
```

### Generate Insight
```bash
curl -X POST http://localhost:8000/api/v1/insights/generate \
  -H 'Content-Type: application/json' \
  -d '{
        "user_id": "<uuid>",
        "focus": "coding_style"
      }'
```

### Future Self Simulation
```bash
curl -X POST http://localhost:8000/api/v1/simulations/future_self \
  -H 'Content-Type: application/json' \
  -d '{
        "user_id": "<uuid>",
        "prompt": "I am choosing between two job offers; what would future me consider?"
      }'
```

## Environment Variables

See `.env.example` for required configuration. Key settings include `DATABASE_URL`, `REDIS_URL`, `KAFKA_BOOTSTRAP_SERVERS`, `OPENAI_API_KEY`, and model selections for embeddings/LLM.

## Testing

```bash
pytest
```

Pytest fixtures mock Kafka, Redis, and LLM calls so tests remain fast and deterministic.

## Logging & Error Handling

- Structured logging configured via `app/core/logging.py`.
- Domain-specific errors bubble through API handlers with appropriate HTTP codes.
- Dependency failures (Kafka, Redis, LLM) surface as 503 responses.

---

Synapse is designed for clarity and extensibility, showcasing clean architecture patterns ready for production hardening.
