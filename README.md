# TaskFlow API

A modular REST API for **user, project, and task management**, built with **Python 3.12, FastAPI, PostgreSQL, and SQLAlchemy 2.0**.

TaskFlow API demonstrates authenticated multi-user data access, ownership-aware CRUD operations, task filtering and analytics, operational observability, security controls, database migrations, containerization, and automated quality checks.

> **Project status:** Active development / portfolio project
> **API version:** `0.1.0`
> **Latest locally verified test run:** 221 passed; 100% statement and branch coverage (November 30, 2026; one warning). These results are a snapshot, not a guarantee for future changes.

## Contents

- [Highlights](#highlights)
- [Technology Stack](#technology-stack)
- [Architecture](#architecture)
- [Getting Started with Docker](#getting-started-with-docker)
- [Local Development](#local-development)
- [Environment Configuration](#environment-configuration)
- [API Reference](#api-reference)
- [Pagination, Filtering, and Sorting](#pagination-filtering-and-sorting)
- [Authentication and Security](#authentication-and-security)
- [Health Checks and Observability](#health-checks-and-observability)
- [Testing and Code Quality](#testing-and-code-quality)
- [Continuous Integration](#continuous-integration)
- [Database Design and Migrations](#database-design-and-migrations)
- [Project Structure](#project-structure)
- [Limitations and Roadmap](#limitations-and-roadmap)
- [License](#license)

## Highlights

- **Authentication:** User registration, Argon2 password hashing, OAuth2 password-form login, and HS256 JWT Bearer tokens.
- **Authorization:** Active-account checks, `user` / `admin` roles, admin-only operations, and ownership isolation for projects and tasks.
- **Projects:** Create, list, retrieve, update, and delete projects; pagination and optional total-count metadata.
- **Tasks:** CRUD operations, status/priority filters, escaped case-insensitive title search, deadline filters, deterministic sorting, and pagination.
- **Analytics:** Project task statistics, including status/priority breakdowns and completion rate.
- **Database:** PostgreSQL, SQLAlchemy ORM, Alembic migrations, indexed ownership foreign keys, and cascading task deletion.
- **Operational readiness:** `/health` and database-aware `/ready` endpoints; structured JSON HTTP logs with request IDs and request durations.
- **Security hardening:** Per-client login rate limiting, safe generic 500 responses, selected security response headers, restricted CORS origins, and development/production configuration.
- **Developer tooling:** Docker Compose, Ruff, pytest with branch coverage, and a GitHub Actions CI workflow.

## Technology Stack

| Area | Technologies |
| --- | --- |
| Language and API | Python 3.12, FastAPI, Uvicorn |
| Validation and settings | Pydantic, Pydantic Settings, `EmailStr` |
| Database | PostgreSQL, SQLAlchemy 2.0, Psycopg 3, Alembic |
| Authentication | PyJWT, `pwdlib` (Argon2), OAuth2 password form, `python-multipart` |
| Testing | pytest, pytest-cov, FastAPI `TestClient` / HTTPX, isolated SQLite, `unittest.mock` |
| Quality | Ruff |
| Containers | Docker, Docker Compose |
| Automation | GitHub Actions |
| Logging | Python `logging` with a JSON formatter |

## Architecture

The application separates HTTP handling, validation, authorization, business rules, and persistence:

```text
HTTP request
    |
    v
FastAPI middleware (request ID, logging, security headers, CORS)
    |
    v
API router --> authentication / authorization dependencies
    |
    v
Pydantic validation --> service layer --> SQLAlchemy session --> PostgreSQL
    |
    v
Validated response (+ relevant HTTP response headers)
```

Most application endpoints are versioned under `/api/v1`. Database sessions are provided using FastAPI dependency injection. Authenticated resource queries are scoped to the current user or an owned project.

## Getting Started with Docker

**Prerequisites:** Docker Desktop with Docker Compose, and Git. The commands below use **Windows PowerShell** and explicitly call `docker.exe`.

### 1. Clone and configure

```powershell
git clone https://github.com/yarendmr/taskflow-api.git
cd taskflow-api
Copy-Item .env.example .env
```

Edit the local `.env` file and replace the placeholder database password and JWT signing secret. For example:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=taskflow_db
DB_USER=taskflow_user
DB_PASSWORD=replace_with_a_strong_database_password
JWT_SECRET_KEY=replace_with_a_secure_random_secret
ACCESS_TOKEN_EXPIRE_MINUTES=30
APP_ENV=development
CORS_ORIGINS=[]
```

Generate a strong JWT secret locally:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

**Never commit `.env`, access tokens, or real database credentials.** The example above contains placeholders only. The Compose API service overrides `DB_HOST` to `db` and `DB_PORT` to `5432` for inter-container connections; the `DB_*` values for database name, username, and password are also used to configure the PostgreSQL service.

### 2. Build and launch

```powershell
docker.exe compose up -d --build
docker.exe compose ps
```

Docker Compose starts PostgreSQL with a health check, then starts the API. The API startup command applies migrations with `alembic upgrade head` before launching Uvicorn. The configured API port is bound to **127.0.0.1:8001** on the host.

### 3. Verify the services

```powershell
curl.exe -i http://127.0.0.1:8001/health
curl.exe -i http://127.0.0.1:8001/ready
docker.exe compose logs --tail 30 api
```

Expected healthy responses:

```json
{"status":"healthy"}
```

```json
{"status":"ready"}
```

`/ready` returns HTTP `503` if its database query cannot complete successfully. The API may need a short moment after container startup before it responds to requests.

**Local Docker URLs (development environment):**

- API: `http://127.0.0.1:8001`
- Swagger UI: `http://127.0.0.1:8001/docs`
- OpenAPI: `http://127.0.0.1:8001/openapi.json`

Useful commands:

```powershell
docker.exe compose up -d --build api   # Rebuild/restart API after code changes
docker.exe compose logs -f api        # Follow API output
docker.exe compose exec api alembic current
docker.exe compose down               # Stop containers; retain named DB volume
```

> **Data safety:** Do not run `docker.exe compose down -v` unless you intentionally want to delete the Compose-managed PostgreSQL volume and its data.

## Local Development

**Prerequisites:** Python 3.12, PostgreSQL, and Git.

```powershell
git clone https://github.com/yarendmr/taskflow-api.git
cd taskflow-api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Create the PostgreSQL database and dedicated database user specified by your `.env`, with sufficient permissions for Alembic migrations. Keep `DB_HOST=localhost` and the appropriate local PostgreSQL port for this mode. Generate and set `JWT_SECRET_KEY` as shown above.

Apply migrations, then start the development server:

```powershell
python -m alembic upgrade head
python -m alembic current
python -m uvicorn app.main:app --reload
```

The local development server defaults to `http://127.0.0.1:8000`. Swagger UI and OpenAPI are available at `/docs` and `/openapi.json` when `APP_ENV=development`.

The `--reload` flag is for development only. Running the local Uvicorn server and Docker simultaneously is possible because they use different host ports (8000 and 8001), provided both are configured correctly.

## Environment Configuration

Pydantic Settings reads environment variables and the local `.env` file.

| Variable | Purpose | Default / note |
| --- | --- | --- |
| `DB_HOST` | PostgreSQL hostname | `localhost`; overridden with `db` for Docker API |
| `DB_PORT` | PostgreSQL port | `5432` |
| `DB_NAME` | Database name | `taskflow_db` |
| `DB_USER` | Database username | `taskflow_user` |
| `DB_PASSWORD` | Database password | **Required; secret** |
| `JWT_SECRET_KEY` | HS256 JWT signing secret | **Required; secret** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT expiry | `30` (allowed: 1–1440) |
| `APP_ENV` | Environment | `development` or `production`; default `development` |
| `CORS_ORIGINS` | Browser origin allowlist | Empty list by default; JSON array in `.env` |

Example for a future frontend:

```dotenv
CORS_ORIGINS='["http://localhost:5173"]'
```

Do not add arbitrary sites or use a wildcard origin unless it is justified by the deployment design. CORS controls browser cross-origin access; it **does not replace authentication or authorization**.

When `APP_ENV=production`, FastAPI is configured with `debug=False`, and `/docs`, `/redoc`, and `/openapi.json` are disabled. This alone does **not** make the deployment production-ready: TLS, reverse-proxy configuration, secret management, and operational security still require attention.

## API Reference

The following endpoints use JSON request/response bodies unless otherwise noted. Paths containing `{project_id}`, `{task_id}`, or `{user_id}` require real resource identifiers.

| Method | Endpoint | Purpose | Access |
| --- | --- | --- | --- |
| `GET` | `/` | Root / API information | Public |
| `GET` | `/health` | Application liveness | Public |
| `GET` | `/ready` | Database readiness | Public |
| `POST` | `/api/v1/auth/register` | Register an account | Public |
| `POST` | `/api/v1/auth/login` | Get a JWT access token | Public; rate limited |
| `GET` | `/api/v1/users/me` | Current user profile | Authenticated |
| `PATCH` | `/api/v1/users/me` | Update profile name | Authenticated |
| `GET` | `/api/v1/admin/stats` | User statistics | Admin |
| `GET` | `/api/v1/admin/users` | List users (paginated) | Admin |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | Activate/deactivate non-admin user | Admin |
| `POST` | `/api/v1/projects` | Create a project | Authenticated |
| `GET` | `/api/v1/projects` | List owned projects | Authenticated |
| `GET` | `/api/v1/projects/{project_id}` | Retrieve a project | Owner |
| `PATCH` | `/api/v1/projects/{project_id}` | Update a project | Owner |
| `DELETE` | `/api/v1/projects/{project_id}` | Delete a project | Owner |
| `POST` | `/api/v1/projects/{project_id}/tasks` | Create a task | Project owner |
| `GET` | `/api/v1/projects/{project_id}/tasks` | List/filter/sort tasks | Project owner |
| `GET` | `/api/v1/projects/{project_id}/tasks/stats` | Task statistics | Project owner |
| `GET` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Retrieve a task | Project owner |
| `PATCH` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Update a task | Project owner |
| `DELETE` | `/api/v1/projects/{project_id}/tasks/{task_id}` | Delete a task | Project owner |
| `GET` | `/docs`, `/redoc`, `/openapi.json` | Interactive docs / schema | Development only |

### Register

```http
POST /api/v1/auth/register
Content-Type: application/json
```

```json
{
  "email": "testuser@example.com",
  "password": "SecurePass123!"
}
```

Registration returns `201 Created` with a `UserResponse` (including ID, email, optional full name, role, activation state, and timestamp), **never** the password or password hash. Invalid input returns `422`; duplicate email addresses return `409`. Passwords must satisfy the configured schema (8–128 characters). Public registrations are assigned the `user` role.

### Log in

```http
POST /api/v1/auth/login
Content-Type: application/x-www-form-urlencoded
```

The form fields are `username` (registered email address) and `password`. On success:

```json
{
  "access_token": "<signed-jwt-access-token>",
  "token_type": "bearer"
}
```

Incorrect credentials or inactive accounts return `401 Unauthorized`. The login endpoint is limited to **five requests per client IP in a rolling 60-second window**; exceeding the limit returns `429 Too Many Requests` and a `Retry-After` response header. Both successful and failed login attempts count toward the limit.

### Use a protected endpoint

```http
GET /api/v1/users/me
Authorization: Bearer <signed-jwt-access-token>
```

The current user's ID is derived from the validated JWT and verified against the database. An inactive user is denied even if they hold an otherwise valid, unexpired token.

### Create a project

```http
POST /api/v1/projects
Authorization: Bearer <signed-jwt-access-token>
Content-Type: application/json
```

```json
{
  "name": "TaskFlow Backend",
  "description": "Implement backend features and tests"
}
```

Projects have statuses `active`, `completed`, and `archived`; the default is `active`. The API derives `owner_id` from the authenticated user. Project updates use `PATCH` and may change only allowed fields. Deleting a project returns `204 No Content` and removes its related tasks via database cascade.

### Create a task

```http
POST /api/v1/projects/1/tasks
Authorization: Bearer <signed-jwt-access-token>
Content-Type: application/json
```

```json
{
  "title": "Write JWT tests",
  "description": "Add coverage for security edge cases",
  "priority": "high",
  "due_date": "2026-12-15T18:00:00+03:00"
}
```

Task statuses are `todo`, `in_progress`, and `done` (default `todo`); priorities are `low`, `medium`, and `high` (default `medium`). Dates must include timezone information when supplied. Task updates use `PATCH`; the `project_id` is controlled by the URL, not by mutable request-body data.

### Task statistics

```http
GET /api/v1/projects/1/tasks/stats
Authorization: Bearer <signed-jwt-access-token>
```

Illustrative response:

```json
{
  "project_id": 1,
  "total_tasks": 5,
  "todo_tasks": 2,
  "in_progress_tasks": 1,
  "done_tasks": 2,
  "low_priority_tasks": 2,
  "medium_priority_tasks": 1,
  "high_priority_tasks": 2,
  "completion_rate": 40.0
}
```

Counts are calculated for all tasks in the owned project using a SQL aggregation query. `completion_rate` is the percentage of completed tasks, rounded to two decimal places; an empty project returns zero counts and `0.0` completion rate. The `/stats` route is registered before `/{task_id}`.

## Pagination, Filtering, and Sorting

### Projects

```http
GET /api/v1/projects?offset=20&limit=20&include_total=true
Authorization: Bearer <signed-jwt-access-token>
```

- `offset`: integer, minimum `0` (default `0`).
- `limit`: integer, `1`–`100` (default `20`).
- `include_total`: boolean (default `false`). When `true`, the response includes **`X-Total-Count`**, the number of projects belonging to the authenticated user, independently of `offset`/`limit`.
- The JSON body remains an array of project records. Sorting is by project ID.

### Tasks

```http
GET /api/v1/projects/1/tasks?status=todo&priority=high&search=jwt&sort_by=due_date&sort_order=asc&offset=0&limit=10&include_total=true
Authorization: Bearer <signed-jwt-access-token>
```

| Query parameter | Supported values | Default |
| --- | --- | --- |
| `status` | `todo`, `in_progress`, `done` | No filter |
| `priority` | `low`, `medium`, `high` | No filter |
| `search` | Nonempty, trimmed title substring (1–100 characters) | No filter |
| `deadline` | `overdue`, `due_soon`, `no_due_date` | No filter |
| `sort_by` | `id`, `created_at`, `title`, `priority`, `due_date` | `id` |
| `sort_order` | `asc`, `desc` | `asc` |
| `offset` | Integer `>= 0` | `0` |
| `limit` | Integer `1`–`100` | `20` |
| `include_total` | Boolean | `false` |

Filters use **AND** logic. Filtering happens in SQL before deterministic ordering, `OFFSET`, and `LIMIT`. Title search is case-insensitive, and SQL wildcard characters such as `%` and `_` are escaped as literals. Priority sorting uses `low → medium → high`; ties are resolved by task ID. `sort_by=due_date` places null deadlines last in both directions.

Deadline filter meanings (evaluated against the current UTC time):

- `overdue`: due date is earlier than now and task status is not `done`.
- `due_soon`: due date is between now and the next seven days (inclusive) and status is not `done`.
- `no_due_date`: due date is null, regardless of status.

When `include_total=true`, the `X-Total-Count` response header contains the **filtered total count before pagination** (not just the number returned on this page). Without that flag, no additional count query is requested. Both project and task count queries enforce resource ownership.

Example:

```http
GET /api/v1/projects/1/tasks?status=done&limit=10&offset=10&include_total=true
```

If 27 tasks match, the API returns at most 10 tasks in the response body and includes:

```http
X-Total-Count: 27
```

The total number of pages is `ceil(total / limit)`. The total count reflects the query at execution time; concurrent changes may alter the next result page. Deep offset pagination may be less efficient for very large datasets; cursor-based pagination is a possible future improvement.

For approved browser origins, `X-Total-Count`, `X-Request-ID`, and `Retry-After` are included in CORS-exposed response headers.

## Authentication and Security

### Identity and access controls

- Argon2 password hashing with `pwdlib` (no plaintext password storage).
- Signed HS256 JWT access tokens; signature, expiration, required claims, token type, and account identity are validated.
- Reusable current-user and admin-only dependencies.
- New accounts have `user` role; public registration cannot elevate privileges.
- Admin endpoints require the `admin` role, and account activation/deactivation is limited to non-admin users.
- Project and task operations verify ownership and respond with `404` for inaccessible resources rather than disclosing their existence.
- Profile and resource schemas reject unapproved changes to security-sensitive fields.

**Admin provisioning:** The project does not yet include a secure admin-provisioning command/API. Administrator functionality is exercised using test-only admin accounts. Do not manually modify production roles as a substitute for a reviewed provisioning workflow.

### Login rate limiting

The login endpoint uses an in-process **sliding-window limiter** (five requests / 60 seconds per client address). It uses a thread-safe counter and responds with `429` plus `Retry-After` when the limit is reached. Inactive-client entries are periodically removed on subsequent requests.

**Scope and limitations:** Counters are held in the memory of one API process. They are reset on restart and are **not shared across multiple workers/replicas**; many distinct client addresses can still consume memory. This is an initial protective control, not a distributed abuse-prevention system or an account lockout policy. A trusted reverse proxy/client-IP configuration and a shared limiter (for example, Redis) are needed for higher-scale deployments. The implementation does not blindly trust a client-provided `X-Forwarded-For` header.

### HTTP response security

The application sends the following headers on handled HTTP responses:

| Header | Value / behavior |
| --- | --- |
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `no-referrer` |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` |
| `X-Request-ID` | Unique identifier for correlation with logs |

Unhandled errors are returned with a generic `500` message rather than the underlying exception text. CORS uses an explicit origin allowlist, permits documented HTTP methods and headers, and does not enable cross-origin browser credentials. HSTS and a strict Content Security Policy have **not** yet been configured; they should be designed alongside HTTPS and Swagger UI requirements.

**Security reminder:** CORS and HTTP headers provide defense in depth. They do not replace server-side authentication, authorization, HTTPS, secret rotation, or deployment hardening. JWT payloads are signed, **not encrypted**; never put credentials or secrets inside claims.

### Common HTTP responses

| Status | Example use |
| --- | --- |
| `200` / `201` / `204` | Successful read/update, creation, or deletion |
| `401 Unauthorized` | Missing/invalid JWT, incorrect credentials, inactive account |
| `403 Forbidden` | Authenticated user lacks administrator privileges |
| `404 Not Found` | Missing or inaccessible project/task/user resource |
| `409 Conflict` | Duplicate email address |
| `422 Unprocessable Content` | Invalid request data or query parameter |
| `429 Too Many Requests` | Login rate limit reached |
| `500 Internal Server Error` | Unexpected error with a safe response |
| `503 Service Unavailable` | Database readiness check failed |

## Health Checks and Observability

### Liveness and readiness

- `GET /health`: confirms the web application can respond; returns `{"status":"healthy"}`.
- `GET /ready`: executes a lightweight `SELECT 1` through the database session. Returns `{"status":"ready"}` on success, or HTTP `503` if the query fails.

These endpoints serve different purposes: a live API process is not necessarily ready to use its database.

### Structured HTTP request logs

A JSON formatter emits request lifecycle records via the `taskflow` logger to standard output, suitable for inspection with Docker Compose logs:

```json
{"timestamp":"2026-11-30T20:24:31.233288Z","level":"INFO","event":"http_request_completed","request_id":"5ebe4c20b6eb4463af7b18fff4fe5c13","method":"GET","path":"/health","status_code":200,"duration_ms":6.23}
```

Records include the UTC timestamp, event, unique request ID, method, route template where available, status, and duration in milliseconds. Sensitive request bodies, bearer tokens, and query strings are not intentionally included in the custom structured request logs. Unmatched routes use a generic path marker. Unexpected errors use a failed-request event and are returned to clients without exposing internal exception messages.

The Docker Uvicorn command disables its default access log (`--no-access-log`) to avoid duplicate, potentially sensitive URL logging. Uvicorn startup and Alembic migration messages may still be plain text. Do not place secrets in application log messages.

## Testing and Code Quality

### Run tests

The suite uses isolated in-memory SQLite databases with foreign keys enabled, HTTP `TestClient`, dependency overrides, controlled clocks, and mocks for targeted failure cases. Normal API tests do not modify the development PostgreSQL database.

```powershell
python -m pytest -q
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=100
```

The most recent locally supplied result (November 30, 2026):

```text
221 passed, 1 warning
TOTAL    750 statements    0 missed    136 branches    0 partial    100%
Required test coverage of 100% reached. Total coverage: 100.00%
```

The warning was present in the test report and has not yet been classified here. Passing tests and complete code coverage do **not** mean every failure mode or PostgreSQL-specific behavior has been tested.

### Focused tests

```powershell
python -m pytest tests/test_auth.py tests/test_login.py -v
python -m pytest tests/test_projects.py tests/test_tasks.py -v
python -m pytest tests/test_readiness.py tests/test_logging.py -v
python -m pytest tests/test_rate_limiter.py tests/test_login_rate_limit.py -v
python -m pytest tests/test_api_security.py tests/test_error_handling.py -v
python -m pytest tests/test_pagination_metadata.py -v
```

Coverage spans registration/login, JWT and RBAC, profile validation, CRUD ownership boundaries, filtering/sorting, deadline behavior, statistics, readiness, structured logging, safe error handling, rate limiting, CORS/security headers, production documentation settings, and pagination totals.

### Ruff

Ruff is used for lint checks:

```powershell
python -m pip install ruff
python -m ruff check app tests
```

Repository-specific rules are stored in `ruff.toml`. A green lint check indicates the checked code meets the configured rules; it does not imply a security audit.

## Continuous Integration

The repository contains `.github/workflows/ci.yml`, configured for **pushes and pull requests targeting `main`**. The workflow:

1. Checks out the source.
2. Sets up Python 3.12 with pip caching.
3. Installs application/test dependencies and Ruff.
4. Runs Ruff against `app` and `tests`.
5. Runs pytest with statement + branch coverage and a **100% minimum coverage threshold**.

**Verification status:** The equivalent quality checks have passed locally. The GitHub-hosted workflow will be validated after the pending local changes are committed and pushed; a locally passing run is not evidence that GitHub Actions has already executed successfully.

## Database Design and Migrations

### Data model

```text
users (1) ---- (many) projects (1) ---- (many) tasks
                     owner_id                 project_id
```

| Table | Important fields | Notes |
| --- | --- | --- |
| `users` | `id`, unique `email`, `hashed_password`, `full_name`, `role`, `is_active`, `created_at` | Accounts and permissions |
| `projects` | `id`, `name`, `description`, `status`, `owner_id`, `created_at` | `owner_id` references users; indexed |
| `tasks` | `id`, `project_id`, `title`, `description`, `status`, `priority`, `due_date`, `created_at` | `project_id` references projects; indexed, `ON DELETE CASCADE` |

The `projects.owner_id` and `tasks.project_id` indexes have been verified against the Docker PostgreSQL database as `ix_projects_owner_id` and `ix_tasks_project_id`. SQLAlchemy query composition applies filters and stable sorting before pagination. Appropriate indexes can help query execution, but actual performance should be measured using PostgreSQL execution plans and realistic data volumes.

### Alembic revision history

| Revision | Change |
| --- | --- |
| `b50570e674cd` | Create `users` table |
| `e9e1baaf2074` | Add user profile and role fields |
| `3ef95812025f` | Create `projects` table |
| `94f69fd864b7` | Create `tasks` table with cascading foreign key |

**Current migration head:** `94f69fd864b7`. Logging, rate limiting, security headers, and count metadata do not introduce new database tables or require additional migrations.

```powershell
python -m alembic upgrade head
python -m alembic current
python -m alembic check
```

## Project Structure

```text
taskflow-api/
├── .github/
│   └── workflows/
│       └── ci.yml
├── alembic/
│   ├── versions/
│   └── env.py
├── app/
│   ├── api/
│   │   ├── deps.py
│   │   └── v1/routers/
│   │       ├── admin.py
│   │       ├── auth.py
│   │       ├── projects.py
│   │       ├── system.py
│   │       ├── tasks.py
│   │       └── users.py
│   ├── core/
│   │   ├── config.py
│   │   ├── jwt.py
│   │   ├── logging_config.py
│   │   ├── rate_limiter.py
│   │   ├── security.py
│   │   └── security_headers.py
│   ├── db/
│   │   ├── base.py
│   │   └── session.py
│   ├── models/
│   │   ├── project.py
│   │   ├── task.py
│   │   └── user.py
│   ├── schemas/
│   │   ├── admin.py
│   │   ├── project.py
│   │   ├── task.py
│   │   ├── token.py
│   │   └── user.py
│   ├── services/
│   │   ├── admin_service.py
│   │   ├── auth_service.py
│   │   ├── health_service.py
│   │   ├── project_service.py
│   │   ├── task_service.py
│   │   └── user_service.py
│   └── main.py
├── tests/
│   ├── conftest.py
│   ├── test_admin.py
│   ├── test_api_security.py
│   ├── test_auth.py
│   ├── test_edge_cases.py
│   ├── test_error_handling.py
│   ├── test_jwt.py
│   ├── test_logging.py
│   ├── test_login.py
│   ├── test_login_rate_limit.py
│   ├── test_main.py
│   ├── test_pagination_metadata.py
│   ├── test_profile.py
│   ├── test_projects.py
│   ├── test_rate_limiter.py
│   ├── test_readiness.py
│   ├── test_security.py
│   └── test_tasks.py
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── alembic.ini
├── compose.yaml
├── requirements.txt
├── ruff.toml
└── README.md
```

Files such as `__init__.py`, local `.env`, generated test caches, and migration filenames are abbreviated or omitted for readability.

## Limitations and Roadmap

The project is suitable for incremental learning, demonstrations, and a backend portfolio. It is **not yet a fully hardened production service**.

### Implemented

- [x] FastAPI router/service/schema architecture and database configuration
- [x] User registration, secure password hashes, JWT authentication, and basic admin RBAC
- [x] Ownership-protected project and task CRUD with cascade deletion
- [x] Task search, filters, sorting, statistics, and deadline handling
- [x] SQL pagination and optional per-owner/per-filter `X-Total-Count`
- [x] PostgreSQL/Alembic, indexed foreign keys, and Docker Compose
- [x] Readiness check, structured logging, request IDs, and safe error responses
- [x] In-process login rate limiting, CORS allowlist, and selected HTTP security headers
- [x] Ruff linting, automated tests, and GitHub Actions workflow configuration

### Next improvements

- [ ] PostgreSQL-specific integration tests, query-plan analysis, and realistic performance measurements
- [ ] Review remaining test warning and complete a focused security/deployment review
- [ ] Secure administrator provisioning and operational secret management
- [ ] Trusted reverse-proxy/HTTPS configuration, HSTS/CSP evaluation, and production deployment hardening
- [ ] Distributed rate limiting and a defined account-abuse response strategy for multi-instance deployments
- [ ] Additional documentation, CI verification on GitHub, and deployment validation
- [ ] Optional future features: task assignment, team membership, and cursor-based pagination at scale

## License

No license has been selected yet. Unless a license is added, do not assume the repository is licensed for unrestricted reuse.