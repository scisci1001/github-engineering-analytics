# GitHub Engineering Analytics

A Python and MongoDB backend project for collecting and analyzing GitHub repository activity, pull requests, issues, commits, reviews, contributors, and engineering metrics.

---

## 1. Project Purpose

This project is intended as a portfolio-quality backend engineering project that demonstrates:

- Senior-level backend engineering practices
- Python backend development
- MongoDB data modeling and querying
- Integration with an external REST API
- Asynchronous and incremental data ingestion
- API design
- Performance-conscious database access
- Testing and maintainability
- Production-oriented architecture decisions

The project should be suitable for presentation on GitHub and LinkedIn and should provide meaningful discussion topics for technical interviews.

A key design goal is to use MongoDB where its document-oriented model provides a meaningful advantage over a traditional relational design.

---

## 2. Repository Metadata

**Repository name:** `github-engineering-analytics`

**Repository description:**  
`A Python and MongoDB backend for collecting and analyzing GitHub repository activity, pull requests, issues, commits, and engineering metrics.`

---

## 3. Current Project Status

**Current phase:** Implementation — PR synchronization API and real initial/incremental imports verified; issue ingestion next

**Overall status:** 🟡 In progress

**Current milestone:** Full local regression verified through I-035: 227 passed in 68.40s on 2026-12-12. I-036: real initial PR sync completed with 491 processed records in 618.476s; repeat incremental sync completed with one processed record in 2.389s and unchanged checkpoint. Persisted sync state was inspected. Post-repeat PR document count has not yet been reported.

**Next step:** Implement issue domain model, then issue persistence, retrieval, synchronization and API. Finish the PR E2E count/index checks and revisit long-running synchronous requests before deployment.

---

## 4. Project Scope

The application will import data from public GitHub repositories and store relevant information in MongoDB.

The system should eventually support arbitrary public GitHub repositories instead of being hard-coded to one repository.

Initial candidate repositories may include:

- Spring Boot
- FastAPI
- Pydantic
- Other active open-source repositories selected later

The first implementation should deliberately limit imported history so development remains practical and GitHub API rate limits remain manageable.

Possible initial limits:

- 500–2,000 recent commits
- 500 recent pull requests
- 500 recent issues
- Associated reviews
- Contributor information

These numbers are provisional and may be adjusted after testing GitHub API behavior.

---

## 5. High-Level Architecture

Initial target architecture:

```text
GitHub API
    |
    v
Repository Import / Synchronization
    |
    v
MongoDB
    |
    v
Analytics Service
    |
    v
FastAPI REST API
```

Potential future extensions:

```text
Background Jobs / Scheduler
        |
        v
Incremental Synchronization

MongoDB
   |
   +--> Engineering Metrics API
   |
   +--> Search / Analytics
   |
   +--> AI / Semantic Analysis
```

---

## 6. Confirmed Decisions

Decisions in this section are considered accepted unless explicitly changed later.

### D-001 — Project Topic

**Decision:** GitHub repository engineering analytics.

**Reasoning:**  
GitHub provides real-world, heterogeneous, hierarchical JSON data. Repository metadata, pull requests, issues, reviews, commits, users, labels, and related entities differ structurally and provide a credible use case for MongoDB.

The topic also demonstrates external API integration and is directly relevant to software engineering.

---

### D-002 — Primary Technology Focus

**Decision:**

- Python
- MongoDB

The project should demonstrate both technologies as first-class components rather than using either one superficially.

---

### D-003 — Input Data

**Decision:** Use real public GitHub repositories as the primary input source.

Generated data may later be used for testing, performance testing, edge cases, or load simulation, but not as the project's primary dataset.

---

### D-004 — Repository Selection Strategy

**Decision:** The application must eventually support arbitrary public GitHub repositories.

Initial development may use a small number of known repositories for repeatable testing.

The repository selection must therefore be configuration/input driven rather than hard-coded into the domain logic.

---

### D-005 — Portfolio Positioning

**Decision:** The project should look like a senior backend engineering project, not a MongoDB CRUD tutorial.

The implementation should therefore emphasize:

- Architectural separation
- Explicit domain modeling
- API boundaries
- Failure handling
- Idempotency
- Incremental synchronization
- Index design
- Query performance
- Testing
- Maintainability
- Observability
- Documentation of trade-offs

---

### D-006 — MVP Analytics Scope

**Decision:** The MVP will implement exactly seven primary analytics areas:

- Pull request lead time
- Time to first review
- Pull request size statistics
- Pull request size vs. review time
- Contributor activity
- Issue resolution time
- Repository activity trends over time for pull requests and issues

**Reasoning:**  
This set is broad enough to demonstrate meaningful MongoDB aggregation, time-based analysis, relationships between GitHub entities, indexing, and senior backend design without turning the project into a large analytics product.

Repository-level commit activity was intentionally removed from the MVP after the commit-modeling decision in D-007.

Additional metrics are deferred until after the MVP.

---

### D-007 — Commit Modeling

**Decision:** Pull-request commits will be embedded in `pull_requests.commits[]`. The MVP will not use a separate `commits` collection.

**Reasoning:**  
Within the current analytics scope, commits are primarily relevant as part of the pull request aggregate. Embedding them keeps related data together and supports commit-per-PR analytics without unnecessary cross-collection access.

Because direct pushes to the default branch can exist independently of pull requests, repository-wide commit activity would require a separate repository commit model. That metric is not important enough for the MVP to justify the extra collection and synchronization complexity.

**Consequence:** Repository activity trends in the MVP cover pull requests and issues, not repository-wide commit history.

---

### D-008 — MongoDB Document Schema

**Decision:** The MVP uses four top-level collections: `repositories`, `pull_requests`, `issues`, and `sync_states`.

Pull request `reviews[]` and `commits[]` are embedded. Lightweight user identity snapshots are embedded where needed.

Derived analytics values such as lead time, first-review time, commit count, and issue resolution time are calculated in aggregation pipelines rather than persisted.

Indexes are centered on repository-scoped access patterns. Additional multikey indexes will only be introduced when query measurements justify them.

**Reasoning:**  
The schema is designed around the project's analytics use cases and aggregate boundaries rather than mirroring GitHub's API resources or applying relational normalization mechanically.

---

### D-009 — MongoDB Feature Scope

**Decision:** The MVP will use aggregation pipelines as its primary analytics mechanism, together with compound indexes, selective multikey indexes, bulk upserts, schema validation, and `explain()`-based query-plan analysis.

`$unwind` and `$facet` will be used where they naturally support embedded-array analytics and combined repository-level views.

The MVP will defer `$lookup`, change streams, TTL indexes, text search, time-series collections, and window functions unless a concrete requirement emerges.

**Reasoning:**  
The project should demonstrate MongoDB depth through features that solve real problems rather than maximize the number of technologies or operators used.

---


### D-010 — FastAPI Framework

**Decision:** Use FastAPI as the HTTP API framework.

FastAPI is restricted to the transport layer. Application, synchronization, analytics, and persistence logic must remain framework-independent.

---

### D-011 — Direct PyMongo Usage

**Decision:** Use the official PyMongo driver directly, preferably through its asynchronous API.

Do not use an ODM in the MVP. MongoDB-specific behavior should remain explicit, while PyMongo access is isolated behind repository/data-access abstractions.

---

### D-012 — Synchronous MVP Synchronization

**Decision:** Repository synchronization runs synchronously inside the API request in the MVP.

Synchronization is bounded by configurable import limits and only one sync may run per repository at a time.

The synchronization service must remain independent from FastAPI so the same logic can later be executed by a background worker.

---

### D-013 — Incremental Synchronization Strategy

**Decision:** Use independent resource-level `updated_at` checkpoints for pull requests and issues. Writes are idempotent upserts, and checkpoints advance only after a complete successful resource synchronization.

Interrupted runs safely replay data from the previous successful checkpoint instead of persisting fragile pagination state.

---

### D-014 — GitHub Rate-Limit and Retry Strategy

**Decision:** Use authenticated GitHub API requests, serial execution in the MVP, rate-limit header monitoring, bounded exponential backoff, finite retries, and conditional requests where useful.

---

### D-015 — GitHub REST API for MVP

**Decision:** Use GitHub REST API for the MVP.

GraphQL is deferred as a later comparison or optimization exercise rather than included in the initial implementation.

---

### D-016 — Application API Authentication

**Decision:** The MVP will not implement user accounts or JWT authentication.

Local development may run without authentication. Public deployments should protect write and synchronization endpoints with a simple API key supplied through configuration, while read-only analytics endpoints may remain public.

---

### D-017 — Typed Configuration and Secret Management

**Decision:** Use `pydantic-settings` for centralized typed configuration.

Configuration is supplied through environment variables. Local development may use `.env`; `.env.example` is committed for documentation. GitHub tokens, API keys, and credential-bearing MongoDB URIs must never be committed.

---

### D-018 — Layered Testing Strategy

**Decision:** Use layered testing with unit tests, GitHub-client tests using mocked HTTP transport, real MongoDB integration tests through Testcontainers, FastAPI API tests, explicit failure-path tests, and a small number of end-to-end smoke tests.

Target approximately 80% overall code coverage as a guideline, with priority given to critical business logic and failure scenarios rather than maximizing the percentage.

---



---

---

---

### D-019 — Local Development Environment

**Decision:** Run FastAPI directly on the developer host in an isolated Python environment and run MongoDB through Docker Compose with a persistent development volume.

Integration tests use a separate Testcontainers-managed MongoDB instance. Mongo Express is optional. Containerizing the application itself is deferred until the application is stable.

---

### D-020 — Python Project and Dependency Management

**Decision:** Use `uv` for Python project, dependency, virtual-environment, and lockfile management.

Dependencies are declared in `pyproject.toml`; `uv.lock` is committed for reproducibility; `.venv/` remains local and uncommitted. Runtime and development dependencies are managed separately.

---

### D-021 — Code Quality Tooling

**Decision:** Use Ruff for linting and formatting, mypy for static type checking, pytest for tests, and pre-commit for fast local quality checks.

Black is intentionally omitted because Ruff formatter provides the formatting layer. The project's own code starts from a strict mypy posture, with only targeted exceptions for third-party typing limitations.

---

### D-022 — GitHub Actions CI

**Decision:** Use GitHub Actions on pull requests and pushes to `main`, with parallel `quality` and `test` jobs.

The quality job runs Ruff linting, Ruff formatting checks, and mypy. The test job runs the complete pytest suite, Testcontainers-based MongoDB integration tests, smoke tests, and coverage reporting.

Docker image building and deployment are not part of the MVP CI pipeline.

---

### D-023 — MVP Observability

**Decision:** Use structured logging, request/correlation IDs, synchronization lifecycle events, `/health`, `/ready`, operational sync measurements in logs, and centralized typed exception handling.

Prometheus, Grafana, OpenTelemetry, and a dedicated metrics endpoint are deferred.

---

### D-024 — Backend-Only MVP

**Decision:** The MVP is backend/API-only.

FastAPI Swagger/OpenAPI documentation is the interactive interface. A separate frontend or analytics dashboard is deferred unless it later adds clear portfolio value.

---

### D-025 — Public Cloud Deployment

**Decision:** Deploy the portfolio MVP on Google Cloud Run with a MongoDB Atlas Free cluster, preferably on GCP.

Cloud Run should scale to zero with a low maximum instance count. Read-only analytics and API documentation may be public, while write/synchronization endpoints remain API-key protected.

The deployment is explicitly designed to remain within free-tier limits, with billing alerts and conservative resource constraints.

---

### D-026 — Post-MVP AI Extension

**Decision:** After the core MVP is complete, add semantic search over GitHub issues and pull requests using an application-level `EmbeddingService` and MongoDB Vector Search.

Issue/PR text is added to the stored model only when required by the AI use case. A later RAG layer may answer repository-engineering questions with explicit source references.

LangChain and similar orchestration frameworks are intentionally deferred for the first implementation.

---


### I-001 — Python Project Bootstrap

**Decision:** Initialize the application as a Python 3.13 `uv` application project using a `src/` layout.

Core structure:

```text
src/github_analytics/
├── api/
├── application/
├── config/
├── domain/
├── infrastructure/
│   ├── github/
│   └── mongodb/
└── main.py
```

The application remains backend-focused and uses FastAPI as the transport layer.

Python version policy:

```text
.python-version -> 3.13
requires-python = ">=3.13,<3.14"
```

The project is an application rather than a reusable library, so supporting multiple Python minor versions is not an MVP requirement.

---

### I-002 — Python Tooling Configuration

**Decision:** Centralize Python project metadata, dependencies, linting, formatting, static typing, test configuration, and coverage configuration in `pyproject.toml`.

Runtime dependencies:

- FastAPI
- HTTPX
- pydantic-settings
- PyMongo
- Uvicorn

Development dependencies:

- mypy
- pre-commit
- pytest
- pytest-asyncio
- pytest-cov
- Ruff
- Testcontainers

Ruff configuration:

```text
target-version = py313
line-length = 120
rules = E, F, I, UP, B, SIM
```

`E501` remains ignored because line wrapping is handled by the formatter.

mypy configuration:

```text
strict = true
```

pytest configuration:

```text
asyncio_mode = auto
```

Coverage uses branch coverage.

Exact dependency resolution is stored in the committed `uv.lock`.

---

### I-003 — Repository Ignore Policy

**Decision:** Keep `.gitignore` project-specific rather than using the full generic Python template.

Ignore only relevant generated/local artifacts such as:

- Python bytecode/cache,
- `.venv/`,
- local `.env` files,
- pytest/coverage artifacts,
- mypy/Ruff caches,
- packaging output,
- IDE metadata,
- OS-specific temporary files,
- log files.

Do not ignore:

- `.python-version`,
- `uv.lock`,
- `.env.example`.

---

### I-004 — Initial FastAPI Bootstrap

**Decision:** The initial runnable application contains:

- typed `Settings` implemented with `pydantic-settings`,
- cached `get_settings()`,
- FastAPI `create_app()` application factory,
- module-level `app = create_app()`,
- `/health` endpoint,
- first API test using FastAPI `TestClient`,
- `.env.example`,
- minimal README run/test/quality-check instructions.

Initial `/health` behavior:

```json
{
  "status": "ok"
}
```

The initial bootstrap intentionally does not yet include:

- MongoDB connection lifecycle,
- `/ready`,
- GitHub API calls,
- repository persistence,
- synchronization,
- analytics,
- application containerization,
- cloud deployment.

---

### I-005 — Async MongoDB and Application Readiness

**Decision:** Use asynchronous I/O consistently across GitHub HTTP calls and MongoDB operations.

MongoDB will use PyMongo `AsyncMongoClient`.

The async choice is made for architectural consistency and non-blocking I/O, not because synchronous PyMongo would be technically invalid.

The main request path is expected to contain multiple I/O-bound operations:

```text
FastAPI async endpoint
        |
        +--> async GitHub HTTP request
        |
        +--> async MongoDB operation
```

Keeping the external HTTP client and database client async avoids mixing event-loop code with blocking database calls or thread-pool boundaries.

#### FastAPI lifecycle

Create and close the MongoDB client through FastAPI lifespan handling.

Do not create a global MongoDB client at module-import time.

Lifecycle:

```text
FastAPI startup
    |
    v
AsyncMongoClient
    |
    v
Application running
    |
    v
FastAPI shutdown
    |
    v
client.close()
```

#### Local MongoDB

Run MongoDB locally with Docker Compose and a persistent development volume.

The FastAPI application continues to run directly on the host during normal development.

```text
Host: IntelliJ / uv / FastAPI
        |
        | localhost:27017
        v
Docker Compose: MongoDB
```

#### Health and readiness

Keep `/health` independent from infrastructure dependencies.

`GET /health` answers whether the application process is alive.

Add:

```text
GET /ready
```

The readiness endpoint performs a MongoDB `ping`.

Expected healthy response:

```json
{
  "status": "ready",
  "mongodb": "ok"
}
```

If MongoDB is unavailable, `/ready` returns:

```text
503 Service Unavailable
```

rather than a generic 500 response.

#### MongoDB timeout

Use a short configurable MongoDB server-selection timeout so readiness failures are reported quickly.

Initial development value:

```text
2000 ms
```

Configuration example:

```text
MONGODB_SERVER_SELECTION_TIMEOUT_MS=2000
```

#### Testing

API-level readiness tests should not depend on a real MongoDB instance.

Use a fake/mock MongoDB dependency for:

- ready -> 200,
- unavailable -> 503.

Real MongoDB behavior is tested separately using Testcontainers.

**Decision summary:** Use PyMongo `AsyncMongoClient` and keep GitHub HTTP plus MongoDB access consistently async. Manage the MongoDB client through FastAPI lifespan, run local MongoDB in Docker Compose, keep `/health` infrastructure-independent, and add `/ready` with MongoDB ping and explicit 503 behavior.

---

### I-006 — Package Build Configuration

**Decision:** Use `uv_build` as the project build backend and explicitly map the distribution name to the shorter Python package name.

Project/distribution name:

```text
github-engineering-analytics
```

Python import package:

```text
github_analytics
```

Required `pyproject.toml` configuration:

```toml
[build-system]
requires = ["uv_build>=0.13.8,<0.14"]
build-backend = "uv_build"

[tool.uv.build-backend]
module-name = "github_analytics"
```

This is required because `uv_build` would otherwise derive the module name `github_engineering_analytics` from the project name.

---

### I-007 — Test Environment Warning Cleanup

**Decision:** Keep the test environment warning-free where practical.

Add the following pytest-asyncio configuration explicitly:

```toml
asyncio_default_fixture_loop_scope = "function"
```

This avoids relying on a changing future default.

Add `httpx2` as a development dependency for Starlette/FastAPI `TestClient` compatibility while retaining regular `httpx` as the runtime HTTP client for GitHub API integration.

```text
runtime:
    httpx

dev/test:
    httpx2
```

---

### I-008 — Project Favicon

**Decision:** Add a project-specific favicon and serve it from:

```text
GET /favicon.ico
```

The route is excluded from OpenAPI documentation.

The favicon is stored under:

```text
src/github_analytics/static/favicon.ico
```

An API test verifies that the favicon returns `200 OK` with the `image/x-icon` content type.

---

### I-009 — MongoDB Readiness Slice Implementation

**Decision:** Implement the first MongoDB infrastructure slice with:

- Docker Compose for local MongoDB,
- PyMongo `AsyncMongoClient`,
- FastAPI lifespan-based MongoDB client creation/shutdown,
- configurable MongoDB server-selection timeout,
- `/ready` endpoint,
- `503 Service Unavailable` when MongoDB cannot be reached,
- API readiness tests using dependency overrides/fakes.

The readiness implementation keeps `/health` independent from MongoDB availability.

The intended development flow is:

```text
docker compose up -d
uv run pytest
uv run uvicorn github_analytics.main:app --reload
```

---

### I-010 — Local MongoDB Version Compatibility

**Decision:** Use MongoDB 4.4 for local Docker-based development on the current development machine because the CPU does not support AVX.

MongoDB 5.0 and newer require AVX and therefore exit immediately on this machine.

Local Compose image:

```yaml
image: mongo:4.4
```

This is a development-machine compatibility workaround, not an architectural downgrade.

Environment split:

```text
Local development:
    MongoDB 4.4
    -> CRUD
    -> indexes
    -> compatible aggregation pipelines
    -> sync logic
    -> local API/integration development

Cloud / portfolio deployment:
    MongoDB Atlas current supported version
    -> production-like deployment
    -> modern MongoDB capabilities
    -> Vector Search / AI extension
```

Features that require newer MongoDB versions must not be assumed to work in the local 4.4 container.

MongoDB Vector Search remains an Atlas/cloud concern and is not expected to run in the local MongoDB 4.4 environment.

---

### I-011 — Layered FastAPI Application Structure

**Decision:** Keep `main.py` as a minimal application entry point and move application assembly, routes, dependencies, and infrastructure concerns into dedicated modules.

Target structure:

```text
src/github_analytics/
├── main.py
├── app.py
├── api/
│   ├── router.py
│   ├── system.py
│   └── dependencies.py
├── application/
├── domain/
├── infrastructure/
│   └── mongodb/
└── config/
```

`main.py` should contain only:

```python
from github_analytics.app import create_app

app = create_app()
```

`app.py` owns FastAPI application assembly and lifespan wiring.

API routes use FastAPI terminology such as routers/endpoints rather than introducing Java-style controller naming.

Application services will live under `application/`, while MongoDB and GitHub implementations remain under `infrastructure/`.

The goal is separation of concerns without reproducing unnecessary Java/Spring ceremony.

---

### I-012 — Explicit MongoDB Schema Initialization Command

**Decision:** Keep MongoDB collection/index/schema initialization separate from FastAPI startup.

Add:

```text
src/github_analytics/infrastructure/mongodb/schema.py
src/github_analytics/infrastructure/mongodb/init_db.py
```

`schema.py` defines:

- collection validators,
- index definitions,
- the reusable `initialize_database()` function.

`init_db.py` is a thin executable wrapper that:

1. loads settings,
2. creates a MongoDB connection,
3. verifies connectivity,
4. calls `initialize_database()`,
5. closes the MongoDB client in `finally`.

Run with:

```powershell
uv run python -m github_analytics.infrastructure.mongodb.init_db
```

The initializer is idempotent:

- missing collections are created,
- existing validators are updated with `collMod`,
- indexes use stable explicit names and are reconciled by MongoDB.

Initialization is intentionally not part of FastAPI startup so `/health` can still work if MongoDB is unavailable.

---

### I-013 — MongoDB Schema and Index Set

**Decision:** Initialize and validate the four MVP collections:

```text
repositories
pull_requests
issues
sync_states
```

Use MongoDB JSON Schema validation for stable required fields and BSON types without over-constraining future document evolution.

Initial indexes include:

#### repositories

- unique `github_id`
- unique `full_name`

#### pull_requests

- unique `(repository_id, number)`
- `(repository_id, created_at)`
- `(repository_id, merged_at)`
- `(repository_id, author.github_id)`

#### issues

- unique `(repository_id, number)`
- `(repository_id, created_at)`
- `(repository_id, closed_at)`
- `(repository_id, author.github_id)`

#### sync_states

- unique `(repository_id, resource)`

The schema remains compatible with MongoDB 4.4 for local development.

---

### I-014 — Real MongoDB Integration Tests

**Decision:** Use Testcontainers to validate real MongoDB behavior separately from mocked API tests.

Integration tests explicitly use:

```text
mongo:4.4
```

because the current development CPU does not support AVX.

The test suite verifies:

- all expected collections are created,
- all expected indexes are created,
- unique indexes are enforced,
- invalid documents are rejected by schema validation,
- `initialize_database()` is idempotent.

Tests use a unique temporary database and remove it after execution.

Use the current Testcontainers import path:

```python
from testcontainers.community.mongodb import MongoDbContainer
```

rather than the deprecated legacy import.

The integration test suite has been executed successfully on the development machine:

```text
5 passed
```

---

### I-015 — uv Link Mode on Windows Development Machine

**Decision:** Configure `uv` to use copy mode on the current development setup.

The project resides on the `D:` drive while the default `uv` cache is typically on the user profile drive. Cross-filesystem hardlinks are therefore unavailable and `uv` falls back to file copies with a warning.

Configure:

```toml
[tool.uv]
link-mode = "copy"
```

This makes the intended behavior explicit and suppresses the hardlink fallback warning.

This is a local/project-environment performance configuration and does not change dependency resolution or runtime behavior.

---

### I-016 — GitHub Repository REST Client

**Decision:** Add the first GitHub REST integration slice before exposing repository-creation API endpoints.

The client is responsible for fetching canonical repository metadata from GitHub rather than requiring callers to provide all repository fields manually.

Structure:

```text
application/github_repository_client.py
domain/errors.py
infrastructure/github/client.py
tests/github/test_github_repository_client.py
```

#### Client boundary

Define an application-level protocol:

```python
class GitHubRepositoryClient(Protocol):
    async def get_repository(self, full_name: str) -> GitHubRepository: ...
```

The application layer depends on this protocol rather than directly on HTTPX.

#### HTTP implementation

Use async HTTPX for GitHub REST calls.

The client sends:

```text
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2026-03-10
Authorization: Bearer <token>   # when configured
```

Pinning the GitHub REST API version keeps behavior explicit and reproducible.

Configuration:

```text
GITHUB_API_BASE_URL=https://api.github.com
GITHUB_API_VERSION=2026-03-10
GITHUB_TOKEN=<optional token>
```

#### Domain mapping

Map the GitHub repository response directly into the existing `GitHubRepository` domain model.

Canonical fields include:

- GitHub repository ID,
- owner,
- name,
- full name,
- default branch,
- HTML URL,
- GitHub created timestamp,
- GitHub updated timestamp.

#### Error mapping

Map transport/API outcomes into explicit domain/application errors:

- HTTP 404 -> `RepositoryNotFoundError`
- rate-limit response -> `GitHubRateLimitError`
- other GitHub HTTP errors -> `GitHubApiError`

This prevents FastAPI/application code from depending on raw HTTPX exceptions or status handling.

#### Testing

Use `httpx.MockTransport` for GitHub client tests.

Tests must not call the real GitHub API.

The initial tests cover:

- successful repository mapping,
- request headers,
- authentication header,
- 404 mapping,
- rate-limit mapping,
- generic server error mapping,
- invalid `owner/repository` input.

**Decision summary:** Fetch repository metadata through an async GitHub REST client behind an application protocol, pin the REST API version, map responses into the domain model, and isolate HTTP-specific errors from higher layers.

---

### I-017 — Repository Application Service and Registration API

**Decision:** Connect the GitHub repository metadata client and MongoDB repository persistence through an application-level `RepositoryService`, then expose the first write API endpoint.

Flow:

```text
POST /repositories
        |
        v
RepositoryService
        |
        +--> GitHubRepositoryClient
        |
        +--> RepositoryRepository
```

#### RepositoryService

Add an application service responsible for orchestration:

```python
class RepositoryService:
    async def register(self, full_name: str) -> GitHubRepository:
        repository = await self._github_client.get_repository(full_name)
        return await self._repository_repository.upsert(repository)
```

The service coordinates external GitHub metadata lookup and persistence without depending on FastAPI or PyMongo-specific APIs.

#### API contract

Add:

```text
POST /repositories
```

Request:

```json
{
  "full_name": "fastapi/fastapi"
}
```

The client supplies only the canonical GitHub repository identifier.

The application fetches the remaining metadata from GitHub and persists it.

#### API security

The write endpoint is protected with:

```text
X-API-Key
```

API-key validation uses constant-time comparison.

If API-key authentication is not configured, the protected endpoint is treated as unavailable.

#### API models

Use dedicated Pydantic request/response models rather than exposing domain objects directly.

The response includes:

- internal repository ID,
- GitHub repository ID,
- owner,
- name,
- full name,
- default branch,
- HTML URL,
- GitHub timestamps,
- persistence audit timestamps.

#### Centralized exception mapping

Register FastAPI exception handlers centrally.

Mappings:

```text
RepositoryNotFoundError -> 404 Not Found
GitHubRateLimitError    -> 503 Service Unavailable
GitHubApiError          -> 502 Bad Gateway
```

Routes should not contain repeated transport-specific `try/except` logic.

#### Lifecycle wiring

FastAPI lifespan now owns both long-lived infrastructure clients:

- MongoDB client,
- GitHub HTTP client.

Both are created during application startup and closed during shutdown.

#### Testing

Add:

- unit tests for `RepositoryService` using fake GitHub/persistence implementations,
- API tests using dependency overrides and a fake service,
- no real GitHub calls in automated tests.

The full test suite has been executed successfully after this slice was added.

**Decision summary:** Repository registration is implemented through a thin FastAPI route, an application-level orchestration service, the GitHub client abstraction, and the MongoDB repository abstraction. The first protected write endpoint is now available.

---

### I-018 — Repository Persistence Implementation and Real Registration E2E

**Status:** Implemented and verified locally.

The repository persistence slice uses a framework-independent `GitHubRepository` dataclass, an application-level `RepositoryRepository` protocol, and explicit MongoDB document mapping. BSON/ObjectId and PyMongo remain infrastructure concerns.

Files:

```text
domain/repository.py
application/repository_repository.py
infrastructure/mongodb/repository_mapper.py
infrastructure/mongodb/repository_repository.py
```

The MongoDB implementation provides `upsert`, `find_by_id`, and `find_by_full_name`. Upserts use the stable GitHub `github_id` as the filter and `find_one_and_update` with `upsert=True` and `ReturnDocument.AFTER`. The internal ID and `created_at` remain stable; `updated_at` is refreshed. Invalid ObjectId strings return no result.

On 2026-11-17 (UTC), two real `POST /repositories` requests for `fastapi/fastapi` returned the same internal ID and `created_at`, while `updated_at` and `github_updated_at` advanced. The stored document was confirmed in MongoDB Compass. This verifies duplicate-safe repository registration in the real local GitHub/MongoDB path, not full PR/issue synchronization.

An initial HTTP 500 disappeared after replacing a non-ASCII API key with an ASCII key. The current implementation uses `secrets.compare_digest` on strings, which requires ASCII-only strings. This is a plausible cause, but no traceback was supplied. Robust handling of invalid/non-ASCII keys and explicit configuration validation were subsequently delivered in I-021; local security verification remains pending. The GitHub token and local API key are separate credentials. Use ASCII-safe randomly generated API keys and keep secrets outside version control.

The original registration response lacked an explicit timezone offset. UTC-aware decoding and serialization were subsequently implemented in I-022 and verified by a live repository list request.

---

### I-019 — Read-only Repository Endpoints

**Status:** Implemented; automated tests passed on 2026-12-06.

```text
GET /repositories/{repository_id}
GET /repositories/by-name/{owner}/{repo}
```

Both endpoints read existing MongoDB data through `RepositoryService` and the existing persistence protocol. Neither requires an API key nor calls GitHub or performs an upsert. Routes return the existing `RepositoryResponse` schema. Missing repositories and invalid internal ObjectId strings produce HTTP 404 through the existing centralized `RepositoryNotFoundError` handler.

The service now exposes `get_by_id` and `get_by_full_name`, raising a domain error when the persistence lookup returns no document. The MongoDB implementation and protocol required no changes for this slice.

Updated files:

```text
src/github_analytics/api/repositories.py
src/github_analytics/application/repository_service.py
tests/api/test_repositories.py
tests/integration/mongodb/test_repository_repository.py
tests/unit/services/test_repository_service.py
```

The full local suite (`uv run pytest`) reported **29 passed in 20.35s**, with no warnings shown. Manual live requests to the two new GET endpoints have not yet been explicitly confirmed.

---

### I-020 — Repository Listing and Bounded Pagination

**Status:** Implemented; live default-page request returned HTTP 200 on 2026-12-06 with one stored repository, total=1, offset=0, limit=20. Full local automated regression subsequently passed on 2026-12-10 (90 tests, then 109 tests).

`GET /repositories` is public and read-only, with `offset=0` (minimum 0), `limit=20` (range 1–100), and a response containing `items`, `total`, `offset`, and `limit`. Reusable `Page[T]` and `PageResponse[T]` separate application and API representations. MongoDB sorts by unique indexed `full_name` ascending and uses skip/limit plus count_documents. No GitHub call is needed.

Pagination is independent of UI: it bounds response size and resource use. It is not strictly necessary for the small repositories collection, but is retained as a simple portfolio example. Do not require pagination or exact totals for every endpoint; evaluate cursor pagination for larger collections and whether raw PR/issue listing is needed at all. Count and page retrieval are separate operations, not a consistent snapshot; large offsets are expensive.

---

### I-021 — API Key and Repository Input Hardening

**Status:** Implemented; full local automated regression passed on 2026-12-10.

Use FastAPI `APIKeyHeader` for the existing X-API-Key contract and OpenAPI security declaration. Missing or invalid supplied keys return 401; missing, empty, non-ASCII or non-visible-ASCII configured keys return 503. Reject non-ASCII supplied keys before constant-time comparison. Read routes stay public. Use shared repository-name parsing at the registration request boundary and GitHub client boundary, rejecting malformed paths, traversal segments, whitespace and URL metacharacters. Invalid POST names return 422. This is a conservative syntax check, not a complete GitHub naming rules implementation. No secrets are included in responses.

---

### I-022 — UTC-aware Timestamp Handling

**Status:** Implemented; live API serialization verified on 2026-12-06. Full local automated regression subsequently passed on 2026-12-10.

Use timezone-aware UTC datetime objects throughout the domain and persistence boundaries. Configure `AsyncMongoClient` in `MongoDatabase` with `tz_aware=True` so BSON dates are decoded as aware datetimes. MongoDB already stores BSON dates in UTC; no migration is required for the existing BSON Date fields.

Add `domain/timestamps.py` with `normalize_utc(value: datetime) -> datetime`. Reject naive datetimes and normalize aware values using `astimezone(UTC)` rather than assuming an unknown timezone. The frozen `GitHubRepository` dataclass normalizes all four optional timestamp fields in `__post_init__`: `github_created_at`, `github_updated_at`, `created_at`, and `updated_at`.

The API serializes UTC timestamps with the ISO 8601 `Z` suffix. MongoDB stores millisecond precision, whereas Python datetime supports microseconds; the round-trip test accounts for this difference. This policy will also be used for future PR/issue timestamps and incremental synchronization checkpoints.

Updated files:

```text
src/github_analytics/domain/timestamps.py
src/github_analytics/domain/repository.py
src/github_analytics/infrastructure/mongodb/client.py
tests/integration/mongodb/conftest.py
tests/integration/mongodb/test_repository_repository.py
tests/unit/test_timestamps.py
tests/unit/test_timestamp_serialization.py
```

The MongoDB integration fixture uses the application `MongoDatabase` configuration. Added tests for normalization, naive datetime rejection, API serialization, and MongoDB round-trip precision. A targeted preparation-environment run reported 24 passing tests; the full MongoDB suite was not run there.

The user confirmed HTTP 200 for `GET /repositories` with `fastapi/fastapi`, unchanged internal ID and audit timestamps, and all four timestamps ending in `Z`. This verifies the default list response and UTC decoding/serialization against existing persisted data, not all pagination boundaries or security failure cases.

---

### I-023 — GitHub REST Link-header Pagination

**Status:** Implemented; full local regression verified (90 tests passed in 23.46s on 2026-12-10).

Use a lazy async generator `iter_pages(path, *, max_pages, params=None, per_page=100)` in the GitHub HTTP client. Follow `response.links["next"]` rather than constructing subsequent page numbers. Yield JSON arrays of objects one page at a time; the consumer can stop early when a checkpoint is reached. Validate page size (1–100) and require a positive explicit page budget. If another page exists after the budget is exhausted and the consumer continues, raise `GitHubApiError` rather than report a complete import. Validate links against the configured scheme, host and port; reject userinfo, fragments, invalid links and cycles. Preserve authentication and API-version headers. Page links are transient execution state, not durable checkpoints.

Refactor repository retrieval and pagination to share `_get()`. Add 14 MockTransport pagination tests; all 19 GitHub client tests passed in the preparation environment and the complete local suite passed. No new dependency or database migration.

---

### I-024 — Bounded HTTP Retry with Exponential Backoff and Jitter

**Status:** Implemented; full local regression verified (109 tests passed in 24.29s on 2026-12-10).

Centralize retries in `_get()` for transient network/timeout/protocol failures and selected HTTP 5xx responses (500, 502, 503, 504). Ordinary permanent HTTP failures are not retried. Server-directed waiting and rate-limit failures are handled separately by I-025. Retry only the failed HTTP request, not the entire pagination sequence. Exhausted transport retries become a controlled `GitHubApiError`.

`github_retry_count` defaults to 4, valid range 0–10 (`GITHUB_RETRY_COUNT`); four retries permit five total attempts. Equal jitter uses `ceiling = min(8.0, 2.0 ** attempt)` and a uniform delay between half the ceiling and the ceiling. Inject the async sleep function for deterministic tests without real waits. Log retry attempt, delay and reason without credentials. Wire settings into the application lifespan. No additional resilience dependency.

19 retry tests added; 38 targeted GitHub tests passed in the preparation environment. The full local suite subsequently passed with 109 tests.

---

### I-025 — GitHub Rate-limit Handling

**Status:** Implemented and verified locally: 120 passed in 25.20s on 2026-12-10; subsequent full regression: 128 passed in 34.02s. 49 targeted GitHub tests were previously reported passing in the preparation environment.

Use `infrastructure/github/rate_limit.py` to classify HTTP 429 and rate-limit-specific 403 responses (remaining quota zero, Retry-After header, secondary-rate-limit or abuse-detection message). Ordinary 403 responses are not retried. Compute server-directed delays using Retry-After seconds or HTTP-date and, when remaining quota is zero, the reset timestamp plus a one-second margin. Use the longer applicable delay; missing primary reset prevents automatic retry. Without usable timing information for secondary limits, use `60 * 2 ** attempt` seconds. Minimum delay is one second.

`github_rate_limit_max_wait_seconds` defaults to 10 seconds, range 0–300 (`GITHUB_RATE_LIMIT_MAX_WAIT_SECONDS`). This is a cumulative rate-limit sleep budget per HTTP request, not a global synchronization timeout. Share the existing retry count with transport/server retries; do not nest retry loops. If the required wait exceeds the remaining budget or no retry remains, raise `GitHubRateLimitError` with `retry_after_seconds` when finite. The FastAPI handler returns HTTP 503 and forwards `Retry-After` when available. Inject clock and sleep for deterministic tests. Log rate-limit retries without secrets.

Known limits: no shared coordination across concurrent synchronization requests; no proactive quota pacing on successful responses; dedicated API tests for 503 Retry-After forwarding with and without the header are implemented and verified (I-026). The 5xx retry path does not automatically retry responses with Retry-After or an exhausted quota. Do not equate the per-request budget with a bound on total sync duration.

---

### I-026 — Sync State Persistence and Atomic Synchronization Guard

**Status:** Implemented and verified locally; 128 tests passed in 34.02s on 2026-12-10 (eight additional test cases over the 120-test baseline).

**Files added:**

```text
src/github_analytics/domain/sync_state.py
src/github_analytics/application/sync_state_repository.py
src/github_analytics/infrastructure/mongodb/sync_state_repository.py
tests/api/test_rate_limit_response.py
tests/integration/mongodb/test_sync_state_repository.py
```

Reuse the existing `sync_states` collection, schema and unique compound index `(repository_id, resource)`. No schema migration or new dependency is required for this slice. Domain identifiers are strings; conversion to BSON ObjectId stays in the MongoDB adapter. `SyncResource` distinguishes `pull_requests` and `issues`; `SyncStatus` defines `running`, `completed` and `failed`. The frozen, slotted `SyncState` dataclass represents the stored state, and `SyncOwnershipError` signals loss of ownership.

The application protocol exposes `get`, `try_start`, `complete` and `fail`. `try_start` uses a single `find_one_and_update` with an upsert and a non-running status filter. The unique compound index prevents concurrent acquisition of the same key; duplicate-key conflicts with an existing state are treated as an unsuccessful acquisition (`None`). Each acquired run receives a fresh UUID hex `run_id`, a UTC start time, a zero processed count and a cleared error. The previous checkpoint and successful completion timestamp are retained; they are null on initial insertion.

Completion and failure updates match the repository ID, resource, running status and run ID. They clear the active run ID and persist the processed count. Completion advances the checkpoint only on success and records `last_completed_at`; a null proposed checkpoint preserves the prior checkpoint. Failure retains the previous successful checkpoint and completion time, and stores the error. Negative processed counts and backward checkpoints are rejected. Timestamp reads are normalized to aware UTC. Stale runs cannot finalize newer state records.

**Checkpoint representation:** nullable BSON Date, not a nested `updated_since` document. Persist the successful resource update-time boundary, not a transient pagination URL. The exact boundary/tie-handling and partial-import strategy remain to be implemented in the ingestion service.

**Concurrency scope:** the implemented guard is per `(repository_id, resource)`, not repository-wide. Integration tests explicitly allow PR and issue state acquisitions for the same repository simultaneously. D-012 requires one synchronization per repository; retain that decision and resolve the additional orchestration-level exclusion (or explicitly revise D-012) before exposing sync endpoints. The run ID guards sync-state updates only; it is not fencing for future PR/issue data writes.

**Tests verified in the full local suite:** six MongoDB integration cases (acquire/complete, failed run preserving checkpoint, eight concurrent acquisitions with one winner, independent repository/resource keys, stale-run rejection, checkpoint regression rejection) and two API cases (HTTP 503 with and without `Retry-After`, using dependency overrides). No real GitHub request is required by these tests.

**Known limitation:** process termination can leave a state permanently `running`. At I-026 no recovery was implemented; I-027 adds explicit offline operator recovery. No lease, heartbeat or timeout-based takeover exists. Do not silently release a potentially active run. Define safe recovery and ownership semantics before enabling synchronization. PR persistence and checkpoint orchestration are now implemented (I-031–I-034); issue ingestion, sync endpoints and end-to-end replay verification remain pending.

---

### I-027 — Explicit Operator Recovery of Interrupted Synchronization

**Status:** Implemented and verified locally: 139 passed in 50.34s on 2026-12-10.

Add `recover_interrupted` to the sync state protocol and MongoDB adapter. Compare-and-set matches repository, resource, running status and expected run ID; transition to failed, clear run ID, record operator recovery error. Preserve checkpoint, previous completion, start time and processed count. No automatic timeout or lease. The CLI `python -m github_analytics.infrastructure.mongodb.recover_sync` requires repository ID, resource, run ID and `--confirm-stopped`. All sync workers must be stopped and prevented from restarting; the flag does not verify liveness. No public recovery endpoint. Run ownership is not fencing for data writes. Eleven new tests verified in full local suite.

---

### I-028 — Repository-wide Atomic Synchronization Guard

**Status:** Implemented; full local regression verified: 153 passed in 46.18s on 2026-12-10 (including I-029). Index installation on the persistent development database is not separately confirmed.

Retain D-012. Add unique partial index `ux_sync_states_running_repository` on `repository_id` with filter `status: running`. Keep the compound unique index and independent resource checkpoints. Acquire via existing atomic upsert; recognize duplicate-key conflicts on the two known indexes only. Completion, failure and explicit recovery release exclusion via status transition. Different repositories may run concurrently. This guards active resource imports, not a future multi-resource orchestration spanning gaps between imports; if such an endpoint requires continuous ownership, implement an outer guard before exposing it.

Stop application/workers and rerun `uv run python -m github_analytics.infrastructure.mongodb.init_db` to create the new index. Existing conflicting running documents must be recovered offline before index creation; never silently clear them. Update schema and integration tests, including competing resources and recovery releasing exclusion. The intermediate 141-test suite was not separately reported; subsequent 153-test regression passed.

---

### I-029 — Incremental Synchronization Checkpoint Strategy

**Status:** Implemented as an independent application helper; 12 targeted unit tests reported passing. Full local regression verified: 153 passed in 46.18s on 2026-12-10. PR service integration is implemented and tested (I-033/I-034); real initial and incremental PR ingestion reported successful in I-036.

Add `application/checkpoint.py` (`IncrementalCheckpoint`, `SyncBudgetExceededError`) and `tests/unit/test_checkpoint.py`. No new dependencies, schema or index changes. Retain D-013 and independent nullable UTC update-time checkpoints per resource.

- Scan in descending `updated_at` order; reject an observed increase. Include records equal to the previous checkpoint and stop only at a strictly older timestamp. With no checkpoint, scan until normal exhaustion.
- `consider()` stages a record; `acknowledge()` counts it and updates the candidate high-water mark only after successful durable persistence of the complete aggregate (including child data). Never acknowledge a failed write.
- `finish_exhausted()` is called only after normal source exhaustion, not after a pagination failure or a truncated scan. `completed_checkpoint()` rejects unfinished, failed or pending-write scans. A successful empty scan preserves the previous checkpoint (including `None`). The candidate is never older than the previous checkpoint.
- `issue_since()` returns no filter for initial import, otherwise the previous checkpoint minus one second, serialized in UTC at second precision. The issue client must explicitly request descending update order and exclude pull request entries from issue persistence; these integrations are not implemented yet.
- The positive `max_records` budget applies to acknowledged records; encountering another eligible record after the budget raises `SyncBudgetExceededError`. Reaching an older boundary or normal exhaustion exactly at the budget is allowed. Do not advance the durable checkpoint on a budget or pagination error. The sync service must call the failure transition and preserve the previous checkpoint; acknowledged writes may remain and must be replay-safe.

**Known limitations / open work:** An initial repository larger than the configured budget (initial target approximately 500 records per resource) cannot finish under a fixed budget; repeated attempts alone do not backfill older records. Choose an explicit historical backfill or time-window strategy before claiming complete coverage of large repositories. GitHub REST pagination is not a stable snapshot; concurrent updates can shift records across pages and descending-order validation cannot detect every omission. Equal-timestamp replay is not a complete guarantee against such omissions. Investigate overlap/reconciliation when implementing ingestion. I-033/I-034 wire the helper to retrieval, bulk persistence and sync state completion; no real end-to-end checkpoint advancement is verified. For bulk writes, acknowledge only confirmed durable aggregate writes and do not publish a checkpoint after partial failure.

---

### I-030 — Pull Request Domain Model with Embedded Commits and Reviews

**Status:** Implemented; 16 targeted unit tests reported passing in 0.06s. Full local regression verified: 169 passed in 46.29s. The preceding I-028/I-029 baseline is confirmed at 153 passed.

**Files added:**

```text
src/github_analytics/domain/pull_request.py
tests/unit/test_pull_request.py
```

Implement the PR aggregate in accordance with D-007 and D-008, without dependencies on PyMongo, BSON, HTTPX or FastAPI. No new dependency, index or schema migration is introduced by this domain-only slice.

- `PullRequest` contains `id: str | None`, `repository_id: str`, GitHub numeric ID, PR number, title, author, state, draft flag, creation/update timestamps, nullable closure/merge timestamps, nullable additions/deletions/changed_files and base branch, plus embedded commits and reviews.
- `GitHubUser` has nullable GitHub ID and login. `CommitAuthor` additionally has a nullable name, supporting commits without a linked GitHub account. No email is stored.
- `PullRequestCommit` contains SHA, `CommitAuthor` and `committed_at`. `PullRequestReview` contains numeric GitHub ID, `GitHubUser` reviewer, string state and nullable `submitted_at`.
- `PullRequestState` is a `StrEnum` with `open` and `closed`. `is_merged` is derived from the presence of `merged_at`; do not store a redundant merged status. Review state remains a string for forward compatibility.
- All five dataclasses (`GitHubUser`, `CommitAuthor`, `PullRequestCommit`, `PullRequestReview`, `PullRequest`) are frozen and slotted. Child sequences are copied into tuples in `PullRequest.__post_init__` to prevent retained mutable lists.
- All non-null timestamps are normalized using the existing `normalize_utc()` helper; naive timestamps are rejected. Zero size metrics remain distinct from unknown (`None`); negative size metrics are rejected.

The model supplies the data required for PR lead time, time to first review, PR size statistics, PR size versus review time, contributor activity and the PR component of repository activity trends. Actual analytics calculations remain pending.

**Verification:** Tests cover defaults, derived merge state, timestamp normalization/rejection, embedded commit/review data, nullable identities and review submission times, immutability and size metric validation. Full local tests passed; Ruff and mypy results remain unreported. The domain model does not itself enforce every possible cross-field state invariant; aggregate persistence integration tests passed in I-031.

**Historical next step (completed in I-031; later wiring in I-033/I-034):** Define the application persistence protocol, map string IDs to BSON ObjectId and tuples to embedded arrays, and implement bounded idempotent `bulk_write()` with `UpdateOne(..., upsert=True)` using the existing unique `(repository_id, number)` index. Preserve complete embedded aggregates and ensure partial write failures cannot advance the checkpoint. Explicitly define acknowledgement semantics for bulk writes; the current checkpoint helper stages one record at a time. Test mapping, replay, identity preservation, nullable fields, UTC round trips and failure paths before adding GitHub PR/review/commit retrieval and orchestration. Keep existing bounded initial-import and mutable pagination limitations open.

---

### I-031 — Pull Request Persistence and Bounded Bulk Upsert

**Status:** Implemented and verified by full local regression: 177 passed in 59.27s, including eight new MongoDB integration tests.

**Files added:**

```text
src/github_analytics/application/pull_request_repository.py
src/github_analytics/infrastructure/mongodb/pull_request_mapper.py
src/github_analytics/infrastructure/mongodb/pull_request_repository.py
tests/integration/mongodb/test_pull_request_repository.py
```

- Define `PullRequestRepository` protocol with `bulk_upsert(Sequence[PullRequest]) -> BulkUpsertResult` and `find_by_number(repository_id, number) -> PullRequest | None`.
- Keep BSON and PyMongo in infrastructure. Explicit mapping converts repository IDs to `ObjectId`, stored IDs back to strings, and embedded commit/review tuples to BSON arrays and back. Nullable values and UTC timestamps are preserved subject to BSON millisecond precision. No domain ID is written into `$set`.
- Use existing unique `(repository_id, number)` identity with `UpdateOne(..., upsert=True)` and collection-level `bulk_write(..., ordered=False)`. Replace complete embedded commit/review snapshots using `$set`; do not append stale children. This requires complete upstream snapshots before persistence.
- Limit batches to 100 PRs. Reject duplicate identities within one batch and oversized batches before writing; empty batches return zero counts. Invalid repository IDs in lookup return `None`.
- Use explicit `WriteConcern(w="majority", j=True)`. Check acknowledgement and verify that the processed count equals the batch size before returning success.
- `BulkUpsertResult` is frozen/slotted and records matched, modified and upserted counts; `processed_count = matched_count + upserted_count`, including unchanged matched documents.
- Unordered bulk writes are not transactions. Partial failures propagate rather than returning a successful result. Already persisted documents remain; replay is safe for complete snapshots under the synchronization guard. The checkpoint must not advance after partial failure, and no checkpoint acknowledgement is performed inside this persistence layer.
- No new dependency, index or schema migration is introduced by this patch.

**Verification:** Eight integration tests cover round-trip mapping, repeat upsert and identity preservation, replacement of embedded snapshots, repository-scoped identity, empty batches, duplicate and oversized batch rejection, and partial write failure/replay. All four Python files parse successfully; runtime integration tests passed in the 177-test suite. Ruff/mypy results remain unconfirmed.

**Historical next step (implemented in I-032–I-034; real E2E subsequently exercised in I-036):** Implement GitHub PR detail, review and commit retrieval with complete snapshot guarantees (including upstream pagination and response limits). Then implement batch-aware checkpoint acknowledgement and orchestration. The existing single-record checkpoint helper is unchanged. Preserve checkpoint on any failed or incomplete batch/scan. Resolve bounded historical import and mutable pagination limitations before claiming full coverage. Installation of I-028 on the persistent development database remains separately unconfirmed.

---

### I-032 — GitHub Pull Request, Review and Commit Retrieval

**Status:** Implemented and verified by full local regression: 187 passed in 69.87s on 2026-12-12. Ten new HTTP mock tests; 59 targeted GitHub tests reported passing.

**Files:** `application/github_pull_request_client.py`, `infrastructure/github/client.py`, `infrastructure/github/pull_request_mapper.py`, `tests/github/test_github_pull_requests.py` (paths relative to source package or project root as applicable).

- Define `GitHubPullRequestClient` protocol and immutable `PullRequestSummary(number, updated_at)`. List summaries lazily via `iter_pull_request_pages(full_name, max_pages=...)`, using `state=all`, `sort=updated`, `direction=desc`.
- Fetch full aggregate only for selected PRs using `get_pull_request(full_name, repository_id, number, max_pages=10)`. Retrieve detail, paginated commits and paginated reviews via existing HTTP client, sharing connection pool, authentication, API version, retries and rate-limit handling.
- Require detail number to match request and a nonnegative integer commit count. Reject commit count over 250 (upstream endpoint limit) and mismatches between expected and returned commit counts. Reject duplicate commit SHA and review ID. Propagate pagination and HTTP failures rather than persisting incomplete aggregates.
- Explicit mapper normalizes timestamps, maps nullable user identities, commit author name and committer date, base branch and nullable size metrics according to existing domain model. No commit email stored. Mapping errors covered by the mapper are translated to `GitHubApiError(502, ...)`.
- No new dependencies, configuration or database migration. Mocked tests cover retrieval, pagination, mapping and snapshot failure cases; real retrieval remains unverified.

**Limitations:** Separate REST calls are not a transactional snapshot; same-count commit changes and incomplete review sets may escape detection. A PR exceeding the commit cap blocks completion under current policy. Mapping is not exhaustive JSON schema validation.

---

### I-033 — Batch-aware Checkpoint Acknowledgement

**Status:** Implemented and verified by full local regression: 197 passed in 57.75s on 2026-12-12. Ten additional checkpoint tests; 22 targeted checkpoint tests reported passing.

**Files modified:** `application/checkpoint.py`, `tests/unit/test_checkpoint.py`.

- `consider_batch(Sequence[datetime]) -> int` stages the eligible prefix in descending UTC order, including equal-checkpoint timestamps. It checks the record budget without incrementing acknowledged counts. Ordering/budget failure invalidates the scan.
- `acknowledge_batch(processed_count)` requires an exact match to the pending batch size; mismatch invalidates the scan. On success, update the candidate maximum timestamp and processed count, then clear pending records.
- `abort()` invalidates the scan. `completed_checkpoint()` rejects unfinished, failed or pending-write scans. Normal source exhaustion or an explicit older boundary is required. Existing single-record methods remain available and delegate to batch logic.
- The service must acknowledge only successful durable bulk writes for the exact staged records. Count equality alone does not establish identity. Partial writes remain replayable; do not advance the checkpoint on failure.
- No new dependencies, configuration or migration. Real checkpoint persistence is not verified by these unit tests.

---

### I-034 — Pull Request Synchronization Service

**Status:** Implemented and verified by full local regression: 209 passed in 68.58s on 2026-12-12. Twelve additional service unit tests; 34 targeted checkpoint/service tests reported passing.

**Files added:** `application/pull_request_sync_service.py`, `tests/unit/services/test_pull_request_sync_service.py`.

- `PullRequestSyncService` depends on `RepositoryRepository`, `GitHubPullRequestClient`, `PullRequestRepository` and `SyncStateRepository` protocols only. `synchronize(repository_id) -> SyncState` looks up the registered repository and acquires the PR resource state under the repository-wide guard. Missing repository raises `RepositoryNotFoundError`; failed acquisition raises `SyncAlreadyRunningError`.
- Positive constructor budgets default to `max_records=500`, `max_pages=6`, `detail_max_pages=10`. Configuration and HTTP dependency wiring were subsequently implemented in I-035. The extra listing page permits checking whether the record budget actually covers the boundary.
- Initialize tracker from acquired checkpoint; scan summaries lazily, stage eligible prefix, fetch full aggregates sequentially, reject repeated selected PR numbers, and check repository ID, number and updated timestamp against the summary (`PullRequestSnapshotChangedError`). Bulk upsert the exact selected batch, acknowledge returned processed count, stop at older boundary or normal exhaustion. Call `complete()` only after obtaining a valid completed checkpoint.
- On processing exception or async cancellation, abort tracker and attempt `fail()` with acknowledged count and exception type only, avoiding raw upstream error text. If failure-state persistence fails, log it and re-raise the original error. Completion is outside this failure handler: ambiguous completion acknowledgement must not trigger an automatic FAILED update; inspect persisted state and use offline recovery if needed.
- Unit tests cover success/boundary, empty scan, missing repository, acquisition conflict, bulk failure, count mismatch, changed snapshot, budget exhaustion, duplicate selected PRs, ambiguous completion, cancellation and failure-state persistence failure. No real GitHub or MongoDB calls in these service tests.

**Limitations:** Cancellation cleanup is best effort; crash/ambiguous state may require operator recovery. Mutable GitHub pagination can silently omit records despite validation. Fixed-budget historical import remains unresolved for large repositories. API endpoint and real PR imports were subsequently exercised in I-035/I-036. Ruff/mypy results remain unconfirmed. Compass shows three sync_states indexes and the user reported initialization OK; the exact named partial unique index definition was not independently inspected. The service itself does not provide a global request/time budget across all detail requests.

---

### I-035 — Protected Pull Request Synchronization API

**Status:** Implemented; full local regression verified: 227 passed in 68.40s on 2026-12-12 (18 additional tests).

**Files:** `api/synchronization.py` and `tests/api/test_pull_request_sync.py` added; `api/dependencies.py`, `api/router.py`, `api/schemas.py`, `api/exception_handlers.py`, `config/settings.py`, `.env.example` updated.

- `POST /repositories/{repository_id}/sync/pull-requests` is protected by the existing `X-API-Key` dependency; no request body. Synchronous request returns HTTP 200 and `SyncStateResponse` mapped from the domain object.
- `get_pull_request_sync_service()` wires the existing MongoDB and GitHub clients to the repository, PR persistence and sync state abstractions. No new connection pools or lifecycle changes.
- Resource-specific API keeps PR and future issue operations distinct while the repository-wide guard excludes concurrent runs. A combined sync endpoint is deferred.
- Central HTTP error mapping: authentication 401 (unconfigured 503), missing repository 404, already running/changed snapshot/record budget exceeded/lost ownership 409, GitHub API failure 502, rate limit 503 with existing Retry-After forwarding. Unexpected failures are not swallowed.
- Settings: `pr_sync_max_records=500` (1–5000), `pr_sync_max_pages=6` (1–51), `pr_sync_detail_max_pages=10` (1–20). Server configuration, not caller-controlled request parameters; `.env.example` documents defaults but is not loaded. `.env` overrides are optional.
- API tests cover response mapping, authentication, exception mapping, Retry-After, OpenAPI security and settings validation. No new dependency or migration.

### I-036 — Real Pull Request Synchronization and Incremental E2E Verification

**Status:** Real initial and repeat incremental HTTP operations completed successfully on 2026-12-12; persisted initial sync state inspected. Final PR document count after replay and exact persistent index definition remain to be verified separately.

Test repository: `fastapi/fastapi-cli` (the repository selected in the preceding E2E instructions); internal ID `6b1dcbd9993d58f43551c3a7`. The supplied results identify the internal ID, not the repository full name independently.

| Field | Initial sync | Incremental sync |
|---|---|---|
| Started (UTC) | 2026-12-12T22:35:23.413Z | 2026-12-12T22:54:28.744Z |
| Completed (UTC) | 2026-12-12T22:45:41.889Z | 2026-12-12T22:54:31.133Z |
| Duration | 618.476s | 2.389s |
| Processed count | 491 | 1 |
| Checkpoint (UTC) | 2026-12-10T00:28:23Z | unchanged |
| Status | completed | completed |
| Run ID / last error | null / null | null / null |

- Initial MongoDB sync state document inspected: `_id` `6b1dcc2b993d58f43551c3d8`; `repository_id` BSON ObjectId; checkpoint and timestamps BSON Dates; status, count and ownership fields match response.
- The second run was approximately 259 times faster. One processed record with unchanged checkpoint is consistent with intentional inclusive boundary replay; the identity of that record was not inspected. Processed count is not modified count.
- User resolved an initial localhost MongoDB connection timeout. Compass initially displayed one document but an empty Documents view; the user subsequently retrieved the persisted document. Root cause of the display inconsistency is not established.
- Verify `pull_requests.countDocuments({repository_id: ObjectId("6b1dcbd9993d58f43551c3a7")})` equals 491 after replay before claiming live duplicate-count verification. Automated bulk upsert idempotency is already verified. Exact persistent `ux_sync_states_running_repository` partial unique index definition remains to be inspected.
- The measured initial import took over ten minutes. Keep synchronous MVP for now (D-012); before cloud deployment evaluate request/client/proxy timeouts, global request/time budgets, and whether a durable asynchronous job/worker model is necessary. No change to D-012 or D-025 yet. Historical backfill, mutable pagination omissions and PRs over the commit retrieval limit remain open.

---

## 7. Open Design Questions

Each question should remain here until resolved.

When a decision is made:

1. Replace `OPEN` with `DECIDED`.
2. Write the answer directly under the question.
3. Add the resulting decision to **Confirmed Decisions** if it has architectural significance.
4. Update the roadmap when necessary.

---

### Q-001 — Which analytics questions should the MVP answer?

**Status:** DECIDED

The MVP will implement the following seven analytics areas:

1. **Pull request lead time**  
   Time from pull request creation to merge.

2. **Time to first review**  
   Time from pull request creation to the first submitted review.

3. **Pull request size statistics**  
   Analysis based on changed files, additions, and deletions.

4. **Pull request size vs. review time**  
   Analyze whether larger pull requests tend to take longer to review.

5. **Contributor activity**  
   Activity based on commits, pull requests, and reviews.

6. **Issue resolution time**  
   Time from issue creation to closure.

7. **Repository activity trends over time**  
   Weekly/monthly trends for pull requests and issues.

**Decision:** These seven metrics are sufficient for the MVP.

**Rationale:**  
The goal is not to maximize the number of metrics, but to demonstrate different backend and MongoDB concerns: temporal analysis, aggregation, document relationships, trend analysis, indexing, and non-trivial query pipelines.

Potential future analytics such as backlog evolution, merge-rate dashboards, release analytics, bus-factor-like indicators, and advanced contributor concentration are deferred until after the MVP.

---

### Q-002 — Which GitHub entities should be stored?

**Status:** DECIDED

The MVP will persist the following top-level collections:

- `repositories`
- `pull_requests`
- `issues`
- `sync_states`

The following data will be embedded inside pull request documents:

- `reviews[]`
- `commits[]`

The following will **not** be stored as separate collections in the MVP:

- Users / contributors
- Labels
- Releases
- Branches
- Review comments
- Changed-file details
- Commits

Small user identity snapshots will be embedded where needed, for example:

```json
{
  "github_id": 12345,
  "login": "developer1"
}
```

**Commit modeling decision:**

Pull-request commits are treated as part of the pull request aggregate and are embedded in `pull_requests.commits[]`.

A separate repository-level `commits` collection will not be created for the MVP.

**Rationale:**

For the selected analytics use cases, commits are primarily useful in the context of a pull request. Embedding them allows direct analysis of:

- commits per pull request,
- average commits per pull request,
- commit-count distribution,
- pull request size vs. commit count,
- commit count vs. review time.

This keeps the MongoDB model aligned with the actual analytical aggregate instead of reproducing the GitHub API resource model.

Repository-level commit activity is therefore removed from the MVP analytics scope.

**Decision:** Store repository, pull request, issue, and sync-state documents as top-level collections. Embed reviews and commits in pull requests. Do not create a separate commits collection.

---

### Q-003 — What should the MongoDB document model look like?

**Status:** DECIDED

The MVP uses four top-level collections:

- `repositories`
- `pull_requests`
- `issues`
- `sync_states`

Pull request reviews and commits are embedded in pull request documents.

Derived analytics values are calculated at query time rather than persisted unless later performance measurements justify denormalization.

---

#### `repositories`

Example:

```json
{
  "_id": "ObjectId",
  "github_id": 123456,
  "owner": "spring-projects",
  "name": "spring-boot",
  "full_name": "spring-projects/spring-boot",
  "default_branch": "main",
  "html_url": "https://github.com/spring-projects/spring-boot",
  "github_created_at": "datetime",
  "github_updated_at": "datetime",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

Indexes:

```javascript
{ github_id: 1 } // unique
{ full_name: 1 } // unique
```

`full_name` is retained as a natural repository identifier for API use and human readability.

---

#### `pull_requests`

Example:

```json
{
  "_id": "ObjectId",
  "repository_id": "ObjectId",
  "github_id": 1234567,
  "number": 19234,
  "title": "Fix transaction handling",
  "author": {
    "github_id": 1234,
    "login": "developer1"
  },
  "state": "closed",
  "draft": false,
  "created_at": "datetime",
  "updated_at": "datetime",
  "closed_at": "datetime|null",
  "merged_at": "datetime|null",
  "additions": 130,
  "deletions": 42,
  "changed_files": 8,
  "base_branch": "main",
  "commits": [
    {
      "sha": "abc123",
      "author": {
        "github_id": 1234,
        "login": "developer1",
        "name": "Developer Name"
      },
      "committed_at": "datetime"
    }
  ],
  "reviews": [
    {
      "github_id": 98765,
      "reviewer": {
        "github_id": 5678,
        "login": "reviewer1"
      },
      "state": "APPROVED",
      "submitted_at": "datetime"
    }
  ]
}
```

Recommended indexes:

```javascript
{ repository_id: 1, number: 1 } // unique
{ repository_id: 1, created_at: 1 }
{ repository_id: 1, merged_at: 1 }
{ repository_id: 1, "author.github_id": 1 }
```

Additional indexes on embedded review or commit fields should only be added after measuring real query patterns.

---

#### Embedded `reviews[]`

Store only data required for analytics:

```json
{
  "github_id": 98765,
  "reviewer": {
    "github_id": 5678,
    "login": "reviewer1"
  },
  "state": "APPROVED",
  "submitted_at": "datetime"
}
```

Do not persist review bodies, URLs, permissions, avatar URLs, or unrelated GitHub payload fields in the MVP.

Reviews are embedded because their lifecycle and analytics usage are tightly coupled to their pull request.

---

#### Embedded `commits[]`

Example:

```json
{
  "sha": "abcdef123",
  "author": {
    "github_id": 1234,
    "login": "developer1",
    "name": "Developer Name"
  },
  "committed_at": "datetime"
}
```

`github_id` and `login` may be `null` because not every Git commit author can be mapped to a GitHub account.

Email addresses are intentionally not persisted because they are not required by the MVP analytics.

Commits are embedded because the selected use cases analyze commits mainly in the context of a pull request.

---

#### `issues`

Example:

```json
{
  "_id": "ObjectId",
  "repository_id": "ObjectId",
  "github_id": 827364,
  "number": 4382,
  "title": "Application fails during startup",
  "author": {
    "github_id": 12345,
    "login": "developer2"
  },
  "state": "closed",
  "created_at": "datetime",
  "updated_at": "datetime",
  "closed_at": "datetime|null"
}
```

Recommended indexes:

```javascript
{ repository_id: 1, number: 1 } // unique
{ repository_id: 1, created_at: 1 }
{ repository_id: 1, closed_at: 1 }
{ repository_id: 1, "author.github_id": 1 }
```

The MVP intentionally does not persist:

- body
- comments
- labels
- assignees
- milestone
- reactions

These fields are not required by the selected analytics.

---

#### `sync_states`

Synchronization state is stored per repository and resource type.

Example:

```json
{
  "_id": "ObjectId",
  "repository_id": "ObjectId",
  "resource": "pull_requests",
  "status": "completed",
  "last_started_at": "datetime",
  "last_completed_at": "datetime",
  "checkpoint": "datetime",
  "run_id": null,
  "processed_count": 487,
  "last_error": null
}
```

Recommended unique index:

```javascript
{ repository_id: 1, resource: 1 }
```

This allows pull request and issue synchronization state to be maintained independently. The checkpoint is a nullable BSON Date and `run_id` is an optional active-run identifier (null for completed/failed runs). See I-026 for the implemented resource-level guard and the outstanding repository-wide exclusion and recovery requirements.

---

#### Derived values

The MVP will calculate derived analytics values instead of persisting them.

Examples:

- pull request lead time
- time to first review
- review duration
- commit count
- issue resolution time

For example, commit count can be calculated using:

```javascript
{ $size: "$commits" }
```

Denormalized derived fields may be added later only if profiling shows a measurable performance benefit.

---

#### Multikey index constraint

Both `commits[]` and `reviews[]` are arrays.

MongoDB compound multikey indexes cannot index multiple independent array fields from the same document in a single compound index.

Therefore, the design must avoid indexes such as:

```javascript
{
  "commits.author.github_id": 1,
  "reviews.reviewer.github_id": 1
}
```

This is an accepted trade-off of embedding both collections inside the pull request aggregate.

---

#### Logical document model

```text
repositories
    |
    +-------------------+
    |                   |
    v                   v
pull_requests         issues
    |
    +-- commits[]
    |
    +-- reviews[]

repositories
    |
    v
sync_states
```

**Decision:** Use document-oriented aggregates centered on pull requests rather than reproducing the GitHub API resource model or a normalized SQL-style schema.

---

### Q-004 — Which MongoDB features should the project intentionally demonstrate?

**Status:** DECIDED

The MVP will intentionally demonstrate the following MongoDB capabilities because they directly support the selected use cases.

#### Core analytics features

- Aggregation pipelines
- `$match`
- `$project`
- `$group`
- `$unwind`
- MongoDB date operators
- `$facet`

These form the primary analytics mechanism of the application.

#### Indexing and performance

- Compound indexes
- Multikey indexes where justified by real query patterns
- `explain()` and query-plan analysis

Indexes should be designed around repository-scoped access patterns and validated through actual query plans rather than added speculatively.

#### Data ingestion and synchronization

- Bulk writes
- Upserts

These are required for efficient, idempotent GitHub data synchronization.

#### Data integrity

- MongoDB schema validation

MongoDB's flexible document model will be used intentionally, while schema validation protects required structure and data quality.

#### Explicitly deferred for the MVP

The following MongoDB features are not part of the MVP unless a concrete requirement appears later:

- `$lookup`
- Change streams
- TTL indexes
- Text search
- Time-series collections
- Window functions

Window functions may become useful later for rolling averages, smoothing, or more advanced trend analytics.

`$lookup` is intentionally not required in the MVP because pull request reviews and commits are embedded in the pull request aggregate.

#### Feature-to-use-case mapping

| Use case | MongoDB capability |
|---|---|
| Pull request lead time | `$match`, `$project`, date operators |
| Time to first review | `$unwind`, `$group`, date operators |
| Pull request size statistics | `$group`, `$avg`, `$min`, `$max` |
| Pull request size vs. review time | `$project`, `$unwind`, aggregation pipeline |
| Contributor activity | `$unwind`, `$group` |
| Issue resolution time | Date operators, `$group` |
| Repository activity trends | Date grouping |
| Repository overview endpoint | `$facet` |
| Import / synchronization | Bulk writes, upserts |
| Query performance | Compound/multikey indexes, `explain()` |
| Data integrity | Schema validation |

**Decision:** Use aggregation pipelines as the main analytics mechanism, supported by compound and selective multikey indexes, bulk upserts, schema validation, and query-plan analysis. Use `$facet` and `$unwind` where naturally required. Defer advanced MongoDB features that do not yet solve a concrete project requirement.

---

### Q-005 — Which Python web framework should be used?

**Status:** DECIDED

**Decision:** Use FastAPI as the HTTP API framework.

**Rationale:**

FastAPI fits the project because it provides:

- strong integration with Python type hints,
- native asynchronous request handling,
- automatic OpenAPI documentation,
- lightweight API-centric architecture,
- good testability,
- minimal framework overhead compared with a full-stack framework.

FastAPI will be limited to the API / transport layer.

Business logic, synchronization, persistence, and analytics logic must remain independent from FastAPI.

Target layering:

```text
FastAPI
   |
   v
Application / Service layer
   |
   +---------> GitHub client
   |
   +---------> Repository layer
   |                |
   |                v
   |             MongoDB
   |
   +---------> Analytics layer
```

This keeps the framework replaceable and prevents HTTP concerns from leaking into domain or persistence logic.

---

### Q-006 — Which MongoDB Python driver / abstraction layer should be used?

**Status:** DECIDED

**Decision:** Use the official PyMongo driver directly instead of an ODM.

Prefer the asynchronous PyMongo API so MongoDB access integrates naturally with FastAPI and other async I/O.

**Rationale:**

MongoDB itself is a core technology being demonstrated by this project. Using PyMongo directly keeps the following concepts explicit and visible:

- collections,
- document shapes,
- indexes,
- aggregation pipelines,
- bulk writes,
- upserts,
- schema validation,
- query-plan analysis with `explain()`.

An ODM such as Beanie, ODMantic, or MongoEngine would hide part of the MongoDB-specific design that the project is intended to demonstrate.

Persistence details must still be isolated behind a repository/data-access layer so application services do not depend directly on PyMongo.

Target dependency direction:

```text
FastAPI
  |
Service layer
  |
Repository layer
  |
PyMongo
  |
MongoDB
```

An ODM should only be introduced later if a concrete maintainability problem justifies it.

---

### Q-007 — Sync architecture: synchronous request, background job, or both?

**Status:** DECIDED

**Decision:** The MVP will execute repository synchronization synchronously within the API request.

Example flow:

```text
POST /repositories/{id}/sync
        |
        v
RepositorySyncService
        |
        +--> GitHub API
        |
        +--> MongoDB bulk upserts
        |
        v
HTTP response with sync summary
```

**Constraints:**

- Synchronization volume must be deliberately bounded.
- Import limits must be configurable.
- A repository must not have multiple concurrent synchronization processes.
- The synchronization service must be independent from FastAPI.
- The implementation must remain easy to move to a background worker later.

Initial working limits are approximately:

- up to 500 pull requests,
- up to 500 issues,
- associated reviews and commits required by those pull requests.

Exact limits may be adjusted after measuring GitHub API behavior and request duration.

**Rationale:**

A synchronous request keeps the MVP architecture simple and avoids introducing queues, workers, schedulers, and job orchestration before they solve a real problem.

At the same time, synchronization logic remains in an application service rather than the endpoint itself so it can later be invoked by a background worker without redesigning the core logic.

---

### Q-008 — How should incremental synchronization work?

**Status:** DECIDED

**Decision:** Incremental synchronization will use resource-specific checkpoints stored in `sync_states`.

Pull requests and issues will have independent synchronization state.

#### Issues

Use the GitHub REST API `since` filtering semantics based on resource update timestamps.

The persisted checkpoint stores the latest successfully completed `updated_at` boundary.

#### Pull requests

The pull request API does not provide the same direct `since` filtering model.

Pull requests will therefore be requested ordered by update time, newest first, and pagination will continue until the previously completed `updated_at` checkpoint is reached.

#### Pagination

Follow GitHub pagination links returned by the API.

Pagination position itself is temporary execution state and is **not** persisted as the long-term checkpoint.

The durable checkpoint is based on resource update time.

#### Writes

All persistence during synchronization must be idempotent.

Use upserts based on repository-scoped GitHub identifiers so that replaying already processed items is safe.

#### Checkpoint advancement

A resource checkpoint is advanced only after the complete synchronization of that resource succeeds.

If a synchronization fails:

- the previous successful checkpoint remains active,
- the next run may reprocess already seen records,
- idempotent upserts prevent duplicates.

#### Pull request child data

When a pull request is detected as new or updated, its embedded:

- `reviews[]`
- `commits[]`

are fetched again and rebuilt from the source data.

This keeps the pull request aggregate internally consistent.

#### Restartability

The synchronization design intentionally prefers safe replay over fragile page-level resume state.

**Decision summary:** Persist resource-level `updated_at` checkpoints, use idempotent upserts, advance checkpoints only after full resource success, and allow safe replay after interruption.

---

### Q-009 — How should GitHub API rate limiting be handled?

**Status:** DECIDED

**Decision:** Use authenticated GitHub REST API requests and apply bounded retry/backoff behavior.

#### Authentication

Even for public repositories, GitHub API access should be authenticated through a configured token.

#### Rate-limit monitoring

Inspect relevant GitHub rate-limit headers on responses, including:

- `x-ratelimit-remaining`
- `x-ratelimit-reset`
- `retry-after` when present

#### Request concurrency

The MVP will execute GitHub API requests serially.

Parallel request fan-out is intentionally deferred to reduce complexity and lower the risk of secondary rate limiting.

#### Retry strategy

For transient network failures and retryable server errors:

- use bounded exponential backoff,
- use a finite retry budget,
- fail the synchronization cleanly after retries are exhausted.

Example progression:

```text
1s -> 2s -> 4s -> ...
```

The exact values remain implementation details and should be configurable where useful.

#### Rate-limit handling

- If `Retry-After` is provided, respect it.
- If the primary rate limit is exhausted, wait until the reset boundary rather than blindly retrying.
- Secondary-rate-limit responses use a bounded backoff strategy.
- Never retry indefinitely.

#### Conditional requests

Use conditional requests such as `ETag` / `If-None-Match` where they provide measurable value and simplify repeated reads.

They are an optimization, not a mandatory requirement for every endpoint.

**Decision summary:** Authenticated requests, serial execution, explicit rate-limit awareness, bounded exponential backoff, finite retries, and conditional requests where useful.

---

### Q-010 — GitHub REST API or GraphQL API?

**Status:** DECIDED

**Decision:** Use the GitHub REST API for the MVP.

**Rationale:**

REST is preferred initially because it:

- keeps the first synchronization implementation simpler,
- maps clearly to the selected entities,
- is easier to debug,
- fits the existing pagination, checkpoint, retry, and rate-limit strategy,
- reduces implementation risk while Python and MongoDB remain the main learning/demo focus.

GraphQL is explicitly deferred rather than rejected.

A later phase may reimplement or supplement one import/analytics path with GitHub GraphQL and compare:

- number of requests,
- payload size,
- pagination complexity,
- rate-limit behavior,
- implementation complexity,
- maintainability.

This comparison may become a useful portfolio extension because it demonstrates architectural trade-off analysis rather than simply adding another technology.

**Decision summary:** REST for the MVP; GraphQL reserved for a later comparison/optimization exercise.

---

### Q-011 — Authentication model for the application API

**Status:** DECIDED

**Decision:** The MVP will not implement user accounts, JWT-based authentication, or a full authorization subsystem.

#### Local development

Local development and automated tests may run without application-level authentication.

#### Public deployment

If the application is deployed publicly:

- write and synchronization endpoints must be protected with a simple API key,
- read-only analytics endpoints may remain public,
- the API key is supplied through configuration and never committed to version control.

Examples of protected endpoints:

```text
POST /repositories
POST /repositories/{id}/sync
```

Examples of potentially public endpoints:

```text
GET /repositories
GET /repositories/{id}
GET /repositories/{id}/analytics/...
```

**Rationale:**

Full user authentication would add substantial implementation scope without contributing meaningfully to the project's primary goals of demonstrating Python, MongoDB, backend architecture, synchronization, and analytics.

**Decision summary:** No user/JWT authentication in the MVP. Use optional API-key protection for write/sync endpoints in public deployments.

---

### Q-012 — Configuration and secrets

**Status:** DECIDED

**Decision:** Use `pydantic-settings` as the centralized, typed configuration layer.

Configuration is provided through environment variables. Local development may use a `.env` file. The repository will contain a `.env.example` file documenting supported configuration values without secrets.

Example settings:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    mongodb_uri: str
    mongodb_database: str = "github_analytics"
    github_token: str
    api_key: str | None = None
    max_pull_requests: int = 500
    max_issues: int = 500
    github_retry_count: int = 4
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )
```

Expected local configuration:

```text
MONGODB_URI=mongodb://localhost:27017
MONGODB_DATABASE=github_analytics
GITHUB_TOKEN=
API_KEY=
MAX_PULL_REQUESTS=500
MAX_ISSUES=500
GITHUB_RETRY_COUNT=4
LOG_LEVEL=INFO
```

#### Secrets

Treat the following as secrets:

- `GITHUB_TOKEN`
- `API_KEY`
- credential-bearing `MONGODB_URI`

These values must never be committed to version control.

#### Non-secret configuration

Examples:

- `MONGODB_DATABASE`
- `MAX_PULL_REQUESTS`
- `MAX_ISSUES`
- `GITHUB_RETRY_COUNT`
- `LOG_LEVEL`

#### Application access

Application code must access configuration through the centralized `Settings` abstraction. Direct environment access such as `os.getenv("GITHUB_TOKEN")` should not be scattered across the codebase.

A cached settings provider may be used:

```python
from functools import lru_cache

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

**Decision summary:** Typed centralized configuration via `pydantic-settings`, environment variables in all environments, optional `.env` locally, `.env.example` committed, and no secrets in version control.

---

### Q-013 — Testing strategy

**Status:** DECIDED

**Decision:** Use a layered testing strategy with unit, GitHub-client, MongoDB integration, FastAPI API, failure-path, and limited end-to-end tests.

#### Unit tests

Use unit tests for application/service logic.

Unit tests should:

- avoid real MongoDB,
- avoid real GitHub API calls,
- mock repository/data-access abstractions where appropriate,
- mock the `GitHubClient` at the service boundary,
- focus on business rules and synchronization behavior.

#### GitHub client tests

Test the GitHub client using mocked HTTP responses at the transport boundary.

These tests should cover:

- response parsing,
- pagination,
- rate-limit headers,
- retry/backoff behavior,
- error mapping,
- malformed or unexpected responses,
- retry exhaustion.

The GitHub API itself must not be called during automated tests.

#### MongoDB integration tests

MongoDB-specific behavior must be tested against a real MongoDB instance rather than a MongoDB mock.

Use **Testcontainers** to start an isolated MongoDB container for integration tests.

Integration tests should cover:

- indexes,
- unique constraints,
- schema validation,
- aggregation pipelines,
- bulk writes,
- upserts,
- multikey behavior,
- idempotent persistence.

A mock such as `mongomock` is not sufficient for these tests because the project intentionally demonstrates real MongoDB behavior.

#### FastAPI API tests

Use API tests to verify:

- routing,
- request validation,
- response models,
- HTTP status codes,
- dependency wiring,
- API-key behavior where enabled,
- error responses.

#### Failure-path tests

Failure scenarios are first-class test cases.

Important cases include:

- interrupted synchronization,
- GitHub 5xx responses,
- GitHub rate-limit exhaustion,
- retry exhaustion,
- repeated imports,
- duplicate prevention,
- checkpoint advancement only after successful synchronization,
- refresh of embedded reviews and commits,
- invalid API input.

#### End-to-end tests

Include only a small number of end-to-end smoke tests.

The MVP does not need a large E2E suite.

#### Coverage

Target approximately **80% overall code coverage** as a useful quality signal.

Coverage is not an absolute objective. Critical business logic and failure paths are more important than maximizing the percentage.

Coverage should be measured in CI.

#### Planned testing tools

Expected tools include:

- `pytest`
- `pytest-asyncio`
- `pytest-cov`
- Testcontainers for Python
- an HTTP mocking library compatible with the selected GitHub HTTP client

The exact HTTP client and mocking library will be selected during implementation.

#### Proposed test structure

```text
tests/
├── unit/
│   ├── services/
│   └── analytics/
├── integration/
│   ├── persistence/
│   └── mongodb/
├── api/
│   └── test_repositories.py
├── github/
│   └── test_client.py
└── e2e/
    └── test_sync_smoke.py
```

**Decision summary:** Use layered tests, real MongoDB through Testcontainers for integration testing, mocked GitHub HTTP transport, explicit failure-path coverage, limited E2E smoke tests, and approximately 80% overall coverage as a guideline rather than a hard target.

---

### Q-014 — Local development environment

**Status:** DECIDED

**Decision:** Run the Python/FastAPI application directly on the developer host inside an isolated Python environment, while MongoDB runs in Docker Compose.

Target development setup:

```text
Host machine
├── Python virtual environment
├── FastAPI application
├── IDE / debugger
└── Docker Compose
    └── MongoDB
```

#### FastAPI application

During normal development, run the application directly on the host rather than inside Docker.

Example:

```text
uvicorn github_analytics.main:app --reload
```

This keeps the development and debugging cycle fast and IDE-friendly.

#### MongoDB

Run MongoDB through Docker Compose with a persistent development volume.

Initial example:

```yaml
services:
  mongodb:
    image: mongo:8
    ports:
      - "27017:27017"
    volumes:
      - mongodb_data:/data/db
```

The exact MongoDB image should later be pinned to a concrete version for reproducibility.

#### Python environment

Use an isolated Python environment for all project dependencies.

The exact package/dependency manager (`uv`, Poetry, or pip-based tooling) will be decided in Q-015.

#### MongoDB GUI

Mongo Express is optional and is not part of the default development stack.

A separate desktop tool such as MongoDB Compass may be used when visual inspection is useful.

#### Integration tests

Integration tests must not reuse the normal development MongoDB instance.

They will start their own isolated MongoDB instance through Testcontainers.

Therefore:

```text
Development MongoDB
    !=
Integration-test MongoDB
```

This keeps tests reproducible and prevents test data from affecting the developer database.

#### Application containerization

Containerizing the FastAPI application itself is deferred until the application is sufficiently stable.

Initial development:

```text
FastAPI -> host
MongoDB -> Docker
```

Later:

```text
Docker Compose
├── application
└── mongodb
```

**Decision summary:** Host-run FastAPI, Docker Compose MongoDB with persistent volume, Testcontainers for isolated integration-test MongoDB, optional MongoDB GUI, and deferred application containerization.

---

### Q-015 — Packaging and dependency management

**Status:** DECIDED

**Decision:** Use `uv` for Python project management, dependency management, virtual-environment management, and lockfile generation.

#### Project metadata and dependencies

Declare project metadata and dependencies in:

```text
pyproject.toml
```

Use `uv` commands to manage dependencies rather than editing generated lock data manually.

Examples:

```bash
uv add fastapi
uv add pymongo
uv add --dev pytest
uv add --dev pytest-asyncio
uv add --dev pytest-cov
```

#### Virtual environment

Use the project-local virtual environment created/managed by `uv`:

```text
.venv/
```

The virtual environment is local development state and must not be committed.

#### Lockfile

Commit:

```text
uv.lock
```

to version control.

This provides a reproducible dependency graph across developer machines and CI.

#### Python version

Use a project-level Python version declaration, for example:

```text
.python-version
```

The exact supported Python version will be selected during project initialization.

#### Typical workflow

```bash
uv sync
uv run uvicorn github_analytics.main:app --reload
uv run pytest
```

#### Dependency groups

Keep runtime and development dependencies separate.

Examples of development-only dependencies include:

- pytest
- pytest-asyncio
- pytest-cov
- Testcontainers
- Ruff
- mypy
- pre-commit

The exact code-quality tool set will be decided in Q-016.

#### Alternatives not selected

Poetry and pip/requirements-based workflows are not used in the MVP.

They remain valid Python tooling choices, but `uv` provides a simpler unified workflow for this application-oriented project.

**Decision summary:** Use `uv`, `pyproject.toml`, committed `uv.lock`, a project-local `.venv`, and separate runtime/development dependencies.

---

### Q-016 — Code quality tooling

**Status:** DECIDED

**Decision:** Use Ruff for linting and formatting, mypy for static type checking, pytest for testing, and pre-commit for fast local quality checks.

Black will not be used separately.

#### Ruff

Use Ruff for:

- linting,
- import-related checks,
- common bug-prone patterns,
- formatting.

Ruff formatter replaces Black in this project to avoid redundant formatting tools.

Configuration belongs in `pyproject.toml`.

The initial lint rule set should be intentionally useful rather than maximally broad.

Avoid enabling rule groups that conflict with the formatter or create large amounts of low-value noise.

#### mypy

Use mypy for static type checking.

Because this is a greenfield project, start from a strict typing posture for the project's own code.

If third-party libraries have incomplete or incompatible typing, relax checks only in narrowly scoped configuration sections rather than globally weakening the project.

#### pytest

Use pytest as the main test runner.

Testing strategy and test layers are defined separately in Q-013.

#### pre-commit

Use pre-commit for fast local checks before commits.

Planned checks:

```text
ruff check --fix
ruff format
mypy
```

The pre-commit workflow should remain fast.

Do not run the full integration and Testcontainers test suite on every local commit.

#### CI responsibility

The complete test suite belongs in CI, including:

- unit tests,
- API tests,
- GitHub client tests,
- MongoDB integration tests,
- coverage reporting.

Local pre-commit checks and CI checks must be complementary rather than duplicates of the entire pipeline.

**Decision summary:** Ruff handles linting and formatting, mypy handles strict static typing, pytest handles tests, and pre-commit provides fast local quality gates. Black is not used separately.

---

### Q-017 — CI/CD

**Status:** DECIDED

**Decision:** Use GitHub Actions for continuous integration on pull requests and pushes to `main`.

The MVP CI pipeline will use two parallel jobs:

```text
Push / Pull Request
        |
        +--------------------+
        |                    |
        v                    v
     QUALITY               TEST
```

#### Triggers

Run CI on:

- pull requests,
- pushes to `main`.

#### Quality job

The quality job should remain fast and should not require MongoDB.

Planned steps:

```text
checkout
setup uv / Python
uv sync --locked
ruff check
ruff format --check
mypy
```

Representative commands:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src
```

#### Test job

The test job runs the complete automated test suite:

- unit tests,
- FastAPI API tests,
- GitHub client tests,
- MongoDB integration tests through Testcontainers,
- limited end-to-end smoke tests,
- coverage reporting.

Representative command:

```bash
uv run pytest --cov=github_analytics --cov-report=term-missing
```

#### Job execution model

Run `quality` and `test` in parallel rather than making one depend on the other.

This provides faster and more complete feedback from a single workflow run.

#### Python and dependency reproducibility

Use the project's pinned Python version and committed `uv.lock`.

CI installs dependencies with:

```bash
uv sync --locked
```

The project should use the official/recommended `uv` GitHub Actions setup.

#### Coverage

Coverage is reported in CI.

The approximately 80% target remains a guideline and is not initially enforced with a hard `--cov-fail-under` threshold.

Critical business logic and failure-path coverage remain more important than the raw percentage.

#### Docker image build

Do not build the application Docker image in the MVP CI pipeline.

Application containerization remains deferred.

#### Deployment

The MVP CI workflow does not perform deployment.

Deployment will be decided separately in Q-020.

**Decision summary:** GitHub Actions runs parallel quality and test jobs on pull requests and pushes to `main`, using locked `uv` dependencies and the pinned Python version. Docker image build and deployment remain deferred.

---

### Q-018 — Observability

**Status:** DECIDED

**Decision:** Use structured application logging with request/correlation IDs, explicit synchronization lifecycle events, health/readiness endpoints, operational sync metrics in logs, and centralized exception handling.

#### Structured logging

Operational logs should contain structured fields rather than relying only on free-form messages.

Example:

```json
{
  "event": "repository_sync_failed",
  "repository": "spring-projects/spring-boot",
  "resource": "pull_requests",
  "request_id": "c91f...",
  "processed_count": 183,
  "retry_count": 3,
  "duration_ms": 8241,
  "error_type": "GitHubRateLimitError"
}
```

#### Request / correlation ID

Every incoming API request should have a request/correlation ID.

Use an incoming `X-Request-ID` when appropriate or generate one when missing.

The ID should propagate through:

```text
FastAPI request
    |
    v
Application / Service layer
    |
    +--> GitHub client
    |
    +--> Persistence
```

and appear in related logs.

#### Synchronization lifecycle events

Important sync events include:

- `sync_started`
- `sync_completed`
- `sync_failed`
- `github_request_retry`
- `github_rate_limit_hit`
- `checkpoint_updated`

Useful fields include:

- repository ID/name,
- resource,
- processed count,
- created count,
- updated count,
- duration,
- retry count,
- request ID.

#### Health endpoint

Provide:

```text
GET /health
```

This indicates that the application process is running.

Example response:

```json
{
  "status": "ok"
}
```

#### Readiness endpoint

Provide:

```text
GET /ready
```

Readiness should verify MongoDB connectivity.

Do not call GitHub from the readiness check because GitHub is an external dependency and repeated readiness checks should not consume API capacity or create false application unavailability.

#### Operational metrics

Log useful operational values such as:

- synchronization duration,
- processed item counts,
- GitHub request counts,
- retry counts,
- failure counts.

These values may later become dedicated monitoring metrics.

#### Exception handling

Use typed application/domain exceptions and centralized FastAPI exception mapping.

Examples:

- `RepositoryNotFoundError`
- `GitHubRateLimitError`
- `GitHubApiError`
- `SynchronizationAlreadyRunningError`
- `SynchronizationFailedError`

Avoid repeated broad `try/except` blocks in individual API endpoints.

#### Deferred observability tooling

The following are deferred until a concrete deployment/monitoring need exists:

- Prometheus,
- Grafana,
- OpenTelemetry,
- dedicated `/metrics` endpoint.

**Decision summary:** Structured logging, correlation IDs, sync lifecycle logging, `/health`, `/ready`, operational values in logs, and centralized exception handling are part of the MVP. Full metrics/tracing stacks are deferred.

---

### Q-019 — Should the application have a UI?

**Status:** DECIDED

**Decision:** The MVP will be backend/API-only.

FastAPI's generated interactive API documentation will serve as the primary UI for development, demonstration, and manual exploration.

Expected interfaces:

```text
FastAPI backend
├── REST API
├── /docs      -> Swagger UI
├── /redoc     -> ReDoc
├── /health
└── /ready
```

#### Rationale

The project's primary goals are to demonstrate:

- Python backend engineering,
- MongoDB data modeling,
- GitHub API integration,
- synchronization,
- analytics,
- testing,
- observability.

A separate frontend would add implementation scope in a different technology area without materially improving the core backend demonstration.

#### Portfolio presentation

The README may include:

- example API requests,
- example analytics responses,
- selected Swagger/OpenAPI screenshots,
- architecture diagrams.

#### Future dashboard

A small analytics dashboard may be added later if it materially improves portfolio presentation.

Possible future content:

```text
Repository selector
        |
        +--> PR lead time
        +--> review time
        +--> issue resolution
        +--> contributor activity
```

A separate frontend is not part of the MVP.

**Decision summary:** Backend/API-only MVP using FastAPI Swagger/OpenAPI documentation as the interactive interface. A standalone frontend/dashboard is deferred.

---

### Q-020 — Deployment target

**Status:** DECIDED

**Decision:** Deploy the portfolio MVP publicly on Google Cloud Run and use a MongoDB Atlas Free cluster, preferably hosted on GCP.

Target deployment:

```text
Internet
   |
   v
Google Cloud Run
   |
   |-- FastAPI
   |-- Swagger/OpenAPI
   |-- /health
   |-- /ready
   |
   +----> GitHub REST API
   |
   +----> MongoDB Atlas Free cluster
```

#### Cost objective

The deployment must be designed to stay within the free tiers of commercial cloud providers.

The project should use paid commercial cloud platforms, but the intended operating cost for the portfolio workload is:

```text
0 EUR
```

This is a target rather than an absolute guarantee because free-tier limits can be exceeded.

#### Google Cloud Run

Use Google Cloud Run for the FastAPI application.

Recommended settings:

```text
min instances = 0
max instances = 1
```

This allows scale-to-zero when unused and limits accidental cost growth.

The Cloud Run request timeout may be configured high enough to support the current synchronous repository synchronization model.

#### MongoDB Atlas

Use a MongoDB Atlas Free cluster.

Prefer a GCP-backed Atlas region when practical so the application and database remain on the same cloud provider and can be placed geographically close to each other.

#### Public access model

Read-only endpoints may be publicly accessible:

```text
GET /repositories
GET /repositories/{id}
GET /repositories/{id}/analytics/...
GET /docs
GET /redoc
GET /health
GET /ready
```

Write and synchronization endpoints remain protected with the configured API key:

```text
POST /repositories
POST /repositories/{id}/sync
```

This allows LinkedIn/GitHub visitors to explore the live API without being able to trigger expensive operations.

#### Cost controls

Configure conservative operational safeguards:

- Cloud Run scale-to-zero,
- low maximum instance count,
- billing/budget alerts,
- resource limits,
- no automatic paid scaling as an MVP objective.

#### CI/CD relationship

The current GitHub Actions pipeline remains CI-only.

Deployment automation is not required immediately.

A later implementation step may add an explicit deployment job once the application containerization and deployment configuration are stable.

#### Alternative cloud providers

Azure Container Apps and AWS remain valid alternatives, but are not selected for the MVP.

The chosen deployment target is Google Cloud Run because it provides a simple container-based, scale-to-zero model that fits the current architecture and portfolio workload.

**Decision summary:** Publicly deploy FastAPI on Google Cloud Run and use MongoDB Atlas Free, with scale-to-zero, conservative resource limits, public read-only endpoints, API-key-protected write/sync endpoints, and billing safeguards to target zero operating cost.

---

### Q-021 — Future AI extension

**Status:** DECIDED

**Decision:** After the core MVP is complete, add semantic search over GitHub issues and pull requests as the first AI extension.

The AI extension must remain outside the core MVP until the Python + MongoDB backend is complete and portfolio-ready.

#### Phase 1 — Semantic search

Add semantic search over issue and pull request content.

High-level flow:

```text
User query
    |
    v
EmbeddingService
    |
    v
MongoDB Vector Search
    |
    v
Relevant issues / pull requests
```

The search should use embeddings and semantic similarity rather than relying only on keyword matching.

#### Embedding abstraction

Introduce an application-level abstraction such as:

```python
class EmbeddingService(Protocol):
    async def embed(self, text: str) -> list[float]:
        ...
```

This keeps the application independent from one concrete embedding provider.

Possible implementations may later use:

- a hosted embedding model,
- Google Cloud / Vertex AI,
- another external model provider,
- a locally hosted embedding model.

The concrete provider is intentionally not fixed at this design stage.

#### MongoDB Vector Search

Store and query embeddings through MongoDB Vector Search.

The vector search layer should support repository-scoped semantic retrieval and may later combine vector similarity with metadata filters such as:

- repository,
- state,
- date range,
- resource type.

#### Data-model evolution

Extend stored GitHub content only where required by the AI use case.

For example, issue and pull request text/body may need to be stored even though the analytics MVP does not require it.

This is an intentional schema evolution driven by a new use case rather than speculative data collection.

#### Phase 2 — RAG

After semantic retrieval is working, optionally add a retrieval-augmented generation endpoint.

High-level flow:

```text
Question
   |
   v
Embedding
   |
   v
MongoDB Vector Search
   |
   v
Relevant issues / PRs
   |
   v
Context construction
   |
   v
LLM
   |
   v
Answer with explicit source references
```

The RAG layer should answer repository-engineering questions using retrieved GitHub content and should preserve source attribution.

#### Framework policy

Do not introduce LangChain or another orchestration framework in the first AI implementation.

Implement the following boundaries explicitly:

- embedding generation,
- vector retrieval,
- context construction,
- prompt construction,
- LLM client,
- source attribution.

An orchestration framework may be evaluated later if it solves a concrete problem.

#### Portfolio rationale

This extension creates a clear progression:

```text
Python + MongoDB backend
        ↓
GitHub engineering analytics
        ↓
MongoDB aggregation
        ↓
Vector Search
        ↓
Semantic Search
        ↓
RAG
```

This strengthens the project's AI-engineering value without weakening its original senior-backend focus.

**Decision summary:** The first post-MVP AI feature will be semantic search over issues and pull requests using an application-level `EmbeddingService` and MongoDB Vector Search. A RAG layer may be added later on top of the same retrieval architecture. LangChain is deferred.

---

## 8. Proposed MVP

The exact MVP will be finalized after Q-001.

Provisional MVP:

1. Register a public GitHub repository.
2. Fetch repository metadata.
3. Fetch a limited history of:
   - pull requests,
   - reviews,
   - issues,
   - commits.
4. Persist the data in MongoDB.
5. Support incremental synchronization.
6. Expose repository synchronization state.
7. Compute several engineering metrics using MongoDB aggregation pipelines.
8. Expose metrics through REST endpoints.
9. Include automated tests.
10. Run locally through a documented setup.

Potential API shape:

```text
POST   /repositories
GET    /repositories
GET    /repositories/{id}
POST   /repositories/{id}/sync
GET    /repositories/{id}/sync-status

GET    /repositories/{id}/analytics/activity
GET    /repositories/{id}/analytics/pull-requests
GET    /repositories/{id}/analytics/issues
GET    /repositories/{id}/analytics/contributors
```

This API is provisional.

---

## 9. Implementation Roadmap

Legend:

- ✅ Done
- 🟡 In progress
- ⬜ Not started
- ⏸ Deferred

### Phase 0 — Project Definition

- ✅ Select project topic
- ✅ Define portfolio objective
- ✅ Select Python + MongoDB as primary technologies
- ✅ Decide to use public GitHub repositories as real input data
- ✅ Decide that arbitrary repositories should eventually be supported
- ✅ Choose repository name
- ✅ Write repository description
- ✅ Define analytics requirements
- 🟡 Define MVP scope
- ⬜ Select initial sample repositories

---

### Phase 1 — Architecture and Data Model

- ✅ Select GitHub REST API for the MVP
- ✅ Select FastAPI as Python framework
- ✅ Select direct PyMongo usage
- ✅ Define domain model
- ✅ Define MongoDB collections
- ✅ Decide embedding vs. referencing
- ✅ Define initial indexes
- ✅ Define synchronous MVP synchronization architecture
- 🟡 Define error handling strategy
- ✅ Define idempotency strategy
- ✅ Define configuration model
- ⬜ Create architecture documentation

Deliverable:

```text
docs/architecture.md
```

---

### Phase 2 — Project Skeleton

- ✅ Initialize Python project with isolated environment
- ✅ Add `uv` project/dependency management
- ✅ Add FastAPI
- ✅ Add MongoDB connection
- ✅ Add `pydantic-settings` configuration
- ⬜ Add structured logging and correlation IDs
- ✅ Add `/health` endpoint
- ✅ Add test infrastructure
- ✅ Add Ruff lint/format and mypy type checking
- ✅ Add Docker Compose for MongoDB development instance
- ✅ Add `.env.example` and `.gitignore` secret rules

---

### Phase 3 — GitHub API Client

- ✅ Implement authentication
- ✅ Implement repository metadata retrieval
- ✅ Implement GitHub Link-header pagination
- ✅ Implement pull request retrieval (I-032; 187-test regression passed)
- ✅ Implement review retrieval (I-032)
- ⬜ Implement issue retrieval
- ✅ Implement commit retrieval (I-032)
- ✅ Handle API errors and transport failures in the shared HTTP client
- ✅ Handle GitHub rate limits and reset semantics (120-test local regression verified; 503 Retry-After API cases verified in 128-test suite)
- ✅ Implement bounded retry/backoff
- ✅ Add GitHub API client tests

---

### Phase 4 — Persistence

- ✅ Implement repository persistence
- ✅ Implement pull request domain model (I-030; 169 passed)
- ✅ Implement pull request persistence (I-031; 177 passed)
- ✅ Implement embedded review persistence in pull requests (I-031 verified)
- ✅ Implement embedded commit persistence in pull requests (I-031 verified)
- ⬜ Implement issue persistence
- ✅ Implement indexes
- 🟡 Implement idempotent upserts (repositories verified; PR bulk upsert verified; issues pending)
- ✅ Add MongoDB schema validation where useful
- ✅ Add persistence integration tests

---

### Repository Management API — Implementation Checkpoint

- ✅ Protected repository registration
- ✅ Real local registration E2E and duplicate-safe upsert
- ✅ Read endpoints by ID and full name (automated tests passed)
- ⬜ Manual read endpoint smoke checks
- ✅ Repository listing and pagination (live default page and automated regression verified)
- ✅ API security and input validation hardening (automated regression verified)
- ✅ UTC-aware timestamps (live serialization and automated regression verified)

---

### Phase 5 — Synchronization

- 🟡 Implement initial import (real PR import completed with 491 processed; issue import pending)
- ✅ Persist synchronization state (MongoDB integration tests passed)
- ✅ Implement atomic resource-level acquisition and run ownership checks
- ✅ Verify repository-wide exclusion required by D-012 (I-028 integration regression passed in 153-test suite; persistent development DB index installation not separately confirmed)
- ✅ Implement explicit offline interrupted-run recovery (I-027; 139 tests passed)
- 🟡 Implement checkpoint-based incremental import (real PR repeat completed with one processed and unchanged checkpoint; issue ingestion pending)
- ✅ Implement batch-aware checkpoint acknowledgement (197 passed)
- ✅ Implement PR synchronization application service (209 passed)
- ✅ Wire protected PR synchronization API endpoint and configuration (I-035; 227 passed)
- ✅ Exercise real initial and incremental PR sync (I-036)
- ⬜ Verify live PR document count after replay and exact persistent guard index definition
- ⬜ Handle interrupted synchronization with safe replay
- 🟡 Handle partial failures (PR service failure paths unit-tested; live failure/recovery and issue paths pending)
- ⬜ Add synchronization status endpoint
- ⬜ Add sync metrics/logging
- ⬜ Test restartability and idempotency

---

### Phase 6 — Analytics

Confirmed MVP analytics:

- ⬜ Pull request lead time
- ⬜ Time to first review
- ⬜ Pull request size statistics
- ⬜ Pull request size vs. review time
- ⬜ Contributor activity
- ⬜ Issue resolution time
- ⬜ Repository activity trends over time for pull requests and issues
- ⬜ MongoDB aggregation pipelines
- ⬜ Analytics API endpoints
- ⬜ Analytics tests

Deferred analytics may include:

- Issue backlog evolution
- Pull request merge-rate dashboards
- Release analytics
- Contributor concentration
- Bus-factor-like indicators

---

### Phase 7 — Performance and Senior-Level Engineering Concerns

- ⬜ Analyze MongoDB query plans
- ⬜ Verify index usage
- ⬜ Test larger datasets
- ⬜ Measure ingestion performance
- ⬜ Measure analytics query performance
- ⬜ Eliminate N+1-style access patterns
- ⬜ Document consistency decisions
- ⬜ Document embedding/reference trade-offs
- ⬜ Document failure scenarios
- ⬜ Document scalability constraints

Potential deliverable:

```text
docs/performance.md
```

---

### Phase 8 — CI and Project Quality

- ⬜ Create GitHub Actions quality/test workflow
- ⬜ Run Ruff linting and formatting checks in CI
- ⬜ Run mypy type checking in CI
- ⬜ Run unit tests in CI
- ⬜ Run MongoDB integration tests in CI
- ⬜ Add CI coverage report
- ⬜ Add pre-commit configuration for Ruff and mypy

---

### Phase 9 — Documentation and Portfolio Presentation

- ⬜ Write professional `README.md`
- ⬜ Add architecture diagram
- ⬜ Explain why MongoDB was selected
- ⬜ Explain data model decisions
- ⬜ Add example API calls
- ⬜ Add example analytics output
- ⬜ Add local and public deployment setup instructions
- ⬜ Add sample screenshots if useful
- ⬜ Document known limitations
- ⬜ Add future roadmap
- ⬜ Prepare LinkedIn project description

README should explicitly answer:

> Why MongoDB instead of a relational database?

and:

> Which engineering problems does this project solve beyond CRUD?

---

### Phase 10 — Optional Advanced Features

- ⏸ Scheduled synchronization
- ⏸ Multiple worker processes
- ⏸ Caching
- ⏸ Prometheus metrics
- ⏸ Grafana dashboard
- ⏸ OpenTelemetry
- ⏸ Implement Google Cloud Run + MongoDB Atlas deployment
- ⏸ Authentication / authorization
- ⏸ AI / semantic search extension

---

## 10. Expected Senior Backend Engineering Topics

The project should provide concrete examples for discussing the following topics in an interview.

### Data modeling

- Why certain documents are embedded
- Why certain entities are referenced
- Duplication vs. query efficiency
- Mutable vs. immutable GitHub data
- Historical snapshots

### Consistency

- Idempotent writes
- Duplicate prevention
- Partial synchronization
- Eventual consistency between GitHub and the local database

### Performance

- Index selection
- Aggregation performance
- Query plans
- Pagination
- Batch writes
- API call minimization

### Resilience

- GitHub API failures
- Rate limiting
- Retries
- Backoff
- Restartable imports
- Corrupt/incomplete data handling

### API design

- Resource-oriented endpoints
- Error responses
- Pagination
- Long-running jobs
- HTTP semantics

### Maintainability

- Clear boundaries between:
  - API layer
  - service/domain layer
  - GitHub client
  - persistence layer
  - analytics layer

### Testing

- Unit tests
- HTTP client tests
- MongoDB integration tests
- API tests
- Failure-path tests

---

## 11. Potential Package Structure

Provisional only:

```text
github-engineering-analytics/
|
├── src/
│   └── github_analytics/
│       ├── api/
│       ├── config/
│       ├── domain/
│       ├── github/
│       ├── persistence/
│       ├── services/
│       ├── analytics/
│       └── main.py
|
├── tests/
│   ├── unit/
│   ├── integration/
│   └── api/
|
├── docs/
│   ├── architecture.md
│   └── performance.md
|
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── README.md
└── PROJECT.md
```

This structure is not yet a confirmed decision.

---

## 12. Non-Goals for the Initial Version

The first version should avoid unnecessary complexity.

Not required initially:

- Complex frontend
- Kubernetes
- Multiple microservices
- Kafka
- Full event-driven architecture
- Enterprise authentication
- Massive GitHub-wide ingestion
- Real-time processing
- AI integration
- Premature cloud deployment

These can be added only when they solve a real problem or materially improve the portfolio value.

---

## 13. Development Principles

1. Prefer a small but production-quality system over a large unfinished system.
2. Every major technology should solve a real problem.
3. MongoDB-specific design decisions must be explainable.
4. Avoid tutorial-style architecture.
5. Favor explicit code over unnecessary framework magic.
6. Treat failure paths as first-class use cases.
7. Tests should validate behavior, not implementation details.
8. Keep domain logic independent from HTTP and persistence where practical.
9. Optimize only after measuring, but design with realistic scale in mind.
10. Document important trade-offs as they are made.

---

## 14. Project Continuation Instructions

When continuing this project in another ChatGPT conversation:

1. Provide this `PROJECT.md` file.
2. Treat **Confirmed Decisions** as authoritative.
3. Do not reopen confirmed decisions unless there is a concrete technical reason.
4. Check **Current Project Status**.
5. Find the first unresolved item in **Open Design Questions**.
6. Check the roadmap for the current phase.
7. Continue from **Next Action** below.
8. Update this file whenever a meaningful architectural or scope decision is made.

The purpose of this document is to prevent loss of project context between conversations.

---

## 15. Next Action

### NEXT: Issue domain model

Full local regression verified through I-035: 227 passed in 68.40s. I-036 initial and incremental PR synchronization completed successfully with 491 and 1 processed records respectively.

- Inspect the existing issue schema and D-008 before creating an immutable issue domain model; reuse UTC normalization and suitable shared identity types. Add focused unit tests.
- Next implement explicit BSON mapping and bounded acknowledged issue bulk upsert, GitHub issue retrieval (exclude PR entries from the issues endpoint), incremental checkpoint integration and issue synchronization API. Preserve repository-wide exclusion and independent resource checkpoints.
- Outstanding PR E2E checks: verify 491 persisted PR documents after replay and inspect the named partial unique index on the persistent development database; no destructive reset is required.
- Run full local regression, Ruff and mypy. Preserve existing behavior and tests.
- Before deployment, evaluate the measured 618.476s initial PR import against request timeouts and global budgets; consider durable asynchronous synchronization if warranted. Historical backfill, mutable pagination reconciliation and oversized PR commit snapshots remain unresolved.

---

## 16. Decision Log

| ID | Decision | Status |
|---|---|---|
| D-001 | Build a GitHub engineering analytics backend | ✅ Confirmed |
| D-002 | Use Python and MongoDB as primary technologies | ✅ Confirmed |
| D-003 | Use real public GitHub repositories as input | ✅ Confirmed |
| D-004 | Support arbitrary public repositories eventually | ✅ Confirmed |
| D-005 | Position the project as senior backend engineering, not CRUD | ✅ Confirmed |
| D-006 | Use seven selected engineering analytics metrics for the MVP | ✅ Confirmed |
| D-007 | Embed PR commits and avoid a separate commits collection in the MVP | ✅ Confirmed |
| D-008 | Use four top-level collections with embedded PR reviews and commits | ✅ Confirmed |
| D-009 | Use aggregation pipelines, selective indexes, bulk upserts, schema validation, and query-plan analysis | ✅ Confirmed |
| D-010 | Use FastAPI as the API framework and keep it confined to the transport layer | ✅ Confirmed |
| D-011 | Use PyMongo directly instead of an ODM | ✅ Confirmed |
| D-012 | Run bounded repository synchronization synchronously in the MVP API request | ✅ Confirmed |
| D-013 | Use resource-level updated-at checkpoints and idempotent replay-safe synchronization | ✅ Confirmed |
| D-014 | Use authenticated serial GitHub requests with bounded retry/backoff and rate-limit awareness | ✅ Confirmed |
| D-015 | Use GitHub REST API for the MVP and defer GraphQL | ✅ Confirmed |
| D-016 | No JWT/user authentication in MVP; optional API-key protection for public write/sync endpoints | ✅ Confirmed |
| D-017 | Use pydantic-settings with environment variables, local .env, and committed .env.example | ✅ Confirmed |
| D-018 | Use layered testing with Testcontainers-based real MongoDB integration tests and mocked GitHub HTTP transport | ✅ Confirmed |
| D-019 | Run FastAPI on the host, MongoDB in Docker Compose, and integration-test MongoDB via Testcontainers | ✅ Confirmed |
| D-020 | Use uv with pyproject.toml, committed uv.lock, local .venv, and separate runtime/dev dependencies | ✅ Confirmed |
| D-021 | Use Ruff for lint/format, mypy for typing, pytest for tests, and pre-commit for local quality checks | ✅ Confirmed |
| D-022 | Use GitHub Actions with parallel quality and test jobs; defer image build/deployment | ✅ Confirmed |
| D-023 | Use structured logging, correlation IDs, health/readiness checks, and centralized exception handling | ✅ Confirmed |
| D-024 | Keep the MVP backend/API-only and use FastAPI generated API documentation as the UI | ✅ Confirmed |
| D-025 | Deploy publicly on Google Cloud Run with MongoDB Atlas Free and conservative free-tier cost controls | ✅ Confirmed |
| D-026 | Add post-MVP semantic search with EmbeddingService and MongoDB Vector Search; defer RAG orchestration frameworks | ✅ Confirmed |

---

### Implementation Decision Log

| ID | Decision | Status |
| --- | --- | --- |
| I-001 | Use Python 3.13, uv, and a src-based application layout | ✅ Confirmed |
| I-002 | Configure dependencies, Ruff, mypy, pytest, and coverage in pyproject.toml; use 120-character line length | ✅ Confirmed |
| I-003 | Use a minimal project-specific .gitignore and commit .python-version, uv.lock, and .env.example | ✅ Confirmed |
| I-004 | Bootstrap typed settings, FastAPI application factory, /health, and the first API test | ✅ Implemented |
| I-005 | Use async GitHub/MongoDB I/O with AsyncMongoClient, lifespan management, Docker Compose MongoDB, and /ready | ✅ Confirmed |
| I-006 | Use uv_build and explicitly map project name to the github_analytics Python package | ✅ Implemented |
| I-007 | Set pytest-asyncio fixture loop scope explicitly and add httpx2 for TestClient compatibility | ✅ Confirmed |
| I-008 | Add and serve a project favicon at /favicon.ico | ✅ Implemented |
| I-009 | Implement async MongoDB lifecycle, /ready, and readiness API tests | ✅ Implemented |
| I-010 | Use MongoDB 4.4 locally because the development CPU lacks AVX; use current Atlas in cloud | ✅ Confirmed |
| I-011 | Keep main.py minimal; move app assembly, routers, dependencies, and infrastructure concerns into dedicated modules | ✅ Implemented |
| I-012 | Use a separate idempotent MongoDB initialization command rather than running schema setup at FastAPI startup | ✅ Implemented |
| I-013 | Define MongoDB validators and initial indexes for repositories, pull_requests, issues, and sync_states | ✅ Implemented |
| I-014 | Validate MongoDB schema/index behavior with Testcontainers on mongo:4.4; integration suite passes | ✅ Implemented |
| I-015 | Set uv link-mode=copy to avoid cross-filesystem hardlink fallback warnings on the Windows dev machine | ✅ Confirmed |
| I-016 | Add async GitHub REST repository client with explicit API versioning, domain error mapping, and MockTransport tests | ✅ Implemented |
| I-017 | Add RepositoryService and protected POST /repositories with centralized exception mapping and tests | ✅ Implemented |
| I-018 | Implement repository persistence and verify real duplicate-safe registration against GitHub and MongoDB | ✅ Implemented |
| I-019 | Add read-only repository lookup endpoints and validate the full automated suite | ✅ Implemented |
| I-020 | Add bounded offset pagination and reusable page models | ✅ Implemented; live and automated verification passed |
| I-021 | Harden API key handling and repository registration input | ✅ Implemented; automated regression passed |
| I-022 | Normalize aware timestamps to UTC and decode MongoDB dates as aware datetimes | ✅ Implemented; live and automated verification passed |
| I-023 | Follow GitHub Link headers with bounded lazy pagination and URL/payload validation | ✅ Implemented; 90 local tests passed |
| I-024 | Add shared bounded HTTP retry with exponential backoff and jitter | ✅ Implemented; 109 local tests passed |
| I-025 | Handle primary/secondary GitHub rate limits with bounded server-directed waiting and Retry-After forwarding | ✅ Implemented; 120 local tests passed |
| I-026 | Persist sync state with atomic resource-level acquisition, run ownership and checkpoint preservation; verify API Retry-After forwarding | ✅ Implemented; 128 local tests passed |
| I-027 | Explicit offline operator recovery with run ownership | ✅ Implemented; 139 local tests passed |
| I-028 | Repository-wide partial unique index guard | ✅ Regression verified; 153 local tests passed; persistent DB index installation not separately confirmed |
| I-029 | Incremental checkpoint helper with inclusive replay, acknowledged writes and bounded scan | ✅ Helper verified; PR service integration unit-tested in I-034; real PR ingestion exercised in I-036 |
| I-030 | Immutable pull request domain aggregate with embedded commits and reviews | ✅ Verified; 169 local tests passed |
| I-031 | Explicit BSON mapping and bounded acknowledged PR bulk upsert with complete embedded snapshots | ✅ Verified; 177 local tests passed |
| I-032 | GitHub PR summary/detail, paginated review and commit retrieval with snapshot validation | ✅ Verified; 187 local tests passed |
| I-033 | Batch-aware checkpoint staging, acknowledgement and abort | ✅ Verified; 197 local tests passed |
| I-034 | Pull request synchronization application service | ✅ Verified; 209 local tests passed; real E2E exercised in I-036 |
| I-035 | Protected resource-specific PR sync API, dependency wiring and bounded settings | ✅ Verified; 227 local tests passed |
| I-036 | Real initial and incremental PR synchronization | ✅ Both runs completed; persisted initial state inspected; final duplicate-count and exact index checks pending |

---

## 17. Progress Log

### 2026-09-06

- Project topic selected.
- GitHub Analytics chosen over event analytics and IoT telemetry.
- Real public GitHub repositories selected as the primary data source.
- Decided that the architecture should eventually support arbitrary repositories.
- Repository name selected: `github-engineering-analytics`.
- Repository description defined.
- `PROJECT.md` created as the project's persistent planning and status document.
- Next task identified: define MVP analytics questions before designing the MongoDB schema.

### 2026-09-07

- Q-001 resolved.
- MVP analytics scope fixed at seven metrics:
  - pull request lead time,
  - time to first review,
  - pull request size statistics,
  - pull request size vs. review time,
  - contributor activity,
  - issue resolution time,
  - repository activity trends over time.
- Additional analytics explicitly deferred until after the MVP.
- Next task changed to Q-002: determine which GitHub entities and fields must be persisted.
- Q-002 resolved.
- Top-level MVP collections fixed as `repositories`, `pull_requests`, `issues`, and `sync_states`.
- Reviews will be embedded in pull request documents.
- Pull-request commits will be embedded in pull request documents.
- A separate `commits` collection will not be created for the MVP.
- Repository-wide commit activity was removed from the MVP analytics scope.
- Next task changed to Q-003: design the detailed MongoDB document schema.
- Q-003 resolved.
- Detailed MongoDB document schema defined.
- `reviews[]` and `commits[]` confirmed as embedded pull request data.
- Initial repository-scoped unique and compound indexes defined.
- Derived analytics values will be calculated at query time rather than persisted.
- Multikey index limitations for the two embedded arrays documented as an accepted trade-off.
- Next task changed to Q-004: select MongoDB features to demonstrate intentionally.
- Q-004 resolved.
- Aggregation pipelines selected as the primary analytics mechanism.
- `$unwind`, `$facet`, date operators, compound indexes, selective multikey indexes, bulk upserts, schema validation, and `explain()` were included in the MVP technology scope.
- `$lookup`, change streams, TTL indexes, text search, time-series collections, and window functions were deferred unless justified by a future requirement.
- Next task changed to Q-005: select the Python web framework.

---

### 2026-09-17

- Q-005 resolved: FastAPI selected as the HTTP API framework.
- FastAPI is explicitly limited to the API/transport layer.
- Q-006 resolved: direct PyMongo usage selected instead of an ODM.
- The async PyMongo API is preferred so database access fits the asynchronous backend model.
- Q-007 resolved: repository synchronization will run synchronously inside the API request for the MVP.
- Synchronization volume will be bounded by configurable limits.
- Only one synchronization may run per repository at a time.
- Synchronization logic will remain in an application service so it can later be moved to a background worker without redesigning the core logic.
- Next task changed to Q-008: define incremental synchronization and checkpoint semantics.

---

### 2026-09-19

- Q-008 resolved: incremental synchronization uses independent resource-level update-time checkpoints.
- Checkpoints advance only after successful resource synchronization.
- Sync writes are idempotent upserts; interrupted runs safely replay from the previous checkpoint.
- Updated pull requests trigger refresh of embedded `reviews[]` and `commits[]`.
- Q-009 resolved: GitHub API access will be authenticated and serial in the MVP.
- Rate-limit headers are monitored; bounded exponential backoff and finite retry budgets are used.
- Conditional requests may be used where they provide concrete benefit.
- Q-010 resolved: GitHub REST API selected for the MVP.
- GraphQL deferred as a later comparison/optimization exercise.
- Next task changed to Q-011: decide authentication for the application's own API.

### 2026-09-23

- Q-011 resolved: no user/JWT authentication in the MVP.
- Local development may run without authentication.
- Public deployments will protect write/synchronization endpoints with a simple API key if needed.
- Q-012 resolved: `pydantic-settings` selected for centralized typed configuration.
- Environment variables are the canonical configuration source.
- Local `.env` files are allowed but excluded from version control.
- `.env.example` will document supported configuration values without secrets.
- GitHub tokens, API keys, and credential-bearing MongoDB URIs are treated as secrets.
- Next task changed to Q-013: define the testing strategy.


### 2026-10-21

- Q-013 resolved: layered testing strategy selected.
- Unit tests will cover application/service logic without real external systems.
- GitHub client tests will mock the HTTP transport rather than call GitHub.
- MongoDB integration tests will use a real MongoDB instance through Testcontainers.
- FastAPI endpoint tests and explicit failure-path tests are required.
- Only a small number of end-to-end smoke tests are planned for the MVP.
- Approximately 80% overall code coverage is a guideline, not a hard target.
- Next task changed to Q-014: define the local development environment.

---

### 2026-10-29

- Q-014 resolved: local development environment defined.
- FastAPI will run directly on the developer host inside an isolated Python environment.
- MongoDB will run through Docker Compose with a persistent development volume.
- Integration tests will use a separate Testcontainers-managed MongoDB instance.
- Mongo Express is optional and not part of the default stack.
- Containerizing the FastAPI application itself is deferred until the application is sufficiently stable.
- Next task changed to Q-015: select packaging and dependency management.

---

### 2026-10-29 — Packaging decision

- Q-015 resolved: `uv` selected for Python project and dependency management.
- Dependencies will be declared in `pyproject.toml`.
- `uv.lock` will be committed for reproducible environments.
- `.venv/` remains local and uncommitted.
- Runtime and development dependencies will be managed separately.
- Poetry and pip/requirements-based workflows are not used in the MVP.
- Next task changed to Q-016: select code-quality tooling.

---

### 2026-10-29 — Code quality decision

- Q-016 resolved: code-quality tooling selected.
- Ruff will handle both linting and formatting.
- Black will not be used separately.
- mypy will provide static type checking with a strict posture for project-owned code.
- pytest remains the main test runner.
- pre-commit will run fast local checks such as Ruff and mypy.
- Full unit, API, GitHub-client, integration, and coverage checks remain CI responsibilities.
- Next task changed to Q-017: define CI/CD.

---

### 2026-10-29 — CI, observability, and UI decisions

- Q-017 resolved: GitHub Actions selected for CI.
- CI will run parallel `quality` and `test` jobs on pull requests and pushes to `main`.
- Quality checks include Ruff linting, Ruff formatting validation, and mypy.
- The test job runs the complete pytest suite, Testcontainers integration tests, and coverage reporting.
- Docker image building and deployment remain outside the MVP CI pipeline.
- Q-018 resolved: MVP observability defined.
- Structured logging, request/correlation IDs, synchronization lifecycle events, `/health`, `/ready`, and centralized exception handling are included.
- Prometheus, Grafana, OpenTelemetry, and a dedicated metrics endpoint are deferred.
- Q-019 resolved: the MVP remains backend/API-only.
- FastAPI Swagger/OpenAPI documentation will be the primary interactive interface.
- A standalone frontend/dashboard is deferred.
- Next task changed to Q-020: decide the deployment target.

---

### 2026-10-29 — Deployment decision

- Q-020 resolved: public deployment target selected.
- FastAPI will be deployed on Google Cloud Run.
- MongoDB will use a MongoDB Atlas Free cluster, preferably backed by GCP.
- Cloud Run will use scale-to-zero and a low maximum instance count to minimize cost risk.
- Read-only analytics and generated API documentation may remain public.
- Write and synchronization endpoints remain protected with an API key.
- Billing alerts and conservative resource limits are required.
- The deployment is designed to remain within commercial cloud free tiers and target 0 EUR operating cost.
- Deployment automation remains deferred until application containerization and deployment configuration are stable.
- Next task changed to Q-021: decide the future AI extension.

---

### 2026-10-29 — AI extension decision

- Q-021 resolved: the first post-MVP AI feature will be semantic search over issues and pull requests.
- Embedding generation will be isolated behind an application-level `EmbeddingService`.
- MongoDB Vector Search will provide semantic retrieval.
- Issue/PR text will be stored only when the AI use case requires it.
- A later RAG layer may answer repository-engineering questions using retrieved GitHub sources.
- Source attribution is required for RAG answers.
- LangChain and similar orchestration frameworks are deferred for the first AI implementation.
- All current design questions through Q-021 are now resolved.
- Next task changed from architecture decisions to implementation planning.

---

### 2026-11-15 — Initial implementation bootstrap

- Architecture/design questions Q-001 through Q-021 remain resolved.
- Python 3.13 selected for the application.
- `uv` project layout and dependency strategy confirmed.
- Ruff line length changed from 100 to 120 characters.
- `pyproject.toml` now defines runtime dependencies, development dependencies, Ruff, strict mypy, pytest, and branch coverage configuration.
- `.python-version` is set to `3.13`.
- The generic Python `.gitignore` was reduced to project-relevant entries.
- `.python-version`, `uv.lock`, and `.env.example` remain tracked.
- Typed settings implemented with `pydantic-settings`.
- FastAPI `create_app()` application factory implemented.
- `/health` endpoint implemented.
- First FastAPI API test implemented with `TestClient`.
- Initial README run/test/quality-check commands created.
- MongoDB lifecycle and `/ready` are the next implementation milestone.

---

### 2026-11-16 — Async MongoDB architecture decision

- I-005 confirmed.
- MongoDB access will use PyMongo `AsyncMongoClient`.
- GitHub HTTP and MongoDB operations will use async I/O consistently.
- Async MongoDB is chosen for architectural consistency and non-blocking I/O, not because synchronous PyMongo would be invalid.
- MongoDB client creation and shutdown will be managed through FastAPI lifespan.
- Local MongoDB will run in Docker Compose with persistent storage.
- `/health` remains independent from MongoDB.
- `/ready` will perform a MongoDB ping and return 503 when MongoDB is unavailable.
- MongoDB server-selection timeout will initially be 2000 ms and configurable.
- API readiness tests will use fake/mock dependencies; real MongoDB integration tests will use Testcontainers.
- Next implementation task: build the MongoDB lifecycle and readiness slice.

---

### 2026-11-17 — Bootstrap stabilization and local MongoDB compatibility

- Python 3.13 environment confirmed working through `uv`.
- `uv_build` added as the build backend.
- The Python module name is explicitly configured as `github_analytics`.
- `uv sync`, package import, pytest, and local FastAPI startup were validated.
- pytest-asyncio fixture loop scope is explicitly set to `function`.
- `httpx2` is selected as a development/test dependency for Starlette `TestClient` compatibility; runtime GitHub HTTP remains on `httpx`.
- Project favicon added and served from `/favicon.ico`.
- MongoDB readiness slice implemented with `AsyncMongoClient`, FastAPI lifespan, configurable timeout, `/ready`, and API tests.
- Initial local `mongo:8` container failed with exit code 132 because the development CPU lacks AVX support.
- Local Docker development therefore uses MongoDB 4.4.
- MongoDB 4.4 is treated only as a local compatibility environment; cloud deployment remains MongoDB Atlas on a current supported version.
- Newer MongoDB-only features, especially Vector Search, remain cloud/Atlas concerns.
- Next task: initialize MongoDB collections/indexes and add real integration tests.

---

### 2026-11-17 — Layering, schema initialization, and integration testing

- Application structure refactored so `main.py` is only the FastAPI entry point.
- FastAPI application assembly and lifespan moved to `app.py`.
- System routes moved to `api/system.py`; router composition moved to `api/router.py`.
- MongoDB dependency access remains isolated through `api/dependencies.py`.
- MongoDB schema initialization implemented as a separate idempotent command.
- `schema.py` now owns collection validators, index definitions, and `initialize_database()`.
- `init_db.py` runs schema initialization independently from FastAPI startup and closes its own MongoDB client after execution.
- Schema initialization completed successfully on the local MongoDB 4.4 instance.
- Testcontainers MongoDB integration tests added.
- Integration tests validate collection creation, indexes, uniqueness, schema validation, and initializer idempotency.
- The integration suite passes: 5 tests passed.
- Testcontainers MongoDB import updated to `testcontainers.community.mongodb`.
- pytest-asyncio fixture loop scope is explicitly configured as `function`.
- `uv` hardlink fallback warning identified as a cross-filesystem issue on the Windows development setup.
- `uv` copy link mode selected to make the intended behavior explicit and remove the warning.
- Next task: implement the first `repositories` persistence slice.

---

### 2026-11-17 — GitHub repository client

- First GitHub REST integration slice implemented.
- Application-level `GitHubRepositoryClient` protocol added.
- Async HTTPX implementation added under `infrastructure/github`.
- GitHub REST API version explicitly pinned to `2026-03-10`.
- Optional bearer-token authentication supported.
- GitHub repository JSON is mapped directly to the `GitHubRepository` domain model.
- Domain/application errors added for repository-not-found, rate-limit, and generic GitHub API failures.
- GitHub client tests use `httpx.MockTransport` and do not call the real GitHub API.
- Settings extended with GitHub API base URL and API version.
- Next task: connect the GitHub client and MongoDB repository through `RepositoryService`, then expose `POST /repositories`.

---

### 2026-11-17 — Repository registration API implemented

- `RepositoryService` added to the application layer.
- The service fetches canonical repository metadata through `GitHubRepositoryClient`.
- Repository persistence remains behind `RepositoryRepository`.
- `POST /repositories` added as the first write API endpoint.
- The request contains only `full_name`; repository metadata comes from GitHub.
- Write access is protected with `X-API-Key`.
- Dedicated Pydantic request/response schemas added.
- FastAPI exception handlers centralized for repository-not-found, GitHub rate-limit, and generic GitHub API failures.
- FastAPI lifespan now manages both MongoDB and GitHub HTTP clients.
- Unit tests added for `RepositoryService`.
- API tests added with dependency overrides and no real GitHub calls.
- Full automated test suite executed successfully: all tests green.
- Next task: perform the first real local E2E repository registration against GitHub and MongoDB.

---

### 2026-11-17 — Real repository registration E2E (UTC)

- Registered `fastapi/fastapi` through Swagger and received HTTP 201.
- Repeated registration preserved the internal ID and creation timestamp while updating the existing document.
- Confirmed the repository document in MongoDB Compass; the database overview had not refreshed immediately.
- Replacing a non-ASCII local API key resolved an initial HTTP 500; defensive validation remains pending.
- Repository persistence and real registration verified; PR/issue synchronization is not yet implemented.

---

### 2026-12-06 — Repository read API and regression test verification

- Continued from the supplied `PROJECT.zip` baseline (PROJECT.md v12).
- Added GET endpoints by internal ID and owner/repository name.
- Reused the existing persistence abstraction and centralized 404 handling.
- Added/extended API, service, and MongoDB repository tests.
- User ran `uv run pytest` locally: 29 passed in 20.35s; no warnings shown.
- Manual live GET smoke checks have not been explicitly reported.
- Next task: repository list endpoint with pagination.

---

### 2026-12-06 — Repository pagination and API hardening delivered

- Pagination patch delivered; discussed why bounded pagination is useful even without a UI and why it should not be mandatory everywhere.
- API key handling now uses an explicit OpenAPI security scheme and guards against the previously observed non-ASCII comparison failure.
- Shared repository name validation added; regression tests supplied for security and invalid input.
- Local full-suite results for these two patches remain pending. Syntax checks of the hardening patch passed; full execution unavailable in the preparation environment.

---

### 2026-12-06 — UTC timestamp implementation and live list verification

- Configured MongoDB client with `tz_aware=True` and introduced strict UTC normalization in the repository domain model.
- Added timestamp unit, serialization and MongoDB round-trip tests; 24 targeted tests reported passing in the preparation environment. Full local suite result has not been reported.
- User confirmed HTTP 200 from `GET /repositories`: one item (`fastapi/fastapi`), `total=1`, `offset=0`, `limit=20`.
- All four timestamp fields now have explicit UTC suffixes: `github_created_at=2018-12-08T08:21:47Z`, `github_updated_at=2026-11-17T23:15:51Z`, `created_at=2026-11-17T23:08:28.965000Z`, `updated_at=2026-11-17T23:18:01.055000Z`.
- Existing stored repository ID and timestamp values were preserved; no database migration required for existing BSON dates.
- Default list pagination and UTC serialization verified manually. Other pagination cases, API hardening checks and the complete local regression suite remain pending confirmation.
- Next development task: GitHub Link-header pagination, followed by bounded retries and rate-limit handling.

---

### 2026-12-10 — GitHub pagination, HTTP retry and rate-limit handling

- User confirmed complete local suite: 90 passed in 23.46s, no warnings shown. This also verifies the previous pagination, security and UTC patches through automated regression.
- GitHub Link-header pagination implemented with lazy page retrieval, explicit limits, same-origin validation, cycle detection and JSON payload checks. 14 new tests.
- Shared `_get()` retry handling implemented with bounded exponential backoff, equal jitter, injectable sleep and configurable retry count. 19 new tests.
- User confirmed full local suite after retry: 109 passed in 24.29s.
- Rate-limit patch delivered: primary and secondary detection, server-directed waiting, shared retry budget, per-request cumulative wait cap, and 503 Retry-After forwarding. 11 new tests; 49 targeted tests reported passing in preparation environment. Local total subsequently confirmed: 120 passed in 25.20s.
- Continued with sync state persistence and dedicated API Retry-After tests (see next entry).

---

### 2026-12-10 — Sync state persistence and atomic synchronization guard

- User confirmed rate-limit regression: 120 passed in 25.20s.
- Added the domain sync state, resource/status enums, ownership error, application protocol and MongoDB adapter.
- Implemented atomic resource-level acquisition using the existing unique compound index; added run IDs for ownership-protected completion/failure.
- Successful completion updates the checkpoint; failures preserve the previous checkpoint and last successful completion timestamp. Backward checkpoints are rejected.
- Updated the documented checkpoint representation to nullable BSON Date and documented the active run ID.
- Added six MongoDB integration tests and two HTTP 503 Retry-After API test cases.
- User confirmed full regression: 128 passed in 34.02s. No warning was reported in the supplied result summary.
- Resource-level exclusion is verified; repository-wide exclusion under D-012 and interrupted-run recovery remain unresolved. No PR/issue data synchronization is implemented yet.
- Next: interrupted synchronization recovery and guard scope, then incremental checkpoint strategy and ingestion.

---

### 2026-12-10 — Interrupted sync recovery and repository-wide exclusion

- User confirmed 139 passed in 50.34s after recovery patch.
- Manual recovery CLI and ownership CAS verified by regression; preserve checkpoint and stop all workers before recovery.
- Prepared I-028 partial unique index patch to retain D-012; local tests and index installation pending.
- Next: verify guard, then finalize incremental checkpoint strategy.

---

### 2026-12-10 — Incremental checkpoint helper

- Delivered I-029 in two new files: application/checkpoint.py and tests/unit/test_checkpoint.py.
- Implemented descending scan, inclusive checkpoint replay, UTC normalization, issue since overlap, acknowledged-write accounting, bounded record budget and completion gating.
- Twelve targeted unit tests reported passing in 0.05s. Full local suite has not been confirmed since 139 passed; expected 153 after I-028 and I-029. I-028 index installation remains unconfirmed.
- Documented fixed-budget initial-import limitation and mutable GitHub pagination risk; full ingestion and replay integration remain pending.
- Next: verify both patches locally, then implement pull request domain model and persistence.

---

### 2026-12-10 — Pull request domain model and checkpoint regression verification

- User confirmed full local regression after I-028 and I-029: 153 passed in 46.18s. Installation of the partial unique index on the persistent development database was not separately reported.
- Delivered I-030 in `domain/pull_request.py` and `tests/unit/test_pull_request.py`.
- Implemented frozen/slotted PR aggregate and embedded user, author, commit and review dataclasses; immutable child tuples; UTC normalization; nullable timestamps, user identities and size metrics; derived merge status.
- Sixteen targeted unit tests reported passing in 0.06s. Expected full local suite: 169 tests; not yet confirmed. No new dependencies or database migrations in this slice.
- Next: pull request persistence and bounded bulk upsert, with explicit acknowledgement semantics before integration with checkpoint-driven ingestion.

---

### 2026-12-10 — Pull request persistence and bounded bulk upsert

- Delivered I-031 in four new Python files: application protocol/result model, MongoDB mapper/repository and eight integration tests.
- Implemented 100-record bounded unordered bulk upsert with duplicate-key prevalidation, explicit majority/journal write concern, acknowledgement/count checks and complete embedded snapshot replacement.
- Partial failure propagates; successful writes remain replayable. Checkpoint integration is deliberately deferred.
- Syntax checked all four files; no runtime integration results reported. Last confirmed full suite remains 153 passed; expected after I-030/I-031: 177 tests.
- No schema migration or new dependency. I-028 persistent database index installation remains unconfirmed.
- Next: GitHub PR detail, review and commit retrieval, then batch-aware checkpoint acknowledgement and synchronization orchestration.

---

### 2026-12-12 — PR ingestion preparation and synchronization service

- Retrospective local confirmations for I-030: 169 passed in 46.29s; I-031: 177 passed in 59.27s (reported after the preceding documentation update).
- I-032 delivered GitHub PR summary/detail, paginated commit and review retrieval and explicit mapping. Local regression: 187 passed in 69.87s.
- I-033 delivered batch staging, exact-count acknowledgement and abort semantics. Local regression: 197 passed in 57.75s.
- I-034 delivered PR synchronization service integrating guard acquisition, lazy retrieval, bounded batch persistence and checkpoint completion, with conservative snapshot checks and failure/cancellation handling. Local regression: 209 passed in 68.58s.
- Real PR ingestion, HTTP endpoint wiring, Ruff/mypy verification and installation of the guard index on the persistent development database remain unconfirmed. No new dependency or migration in I-032–I-034.
- Next: protected PR synchronization API endpoint, then controlled E2E import with a small public repository.

---

### 2026-12-12 — Protected PR synchronization API and real ingestion

- I-035 implemented protected PR sync route, dependency wiring, configuration and centralized error mapping. Full local regression: 227 passed in 68.40s.
- Local MongoDB connectivity restored after an initial server selection timeout; user reported initialization OK. Exact persistent partial unique index definition not independently verified.
- I-036: initial real PR sync completed, 491 processed, 618.476s; persisted sync state document inspected after Compass display inconsistency.
- Repeat sync completed, one processed, 2.389s, unchanged checkpoint `2026-12-10T00:28:23Z`; both runs released ownership and reported no error. Approximately 259-fold measured duration difference, not a general benchmark.
- Final live PR document count after replay not yet reported; automated idempotency tests remain green.
- Long initial import raises a concrete deployment timeout risk; retain D-012 for now and revisit before cloud rollout.
- Next: issue domain model; then persistence, retrieval, synchronization and analytics.

---

## 18. Project Completion Definition

The project can be considered portfolio-ready when:

- A user can configure/register at least one public GitHub repository.
- Data can be imported reliably.
- A repeated synchronization does not create duplicates.
- Incremental synchronization works.
- MongoDB usage is justified and documented.
- Several non-trivial engineering metrics are computed using MongoDB.
- REST endpoints expose the results.
- Important queries have appropriate indexes.
- Automated tests cover core behavior and failure paths.
- CI runs automatically on GitHub.
- Docker-based local startup is documented.
- README explains architecture, design decisions, trade-offs, and usage.
- The codebase is clean enough to be reviewed during a technical interview.
