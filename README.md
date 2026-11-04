# Smart Electricity Billing & Management System

[![Backend tests](https://github.com/zanamarmani/SEBMS-Final/actions/workflows/backend-tests.yml/badge.svg?branch=master)](https://github.com/zanamarmani/SEBMS-Final/actions/workflows/backend-tests.yml)

A Django REST backend and Next.js frontend for electricity billing and operational workflows. The project separates consumer, meter-reading, office-staff, billing, payment, and user-management responsibilities into application modules.

## Features

- JWT login, token refresh, logout, and current-user APIs
- Role-specific workflows for consumers, meter readers, office staff, and SDO users
- Slab-based electricity bill calculations using decimal arithmetic
- Celery tasks for monthly bill generation
- Billing and payment APIs
- Next.js frontend built with React and TypeScript
- Automated tests for authentication, billing, consumers, meter readings, payments, tariffs, and access control

## Technology stack

| Layer | Technologies |
| --- | --- |
| API | Python, Django, Django REST Framework |
| Authentication | Simple JWT |
| Background processing | Celery, Redis |
| Database support | PostgreSQL |
| Frontend | Next.js, React, TypeScript |
| Tests | pytest; development dependencies in requirements-dev.txt |

## Architecture

The frontend calls the Django REST API. Django application modules handle validation, permissions, and persistence. Billing calculation logic is separated into `core/services/billing.py`, while monthly generation runs through Celery in `bill/tasks.py`. Redis supports the background-task configuration.

| Path | Responsibility |
| --- | --- |
| `SEBMS/` | Django project configuration and root URLs |
| `users/` | Authentication and user management |
| `consumer/` | Consumer workflows |
| `meterreader/` | Meter-reading workflows |
| `officestaff/` and `SDO/` | Staff workflows |
| `bill/` | Billing APIs and generation tasks |
| `core/` | Shared backend logic, including billing calculations |
| `payment/` | Payment workflows |
| `frontend/` | Next.js application |
| `tests/` | Automated backend tests |

## Billing design

- Slab calculations use `Decimal` arithmetic rather than binary floating-point money calculations.
- The billing service defines four usage bands: the first 100 units, the next 100, the next 100, and remaining units.
- The calculation includes a 15-day due period and a 10% late fee.
- Monthly generation uses background tasks with retry and execution-time limits.
- Transactional generation, per-meter row locks, and meter/month uniqueness support consistent bill generation.

These describe implementation rules, not measured production performance.

## API overview

The API is mounted under `/api/v1/`.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/auth/login/` | Obtain authentication tokens |
| POST | `/api/v1/auth/refresh/` | Refresh an access token |
| POST | `/api/v1/auth/logout/` | Logout/token handling |
| GET | `/api/v1/auth/me/` | Read the authenticated user |
| POST | `/api/v1/bills/generate/` | Request bill generation; office-staff permission required |

Additional route groups cover users, consumers, meter readers, bills, payments, office staff, and SDO operations. See [copy-paste requests and sample error responses](docs/api-examples.md) and the [OpenAPI subset](docs/openapi.json) for five documented endpoints. This is a source-reviewed subset, not complete route coverage. `SEBMS/urls.py` and application URL files remain the full route inventory.

## Local development

### Prerequisites

- Python 3.12 (Render configuration pins 3.12.10); install versions from `requirements.txt`
- Node.js 22 LTS is the suggested local baseline; this README does not claim a newly verified frontend build. Dependencies remain defined by `frontend/package.json` and its lockfile.
- PostgreSQL and Redis configured for your local environment

### Backend

```bash
git clone https://github.com/zanamarmani/SEBMS-Final.git
cd SEBMS-Final
python -m venv .venv
```

Activate the environment using the command for your shell:

```bash
# Linux / macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and configure the database, Redis, email, authentication, and frontend-origin settings required for your environment. Use the variable names in the supplied example and the Django settings as the source of truth.

With the required services running:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Start a worker in a second terminal, with the same virtual environment and `.env`:

```bash
celery -A SEBMS worker --loglevel=info
```

On Windows, use `celery -A SEBMS worker --pool=solo --loglevel=info` for local development. Submit the shared monthly-generation task explicitly:

```bash
celery -A SEBMS call bill.tasks.generate_monthly_bills
```

`celery -A SEBMS beat --loglevel=info` starts the scheduler if you configure a schedule. Running beat by itself does not create a monthly schedule. The current `/bills/generate/` API runs the generation service synchronously and returns counters, not a background job ID.

### Frontend

```bash
cd frontend
npm ci
npm run dev
```

Configure the frontend API URL to match the backend. Consult `frontend/package.json` for the available build and startup scripts.

## Tests

From the repository root, with the backend environment active:

```bash
pip install -r requirements-dev.txt
pytest
```

See `pytest.ini` and `tests/` for test configuration and coverage areas. Test results depend on the current revision and local service configuration; no passing-test count or coverage percentage is asserted here.

## Project scope

This repository demonstrates electricity-billing application design, role-specific APIs, background processing, and frontend integration. A tracked SQLite database is not required as a substitute for configuring a clean local database. Use synthetic development data and environment-specific configuration.

## Reproducible concurrency result

The PostgreSQL-only test `tests/test_billing_concurrency.py` locks a meter row, starts two authenticated billing API requests on separate database connections, verifies both requests are waiting on a PostgreSQL lock, and then releases it. Both requests must return 200; together they create exactly one meter/month bill with 200 units and a Decimal amount of 700.00 using synthetic tariff data. This verifies this specific concurrent generation scenario, not arbitrary distributed failures.

CI environment: Python 3.12, PostgreSQL 16 on Ubuntu; Celery eager mode and mock payment configuration. Run after configuring the local PostgreSQL environment described above:

```bash
pytest tests/test_billing_concurrency.py -v
pytest
```

SQLite skips the concurrency test and is not accepted as row-lock evidence. The Actions workflow runs the full suite on PostgreSQL and publishes test totals in its summary.
