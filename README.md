# Loan Application Processing Service

FastAPI service structured around Clean Architecture boundaries:

- `app/domain`: Pydantic domain models, validation errors, and loan approval policy.
- `app/usecases`: application workflows and ports used by the domain-facing code.
- `app/interfaces`: REST controllers and Kafka consumer entrypoint.
- `app/infrastructure`: Kafka, SQLAlchemy/PostgreSQL, and Redis adapters.

The FastAPI app accepts applications, publishes them through an `ApplicationPublisher` port, and reads the latest status through cache-first lookup. Domain models are Pydantic models, while business decisions stay in the domain policy. The Kafka consumer reads messages, runs the processing use case, persists the decision, and caches it for one hour.

## Local run

Install dependencies and run the compose stack:

```bash
python3 -m pip install -r requirements.txt
docker compose up --build
```

The `POST /application` endpoint only publishes to Kafka. Run the consumer
alongside the API, then repeat `GET /application/{applicant_id}` if the first
read happens before the message is processed.

For non-Docker execution with external services:

```bash
export DATABASE_URL=postgresql+asyncpg://loan:loan@localhost:5432/loan_applications
export REDIS_URL=redis://localhost:6379/0
export KAFKA_BOOTSTRAP_SERVERS=localhost:9092
uvicorn main:app --reload
python -m app.interfaces.consumers.loan_application_consumer
```

## Configuration

- `AUTO_APPROVE_MAX_AMOUNT`: defaults to `10000`.
- `CACHE_TTL_SECONDS`: defaults to `3600`.
- `KAFKA_APPLICATIONS_TOPIC`: defaults to `loan-applications`.

## Tests

```bash
python3 -m pytest
```

Run coverage with the configured 80% minimum:

```bash
python3 -m coverage run -m pytest
python3 -m coverage report
```
