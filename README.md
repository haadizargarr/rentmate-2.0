# RentMate 2.0 — Rental & Roommate Management Platform

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12%20%7C%203.14-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-red?logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2.10+-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4+-38B2AC?logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-412991?logo=openai&logoColor=white)](https://openai.com/)
[![Ruff](https://img.shields.io/badge/Code_Style-Ruff_Clean-black)](https://github.com/astral-sh/ruff)
[![MyPy](https://img.shields.io/badge/Type_Check-MyPy_Clean-brightgreen)](https://mypy-lang.org/)
[![Tests](https://img.shields.io/badge/Tests-Pytest%20%2B%20Node%20Unit-success)]()

RentMate 2.0 is a multi-tenant rental property and roommate management SaaS platform. Designed for property owners, property managers, tenants, and co-living roommates, RentMate bridges end-to-end lease administration, rent collection, shared expense splitting, and maintenance tracking with an AI integration suite and multi-tenant workspace isolation.

---

## Table of Contents

- [Architectural Overview](#architectural-overview)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Requirements & Prerequisites](#system-requirements--prerequisites)
- [Local Setup & Installation](#local-setup--installation)
- [Environment Configuration](#environment-configuration)
- [Database Migrations](#database-migrations)
- [Running the Application](#running-the-application)
- [Running Automated Tests](#running-automated-tests)
- [Security, RBAC & Isolation Principles](#security-rbac--isolation-principles)
- [AI Assistants Suite](#ai-assistants-suite)
- [Portfolio & Demo Walkthrough Guide](#portfolio--demo-walkthrough-guide)
- [Project Directory Layout](#project-directory-layout)
- [License](#license)

---

## Architectural Overview

RentMate 2.0 follows a modular SaaS architecture:

```text
┌────────────────────────────────────────────────────────────────────────┐
│                   Frontend (SPA - ES6 Modules)                         │
│  Tailwind CSS UI ── Glassmorphism Dashboard ── Unified API Client      │
│  Properties  •  Tenants  •  Households  •  Finance  •  Expenses        │
│  Maintenance •  Documents • Analytics  •  AI Assistants (1-4)          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP / REST / JSON (JWT Auth)
┌───────────────────────────────────▼────────────────────────────────────┐
│                  Backend (FastAPI Application)                         │
│  FastAPI Router (v1) ── Dependency Injection ── RBAC Authorization     │
│  Multi-Tenant Context (Workspace Isolation, Support Session Elevation)│
│  Services Layer (Business Logic, Expense Math, AI Providers)          │
│  Repositories (SQLAlchemy 2.x Declarative Models)                     │
└───────────────────┬───────────────────────────────┬────────────────────┘
                    │                               │
┌───────────────────▼────────────────┐  ┌───────────▼────────────────────┐
│      PostgreSQL (16+) Database     │  │     External AI Providers      │
│  Alembic Migrations (Head: o3p4)   │  │  OpenAI API (GPT-4o-mini)      │
│  UUID Keys, Foreign Keys, Indexes  │  │  Strict Schema Output Parser   │
└────────────────────────────────────┘  └────────────────────────────────┘
```

- **Backend:** High-performance asynchronous Python API built with **FastAPI**, **Pydantic v2**, and **SQLAlchemy 2.x**. Adheres to strict repository/service boundaries, multi-tenant workspace isolation, and fine-grained Role-Based Access Control (RBAC).
- **Frontend:** Lightweight, zero-build Single Page Application (SPA) using modern native **ES6 JavaScript Modules**, **Tailwind CSS**, and asynchronous fetch with dynamic reactive state management. The frontend is served directly by FastAPI at `/`.
- **Multi-Tenancy:** Complete customer data isolation through workspaces (`Workspace` and `WorkspaceMembership`). Platform Super Admin operations are isolated from customer portfolio data and require explicit, audited support sessions with cryptographic boundaries.
- **AI Core:** Decoupled provider abstraction pattern (`AIProvider` interface) ensuring runtime resilience, automated error handling, deterministic fallbacks, and strict read-only execution boundaries.

---

## Key Features

1. **Multi-Tenant Workspaces & Portfolio Management**
   - Independent customer workspaces with workspace switching.
   - Granular multi-tier real estate hierarchy: Properties -> Buildings -> Units -> Rooms -> Beds.
   - Scoped property manager assignments.
2. **Platform Super Admin & Support Sessions**
   - Dedicated platform administration console (`#superadmin`).
   - Audited, temporary, read-only-default support session elevation into customer workspaces.
3. **Tenancy & Lease Administration**
   - Tenant onboarding, active lease contracts, occupancy tracking, and date validation.
4. **Financial Ledger & Deposits**
   - Rent charges, partial/full payments, payment allocation, and security deposit refunds/retentions.
5. **Households & Shared Expenses**
   - Co-living groups, multi-payer expense splits (equal, percentage, fixed), debt calculation matrix, and settlements.
6. **Maintenance & Document Vault**
   - Work order tracking with priority tiers and notes.
   - Encrypted document storage with category tagging and verification audit trails.
7. **Role-Based Access Control (RBAC)**
   - 7 system roles (`admin`, `property_owner`, `property_manager`, `senior_property_manager`, `tenant`, `limited_tenant`, `roommate`).
   - 104 granular permissions covering 29 distinct modules.
8. **AI Assistants Suite**
   - 4 specialized assistants: Rental Listing Copywriter, Roommate Compatibility Matcher, Finance Advisor, and Rental Support Guide.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Backend Framework** | Python 3.11+, FastAPI 0.115+, Pydantic v2.10+, Starlette |
| **ORM & Database** | SQLAlchemy 2.x, Alembic, PostgreSQL 16+, Psycopg 3 |
| **Authentication & Security** | JWT (Jose), Passlib (Bcrypt), Argon2, Anti-IDOR Scoping, RBAC |
| **AI / LLM Integration** | OpenAI API (`gpt-4o-mini`), JSON Schema Validation, Fallback Engine |
| **Frontend Framework** | Native ES6 Modules (Vanilla JS), HTML5, Fetch API |
| **Styling & Design** | Tailwind CSS (CDN), Custom Glassmorphic Dark UI |
| **Testing & Quality** | Pytest, Pytest-Asyncio, Node.js Test Runner, Ruff, MyPy |

---

## System Requirements & Prerequisites

- **Python:** 3.11 or higher
- **Node.js:** 18 or higher (for frontend unit test suite)
- **PostgreSQL:** 15 or higher (local development uses `rentmate_dev`)
- **OpenAI API Key:** Optional (live AI generation; deterministic fallbacks execute when key is absent)

---

## Local Setup & Installation

### 1. Clone & Enter the Repository
```bash
cd "RENTAL & ROOMMATE MANAGEMENT PLATFORM"
```

### 2. Configure Python Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` (or `backend/.env`) and adjust the variables:
```bash
cp .env.example .env
```

Key environment settings:
```ini
APP_NAME=RentMate
APP_ENV=development
SECRET_KEY=generate-a-secure-random-secret
DATABASE_URL=postgresql+psycopg://haadiahmadzargar@/rentmate_dev?host=/tmp&port=5432
SCHEDULER_ENABLED=false
AI_ENABLED=true
AI_FALLBACK_ENABLED=true
OPENAI_API_KEY=sk-...
```

---

## Database Migrations

RentMate uses Alembic for database versioning. The migration chain includes 15 linear revisions:

```bash
# Check current migration head
venv/bin/alembic -c backend/alembic.ini current

# Inspect migration history
venv/bin/alembic -c backend/alembic.ini history

# Upgrade to latest revision (Head: o3p4q5r6s7t8)
venv/bin/alembic -c backend/alembic.ini upgrade head
```

---

## Running the Application

### Start the Application Server
```bash
source venv/bin/activate
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

FastAPI serves both backend API endpoints and mounts the frontend SPA:
- **Web Application:** `http://127.0.0.1:8000/`
- **Health Check:** `http://127.0.0.1:8000/health`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/api/docs`
- **ReDoc Documentation:** `http://127.0.0.1:8000/api/redoc`

---

## Running Automated Tests

RentMate features automated testing across backend and frontend components.

### 1. Backend Pytest Suite
```bash
venv/bin/pytest backend/tests/
```
*Note: Pytest tests execute hermetically using a temporary file-backed SQLite database fixture (`backend/tests/test_rentmate.db`), leaving development and staging databases untouched.*

### 2. Frontend Node.js Unit Suite (64 Passing Tests)
```bash
node --test frontend/tests/*.test.js
```

### 3. Code Quality & Static Analysis
```bash
# Ruff Linter Check (0 errors)
venv/bin/ruff check backend

# MyPy Static Type Check (98 source files, 0 errors)
venv/bin/mypy backend/app
```

---

## Security, RBAC & Isolation Principles

RentMate enforces strict defense-in-depth principles:

1. **Workspace Data Isolation:**
   - Every operational query enforces workspace filtering via `X-Workspace-ID` request headers.
2. **Platform Super Admin Boundaries:**
   - Super Admin accounts cannot silently view or modify customer records. Accessing customer workspaces requires an audited `SupportSession` with an explicit reason.
3. **Role-Based Access Control (RBAC):**
   - Endpoints require explicit role permissions via the `@require_roles(...)` and permission check dependencies.
4. **Anti-IDOR & Tenant Privacy:**
   - Financial inquiries and roommate matching strictly query records authorized for the authenticated user.
5. **Explicit Bilateral Consent:**
   - Roommate compatibility comparison requires both users to have independently toggled `consent_given=True`.
6. **Read-Only AI Boundaries:**
   - All AI endpoints are strictly analytical or draft-generators. They possess no database write, update, or delete privileges.
7. **Cross-Site Scripting (XSS) Sanitization:**
   - All dynamic text, AI responses, and user inputs are escaped before DOM injection.

---

## AI Assistants Suite

1. **AI Rental Listing Assistant** (`POST /api/v1/ai/listing/generate`)
   - Generates marketing copy and headlines from property attributes.
2. **AI Roommate Compatibility Assistant** (`POST /api/v1/ai/roommates/compatibility/compare`)
   - Evaluates living compatibility between consenting prospective roommates.
3. **AI Rental & Expense Assistant** (`POST /api/v1/ai/finance/ask`)
   - Natural-language financial assistant grounded in real rent and expense records.
4. **AI Rental Support Assistant** (`POST /api/v1/ai/support/ask`)
   - Intelligent, role-aware navigation and troubleshooting guide.

---

## Project Directory Layout

```text
.
├── backend/
│   ├── alembic.ini                  # Alembic database migration config
│   ├── requirements.txt             # Backend Python dependencies
│   ├── app/
│   │   ├── api/v1/                  # FastAPI REST endpoints
│   │   ├── core/                    # Config, security, database session
│   │   ├── models/                  # SQLAlchemy 2.x declarative models
│   │   ├── schemas/                 # Pydantic v2 data transfer schemas
│   │   ├── services/                # Business logic & AI provider abstractions
│   │   └── workers/                 # Background job scheduler
│   ├── migrations/versions/         # Alembic migration scripts (15 revisions)
│   └── tests/                       # Pytest test suite (Domain-oriented)
│       ├── test_analytics.py
│       ├── test_concurrency_and_integrity.py
│       ├── test_documents.py
│       ├── test_expenses.py
│       ├── test_finance.py
│       ├── test_financial_integrity.py
│       ├── test_maintenance.py
│       ├── test_notifications.py
│       ├── test_property_hierarchy.py
│       ├── test_scheduler.py
│       ├── test_settlements.py
│       ├── test_workspace_isolation.py
│       └── ...
├── frontend/
│   ├── index.html                   # Single Page Application container
│   ├── css/style.css                # Glassmorphic dark styling
│   ├── js/
│   │   ├── api/client.js            # Unified async HTTP client
│   │   ├── auth/auth.js             # Session & JWT token storage
│   │   ├── dashboard/dashboard.js   # Main workspace router & shell
│   │   └── ...                      # Modular feature components
│   └── tests/                       # Node.js frontend tests (64 tests)
│       ├── ai_finance.test.js
│       ├── ai_listing.test.js
│       ├── ai_support.test.js
│       ├── analytics.test.js
│       ├── auth_role.test.js
│       ├── client_extract.test.js
│       ├── hierarchy.test.js
│       ├── login_flow.test.js
│       ├── notification.test.js
│       ├── rbac_management.test.js
│       ├── roommate.test.js
│       └── user_management.test.js
├── docs/                            # Architectural & technical documentation
├── scripts/                         # Verification & testing scripts
└── README.md                        # Project documentation & portfolio guide
```

---

## License

This project is licensed under the MIT License.
