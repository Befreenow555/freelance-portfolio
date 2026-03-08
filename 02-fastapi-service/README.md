# Invoice API — FastAPI Microservice

A production-ready invoice management API with JWT authentication, client management, and financial summaries.

## Features

- **JWT Authentication** — Register, login, token-based access control
- **Client Management** — CRUD for your business clients
- **Invoice System** — Create, track, and manage invoices with status workflow (draft → sent → paid/overdue)
- **Financial Summary** — Total invoiced, paid, pending, overdue at a glance
- **Auto-generated docs** — Swagger UI at `/docs`, ReDoc at `/redoc`
- **SQLite persistence** — Zero-config database, works anywhere

## Tech Stack

- Python 3.11+ / FastAPI / Uvicorn
- SQLAlchemy ORM with relationship modeling
- PyJWT for authentication
- Pydantic v2 for validation
- SQLite (swap to PostgreSQL for production)

## Setup

```bash
pip install fastapi uvicorn sqlalchemy pyjwt pydantic[email]
uvicorn main:app --reload --port 8080
```

Then visit `http://localhost:8080/docs` for interactive API documentation.

## API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | /auth/register | No | Create account |
| POST | /auth/login | No | Get JWT token |
| POST | /clients | Yes | Add a client |
| GET | /clients | Yes | List your clients |
| POST | /invoices | Yes | Create an invoice |
| GET | /invoices | Yes | List invoices (filterable by status) |
| PATCH | /invoices/{id} | Yes | Update invoice status |
| GET | /invoices/summary | Yes | Financial dashboard |

## Architecture

```
main.py
├── Models (SQLAlchemy ORM)
├── Schemas (Pydantic validation)
├── Auth Layer (JWT creation/verification)
├── Dependency Injection (DB sessions, current user)
└── Endpoints (grouped by resource)
```

Single-file for clarity — in production, split into `models/`, `routes/`, `services/` packages.
