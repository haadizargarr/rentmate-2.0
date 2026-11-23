# RentMate 2.0 — Multi-Tenant Rental & Roommate Management Platform

RentMate 2.0 is a web application for managing rental properties, tenants, tenancies, payments, and shared household expenses. It includes separate workspaces for property owners and their teams, tenant portals, property management tools, and AI-assisted features. The application is built with FastAPI, PostgreSQL, SQLAlchemy, and JavaScript.

---

## Table of Contents

1. [The Problem RentMate Solves](#1-the-problem-rentmate-solves)
2. [Product Positioning & Target Customers](#2-product-positioning--target-customers)
3. [Key Platform Features](#3-key-platform-features)
4. [AI Intelligence Suite](#4-ai-intelligence-suite)
5. [Multi-Tenant SaaS Architecture Overview](#5-multi-tenant-saas-architecture-overview)
6. [User Roles & Permissions Matrix](#6-user-roles--permissions-matrix)
7. [Technology Stack](#7-technology-stack)
8. [System Architecture Diagram](#8-system-architecture-diagram)
9. [Database Overview & Entity Relationships](#9-database-overview--entity-relationships)
10. [Security, Isolation & Anti-IDOR Protections](#10-security-isolation--anti-idor-protections)
11. [Automated Testing & Verification](#11-automated-testing--verification)
12. [Visual Walkthrough & Screenshots](#12-visual-walkthrough--screenshots)
13. [Installation Prerequisites](#13-installation-prerequisites)
14. [Local Setup Instructions (macOS / Linux)](#14-local-setup-instructions-macos--linux)
15. [Environment Configuration](#15-environment-configuration)
16. [Database Migrations](#16-database-migrations)
17. [Running the Application](#17-running-the-application)
18. [Stopping, Restarting & Data Persistence](#18-stopping-restarting--data-persistence)
19. [API Documentation (Swagger UI & ReDoc)](#19-api-documentation-swagger-ui--redoc)
20. [Project Directory Layout](#20-project-directory-layout)
21. [Current Technical Debt & Production Requirements](#21-current-technical-debt--production-requirements)
22. [Engineering Roadmap](#22-engineering-roadmap)
23. [About the Author](#23-about-the-author)
24. [License](#24-license)

---

## 1. The Problem RentMate Solves

Traditional property management software is designed around single-tenant monolithic architectures or static apartment leases. These legacy systems fail modern real estate operators in three critical areas:

1. **The Co-Living & Roommate Coordination Gap:** Modern rentals frequently involve shared households, student accommodations, and co-living arrangements. Existing platforms cannot handle split utility bills, roommate compatibility matching, or inter-roommate debt settlements without requiring external tools like Splitwise or spreadsheets.
2. **Rigid Real Estate Hierarchies:** Real estate portfolios span standalone houses, multi-unit buildings, single rooms, and individual beds within student dormitories. Legacy databases force unnatural workarounds instead of modeling genuine container hierarchies.
3. **Fragile Multi-Tenancy & Data Security:** Many platforms lack hard workspace partitioning, risking Insecure Direct Object References (IDOR) and accidental cross-customer data exposure between independent landlords.

RentMate 2.0 unifies end-to-end lease administration, recurring billing, co-living roommate coordination, and AI-driven workflows within a strictly partitioned, multi-tenant SaaS architecture.

---

## 2. Product Positioning & Target Customers

RentMate 2.0 serves four distinct real estate customer segments:

- **Independent Property Owners & Landlords:** Real estate investors managing small to medium portfolios (5 to 100+ units) who require automated billing, lease lifecycle tracking, and expense visibility without enterprise software bloat.
- **Property Management Companies:** Professional operators requiring assigned-property access controls, manager delegation, vendor maintenance dispatch, and portfolio-wide financial analytics.
- **Co-Living Operators & Student Housing Providers:** Operators offering shared apartments and bed-by-bed leases who need roommate compatibility matching and itemized utility splits.
- **Residents & Roommates:** Tenants who gain a clean self-service portal to review leases, submit maintenance tickets, split shared household bills, and clear mutual balances.

---

## 3. Key Platform Features

- **Multi-Tier Property Hierarchy:** Property -> Building -> Unit -> Room -> Bed container engine with NULL-safe unique constraint verification.
- **Dynamic Occupancy Derivation:** Occupancy states (`VACANT`, `PARTIALLY_OCCUPIED`, `OCCUPIED`) are calculated dynamically from active tenancy dates, preventing invalid client overrides.
- **Decimal-Safe Financial Ledger:** Rent charge calculation, prorated move-in billing, and payment processing built exclusively on Python `Decimal` arithmetic.
- **Pessimistic Concurrency Locking:** `with_for_update` row locks on open rent charges eliminate double-credit race conditions during concurrent payment submissions.
- **Shared Expenses & Debt Matrix:** Supports equal, percentage, and fixed expense splits across household roommates with automated debt netting and settlement recording.
- **Security Deposit Escrow:** Complete audit trail for security deposit collection, itemized damage retention deductions, and refunds.
- **Maintenance Work Orders:** Multi-tier ticket tracking (Plumbing, Electrical, HVAC, Structural) with status transitions and threaded discussion notes.
- **Secure Document Vault:** Category-indexed file repository with verification status tracking and download audit history.
- **Real-Time Executive Analytics:** Responsive SVG visualizations, portfolio occupancy rates, recurring billing metrics, and overdue balance telemetry.

---

## 4. AI Intelligence Suite

RentMate integrates four specialized AI assistants through a decoupled provider interface (`BaseAIProvider`) backed by OpenAI's `gpt-4o-mini` with automatic, deterministic offline fallbacks (`MockAIProvider`):

1. **Rental Listing Copywriter (`POST /api/v1/ai/listing/generate`):** Automatically synthesizes high-impact listing headlines, descriptions, and bulleted selling points directly from property hierarchy attributes.
2. **Roommate Compatibility Matcher (`POST /api/v1/ai/roommates/compatibility`):** Evaluates living compatibility between consenting co-living candidates across 13 distinct lifestyle dimensions (cleanliness, sleep schedules, noise, pets, budget).
3. **Rental & Expense Finance Advisor (`POST /api/v1/ai/finance/ask`):** Queries database ledgers directly, performs decimal-safe calculations, and provides plain-English financial summaries and category breakdowns.
4. **In-App Rental Support Guide (`POST /api/v1/ai/support/ask`):** Role-aware operational assistant grounded in an authoritative 8-module RentMate knowledge base.

*For complete prompts, schemas, and privacy rules, see [docs/AI_CAPABILITIES.md](docs/AI_CAPABILITIES.md).*

---

## 5. Multi-Tenant SaaS Architecture Overview

RentMate separates customer accounts into isolated **Workspaces**:
- **Tenant Context (`X-Workspace-ID`):** Every authenticated HTTP request dispatches an active workspace identifier. Backend dependency injection verifies user membership before executing database queries.
- **Self-Registration (Owner Onboarding):** Public registration atomically provisions a new `User`, assigns the `property_owner` role, creates a dedicated `Workspace`, and binds ownership membership within a single rollback-safe transaction.
- **Zero Privilege Escalation:** Registrants can never self-assign `admin` privileges. Non-owner roles (managers, tenants, roommates) enter exclusively via cryptographic invitation tokens.
- **Audited Support Sessions:** Platform Super Admins do not possess ambient access to customer data. Administrative inspection requires generating a temporary, audited support session logged with an explicit operational reason.

*For complete architectural specifications, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).*

---

## 6. User Roles & Permissions Matrix

The platform enforces dynamic Role-Based Access Control (RBAC) across 7 canonical system roles and 104 granular permission codes:

| Role Identifier | Role Display Name | Scope of Authority |
| :--- | :--- | :--- |
| `admin` | **Platform Super Admin** | Platform-wide telemetry, customer workspace management, audited support sessions |
| `property_owner` | **Property Owner** | Full administrative ownership of the workspace, assets, staff, finances, and custom roles |
| `senior_property_manager` | **Senior Property Manager** | Portfolio-wide operations across all properties in the workspace |
| `property_manager` | **Property Manager** | Operational staff scoped strictly to properties assigned via `property_managers` |
| `tenant` | **Tenant** | Resident portal access to active leases, rent charges, payment receipts, and households |
| `limited_tenant` | **Limited Tenant** | Restricted tenant access to personal lease records and rent payments only |
| `roommate` | **Co-Living Roommate** | Household roommate access to shared expense splitting, debt matrix, and settlements |

*For complete permission catalogs and override mechanics, see [docs/SECURITY.md](docs/SECURITY.md).*

---

## 7. Technology Stack

### Backend (Implemented Runtime)
- **Framework:** FastAPI 0.115+ (Python 3.12–3.14 compatible, asynchronous ASGI architecture)
- **Database ORM:** SQLAlchemy 2.0+ (Declarative 2.x syntax with strict relationship cascades and explicit eager loading)
- **Database Driver:** `psycopg` 3.2+ (High-performance PostgreSQL binary driver)
- **Schema Validation:** Pydantic v2.10+ (Strict type enforcement, decimal precision, and custom validation)
- **Database Migrations:** Alembic 1.13+ (17 sequential schema migrations up to head `o3p4q5r6s7t8`)
- **Password Security:** `bcrypt` 4.1+ (Salted password hashing with cost factor 12)
- **Token Security:** `PyJWT` (HS256 signed access tokens + `HttpOnly`, `SameSite=Lax` session cookies)
- **Static Analysis & Typing:** Ruff 0.5+ (PEP 8 linting) and MyPy 1.10+ (Strict static typing across 98 source files)

### Frontend (Implemented Presentation)
- **Architecture:** Lightweight native ES6 JavaScript Modules (zero-build asset pipeline, no Webpack/Vite required)
- **Styling:** Tailwind CSS 3.4+ (Responsive layout with mobile navigation drawer and accessible modals)
- **Controllers:** Modular SPA controllers (`properties`, `tenants`, `finance`, `maintenance`, `analytics`, etc.)
- **State & Transport:** Centralized `APIClient` with automated JWT propagation and `X-Workspace-ID` multi-tenant header injection

### AI Intelligence & Integrations (Optional Runtime)
- **Cloud AI Integration (Optional):** OpenAI API (`gpt-4o-mini`) for dynamic listing copywriting, natural-language financial analysis, and tenant support triage.
- **Deterministic Zero-Dependency Fallback:** Built-in `MockAIProvider` activates automatically when `OPENAI_API_KEY` is omitted, enabling 100% offline local development without paid API keys or external network dependencies.

### Testing & Automation Tools (Development)
- **Backend Testing:** `pytest` 8.2+ with `pytest-asyncio` (357 passing unit, integration, and concurrency tests)
- **Frontend Testing:** Native Node.js Test Runner (`node --test`, 65 passing DOM and controller unit tests)
- **Browser Verification:** Chrome DevTools Protocol (CDP) automated browser acceptance testing

### Proposed Cloud Production Infrastructure (Target Deployment)
- **Ingress & TLS:** AWS Application Load Balancer / Cloudflare with automated TLS 1.3 ACM certificates
- **Object Storage:** AWS S3 / Cloudflare R2 with pre-signed download URLs for secure document storage
- **Database Pooling:** PgBouncer connection pooler in transaction mode
- **Caching & Workers:** Redis Cluster + Celery for background asynchronous task execution

---

## 8. System Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientLayer["Presentation Tier (Browser ES6 SPA)"]
        SPA["Frontend Web App (Native ES6 Modules + Tailwind CSS)"]
        APIClient["Centralized API Client (Fetch Wrapper)"]
    end

    subgraph TransportLayer["Transport & Security Ingress"]
        FastAPI["FastAPI Application Server (Port 8000)"]
        JWTDep["JWT & Session Cookie Verifier"]
        WsDep["Workspace Context Resolver (X-Workspace-ID)"]
        RBAC["Dynamic RBAC Engine (104 Permissions)"]
    end

    subgraph ServiceLayer["Business Service Layer"]
        PropSvc["Property Hierarchy Engine"]
        TenantSvc["Tenancy & Occupancy Engine"]
        FinanceSvc["Finance, Rent & Deposit Service"]
        ExpenseSvc["Expense Split & Settlement Engine"]
        AISvc["AI Intelligence Suite (4 Assistants)"]
        MaintSvc["Maintenance Work Order Service"]
    end

    subgraph DataLayer["Persistence & Integration Tier"]
        SQLAlchemy["SQLAlchemy 2.x Declarative Layer"]
        PostgreSQL[("PostgreSQL 16 Database (Head: o3p4)")]
        FileVault["Local Document Vault / S3 Compatible"]
        OpenAI["OpenAI API (gpt-4o-mini) / Mock Fallback"]
    end

    SPA --> APIClient
    APIClient -->|REST JSON| FastAPI
    FastAPI --> JWTDep
    JWTDep --> WsDep
    WsDep --> RBAC
    RBAC --> ServiceLayer
    ServiceLayer --> SQLAlchemy
    ServiceLayer --> FileVault
    AISvc --> OpenAI
    SQLAlchemy --> PostgreSQL
```

---

## 9. Database Overview & Entity Relationships

RentMate 2.0 structures its relational database across 38 tables, utilizing UUID primary keys and strict foreign key relationships:

```mermaid
erDiagram
    WORKSPACES ||--o{ PROPERTIES : owns
    WORKSPACES ||--o{ WORKSPACE_MEMBERSHIPS : contains
    USERS ||--o{ WORKSPACE_MEMBERSHIPS : holds
    PROPERTIES ||--o{ BUILDINGS : contains
    BUILDINGS ||--o{ UNITS : contains
    UNITS ||--o{ ROOMS : contains
    ROOMS ||--o{ BEDS : contains
    PROPERTIES ||--o{ TENANCIES : hosts
    TENANTS ||--o{ TENANCIES : holds
    TENANCIES ||--o{ RENT_CHARGES : generates
    RENT_CHARGES ||--o{ PAYMENTS : settles
    HOUSEHOLDS ||--o{ SHARED_EXPENSES : incurs
    SHARED_EXPENSES ||--o{ EXPENSE_PARTICIPANTS : splits
    HOUSEHOLDS ||--o{ SETTLEMENTS : resolves
    PROPERTIES ||--o{ MAINTENANCE_REQUESTS : reports
    WORKSPACES ||--o{ DOCUMENTS : stores
```

*For complete schema definitions, indexes, and constraints, see [docs/DATABASE.md](docs/DATABASE.md).*

---

## 10. Security, Isolation & Anti-IDOR Protections

1. **Hard Partition Fencing:** Cross-workspace queries are blocked by enforcing `workspace_id` filtering on all database operations.
2. **Anti-IDOR Defense:** Lookups for resources outside the user's active workspace return `HTTP 404 Not Found` (never `403 Forbidden`). This prevents malicious enumeration of external resource IDs.
3. **Session Cookie Security:** Session tokens are transmitted via an `HttpOnly`, `SameSite=Lax` cookie (`rentmate_access_token`), shielding tokens from client-side script theft (XSS).
4. **Pessimistic Row Locks:** Concurrency-sensitive operations (e.g. allocating payments against rent charges) apply `with_for_update` row locks to prevent race conditions.
5. **Secret Hygiene:** Environment files (`.env`), credentials, backups, and user uploads are strictly excluded via `.gitignore`. Automated secret scans verify zero credential leakage.

*For complete security specifications, see [docs/SECURITY.md](docs/SECURITY.md).*

---

## 11. Automated Testing & Verification

The RentMate 2.0 codebase is backed by comprehensive, multi-layer automated test suites:

- **Backend Test Suite (`pytest`):**
  - **357 Passed, 6 Skipped** (real PostgreSQL staging integration skipped when staging URL is unconfigured), **0 Failed**.
  - Covers unit testing, API contract validation, multi-tenant workspace isolation, pessimistic concurrency locking, and full end-to-end lease workflows.
- **Frontend Test Suite (`node --test`):**
  - **65 Passed, 0 Failed** across 12 test suites.
  - Tests role normalization, SVG chart rendering, API client envelope parsing, modal dialogs, and all 4 AI assistant controllers.
- **Static Analysis & Linting:**
  - **Ruff:** 0 errors, 0 warnings across all Python backend files.
  - **MyPy:** 0 errors across 98 strictly typed Python source files.
- **Browser Automation Verification:**
  - Validated via Chrome DevTools Protocol (CDP) capturing genuine UI state transitions, modal interactions, and logout flows.

---

## 12. Visual Walkthrough & Screenshots

Below is an overview of genuine application screenshots captured from the running RentMate 2.0 application:

| Feature / Screen | Preview & Details |
| :--- | :--- |
| **Owner Portfolio Dashboard** | Comprehensive overview of portfolio KPIs, quick action shortcuts, active occupancy metrics, and overdue balances.<br><br>![Owner Dashboard](docs/assets/screenshots/02_owner_dashboard.png) |
| **Property Hierarchy Engine** | Real estate asset hierarchy displaying Property -> Building -> Unit -> Room -> Bed visual trees.<br><br>![Property Hierarchy](docs/assets/screenshots/04_property_hierarchy.png) |
| **Rent Charges & Payments Ledger** | Itemized rent billing records, balance due tracking, recorded payments, and security deposit summaries.<br><br>![Rent Billing](docs/assets/screenshots/06_rent_billing_ledger.png) |
| **Shared Expenses & Debt Settlements** | Co-living expense splits (equal, percentage, fixed) and inter-roommate settlement calculations.<br><br>![Shared Expenses](docs/assets/screenshots/07_shared_expenses_settlements.png) |
| **Executive Analytics & KPI Trends** | Real-time SVG revenue trend charts, occupancy tracking, and date-range preset filtering.<br><br>![Analytics](docs/assets/screenshots/10_analytics_and_kpis.png) |
| **AI Rental Listing Copywriter** | Generates professional headlines, descriptions, and selling points from property hierarchy details.<br><br>![AI Listing](docs/assets/screenshots/11_ai_listing_copywriter.png) |
| **AI Roommate Compatibility Matcher** | 13-dimension lifestyle scoring comparing cleanliness, sleep habits, noise, and budget expectations.<br><br>![AI Roommates](docs/assets/screenshots/12_ai_roommate_compatibility.png) |
| **AI Financial Advisor** | Conversational assistant performing decimal-safe SQL queries to provide plain-language budgeting insights.<br><br>![AI Finance](docs/assets/screenshots/13_ai_finance_advisor.png) |
| **Platform Super Admin Console** | Platform-wide multi-tenant workspace management, aggregate metrics, and audited support sessions.<br><br>![Super Admin](docs/assets/screenshots/15_superadmin_console.png) |
| **Multi-Workspace Switcher** | Interactive dropdown allowing users to switch customer workspace contexts instantly.<br><br>![Workspace Switcher](docs/assets/screenshots/16_multi_workspace_switcher.png) |
| **Clean Authentication Screen** | Accessible login and owner registration interface with show/hide password toggles.<br><br>![Login](docs/assets/screenshots/01_login_screen.png) |
| **Mobile Responsive Layout** | Fully responsive layout optimized for mobile smartphones and tablet viewports.<br><br>![Mobile View](docs/assets/screenshots/18_mobile_responsive_view.png) |

---

## 13. Installation Prerequisites

Before installing RentMate locally, ensure your machine satisfies:
- **Operating System:**
  - **macOS (Darwin ARM64 / Apple Silicon):** Fully tested and verified with zero-assumption fresh install and real browser automation.
  - **macOS (Intel x86_64):** Architecturally compatible; runtime unverified locally.
  - **Linux (Ubuntu 22.04+ / Debian 12+):** Architecturally compatible via standard POSIX toolchains (pip, uvicorn, psycopg). Direct Linux VM execution remains unverified locally due to absence of a host container runtime (Docker/Podman).
  - **Windows (Native):** Unverified; WSL2 (Windows Subsystem for Linux) recommended for POSIX compatibility.
- **Python:** Python 3.12 or higher.
- **PostgreSQL:** PostgreSQL 14 or higher (PostgreSQL 16 recommended).
- **Node.js:** Node.js 18 or higher (required only to execute frontend unit tests).
- **Git:** Version 2.28+.

---

## 14. Local Setup Instructions (macOS / Linux)

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/haadizargarr/rentmate-2.0.git
   cd rentmate-2.0
   ```

2. **Create and Activate Python Virtual Environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -e ".[dev]"
   ```

---

## 15. Environment Configuration

Copy the configuration template:
```bash
cp .env.example .env
cp .env.example backend/.env
```

Open `.env` and configure your local PostgreSQL connection string:
```env
APP_NAME=RentMate
APP_ENV=development
DEBUG=true
DATABASE_URL=postgresql+psycopg://<DB_USER>:<DB_PASSWORD>@localhost:5432/rentmate_dev
SECRET_KEY=dev-only-insecure-secret-change-me-to-a-long-random-string
ACCESS_TOKEN_EXPIRE_MINUTES=60
AI_ENABLED=true
AI_PROVIDER=openai
AI_MODEL=gpt-4o-mini
OPENAI_API_KEY=
AI_FALLBACK_ENABLED=true
```

*(Note: If `OPENAI_API_KEY` is omitted, the application seamlessly utilizes `MockAIProvider` for fully offline local development).*

---

## 16. Database Migrations

Ensure your local PostgreSQL instance is running and create the development database:
```bash
createdb rentmate_dev
```

Run Alembic migrations to build the schema up to the latest head:
```bash
cd backend
alembic upgrade head
cd ..
```

---

## 17. Running the Application

Start the local development server using Uvicorn:
```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Access the application in your browser:
- **Web Application:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### First-Time Account Setup
1. Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser.
2. Click **"Create an Account"** on the authentication card.
3. Fill in your name, email, password, and Organization / Workspace name.
4. Registration automatically creates:
   - A new **Property Owner** account.
   - A dedicated, isolated **Customer Workspace**.
   - Standard workspace role memberships and 104 granular permissions.
5. You will be automatically redirected to your personalized **Owner Portfolio Dashboard**.

---

## 18. Stopping, Restarting & Data Persistence

### Stopping RentMate
To stop the application server, press `Ctrl+C` in the terminal session running Uvicorn. The ASGI server will shut down gracefully, closing active database connections and releasing local ports.
- **Other processes:** If you started PostgreSQL locally via Homebrew (`brew services start postgresql@16`), you may leave it running or stop it via `brew services stop postgresql@16`.
- **Does stopping delete data?** **No.** All user accounts, properties, units, leases, ledger entries, and document metadata are committed durably to your PostgreSQL database disk storage.

### Restarting RentMate
To resume working on RentMate at any time:
1. Ensure your local PostgreSQL service is running:
   ```bash
   # On macOS (Homebrew):
   brew services start postgresql@16
   # On Linux (systemd):
   sudo systemctl start postgresql
   ```
2. Activate your virtual environment and start the server:
   ```bash
   source venv/bin/activate
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
- **Do I need to reinstall dependencies?** No. Installed packages persist in `venv/`.
- **Do I need to rerun migrations?** No. Your schema remains at head `o3p4q5r6s7t8`. Migrations are only required when upgrading to a new schema version.

### Leaving RentMate Unused
You do not need to keep RentMate running continuously in the background:
- Stopping the backend server stops CPU and memory consumption completely.
- Your project files, `.env` configuration, and database records remain intact on disk.
- To use RentMate again in the future, simply repeat the restart commands above.
- *Note:* The private GitHub repository stores your source code and documentation; continuous 24/7 web availability requires deploying to cloud infrastructure (see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)).

---

## 19. API Documentation (Swagger UI & ReDoc)

FastAPI automatically generates interactive, standardized OpenAPI documentation:
- **Interactive Swagger UI:** [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs)
- **ReDoc Schema Documentation:** [http://127.0.0.1:8000/api/redoc](http://127.0.0.1:8000/api/redoc)
- **Raw OpenAPI JSON Specification:** [http://127.0.0.1:8000/api/v1/openapi.json](http://127.0.0.1:8000/api/v1/openapi.json)

*For an endpoint-by-endpoint reference, consult [docs/API.md](docs/API.md).*

---

## 20. Project Directory Layout

```text
rentmate-2.0/
├── backend/
│   ├── alembic.ini                   # Alembic migration configuration
│   ├── app/
│   │   ├── api/v1/                   # REST API route handlers (24 domain routers)
│   │   ├── core/                     # Security, config, tokens, permissions catalogue
│   │   ├── models/                   # Declarative SQLAlchemy 2.x data models (17 modules)
│   │   ├── schemas/                  # Pydantic v2 validation schemas (15 modules)
│   │   ├── services/                 # Domain business services & AI providers (23 modules)
│   │   ├── workers/                  # Background task scheduler
│   │   └── main.py                   # FastAPI ASGI entrypoint & lifespan
│   ├── migrations/versions/          # 17 sequential Alembic schema migration files
│   └── tests/                        # 30 domain test suites (357 passing pytest tests)
├── frontend/
│   ├── css/style.css                 # Custom utility styles
│   ├── index.html                    # SPA container shell
│   ├── js/                           # Native ES6 JavaScript modules
│   │   ├── api/client.js             # Centralized Fetch API client with multi-tenancy
│   │   ├── auth/auth.js              # Session state, role normalization & RBAC
│   │   ├── dashboard/dashboard.js    # Sidebar navigation shell & workspace switcher
│   │   ├── properties/               # Property list, hierarchy tree & AI listing
│   │   ├── tenants/                  # Tenant management & lease contracts
│   │   ├── finance/                  # Rent charges, payments & AI finance advisor
│   │   ├── expenses/                 # Shared roommate expense splits
│   │   ├── households/               # Household co-living groups
│   │   ├── roommates/                # Roommate compatibility matching
│   │   ├── maintenance/              # Maintenance ticketing workflows
│   │   ├── documents/                # Document vault & verification
│   │   ├── analytics/                # SVG metrics charts & reporting
│   │   ├── superadmin/               # Platform administration console
│   │   └── shared/                   # Toast notifications and modal dialogs
│   └── tests/                        # 12 Node.js unit test suites (65 passing tests)
├── docs/                             # Comprehensive technical documentation
│   ├── assets/screenshots/           # High-resolution genuine UI screenshots
│   ├── AI_CAPABILITIES.md            # Deep dive into AI models, prompts & fallbacks
│   ├── API.md                        # Complete OpenAPI REST endpoint specification
│   ├── ARCHITECTURE.md               # Technical architecture & request sequence diagrams
│   ├── DATABASE.md                   # Relational schema ERD, indexes & tables
│   ├── DEPLOYMENT.md                 # Production deployment & infrastructure guide
│   ├── FEATURES.md                   # Full feature catalog & verification matrix
│   └── SECURITY.md                   # RBAC matrix, IDOR defenses & threat model
├── scripts/                          # Verification, load test & automation scripts
├── .env.example                      # Environment configuration template
├── .gitignore                        # Strict rules excluding credentials, caches & uploads
├── pyproject.toml                    # Python project packaging & dependency constraints
└── README.md                         # Primary portfolio presentation document
```

---

## 21. Current Technical Debt & Production Requirements

RentMate 2.0 has been engineered to high standards and verified in local development. However, deploying to a commercial multi-tenant cloud environment requires addressing the following production infrastructure requirements:

1. **Object Storage:** Document uploads currently use local filesystem storage (`backend/uploads/`). Production deployment requires an S3-compatible object storage provider (e.g. AWS S3 or Cloudflare R2).
2. **Distributed Redis Rate Limiting & Sessions:** Rate limiting and session management currently run single-process. A multi-instance production cluster requires an external Redis cluster for distributed token buckets and instant token revocation.
3. **Database Connection Pooling (PgBouncer):** High-concurrency production deployments require PgBouncer in front of PostgreSQL to prevent connection exhaustion.
4. **TLS & Edge Ingress:** Local development terminates on unencrypted HTTP. Production requires an Application Load Balancer with automated TLS 1.3 certificates and WAF protection.
5. **Payment Gateway Integration:** Payments currently record internal ledger transactions. Live production operations require integrating external payment webhooks (e.g. Stripe, Razorpay).

*For the complete production deployment checklist, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).*

---

## 22. Engineering Roadmap

- [ ] **Phase 17 — Payment Gateway Webhooks:** Direct Stripe and Razorpay integrations for automated tenant card and ACH rent clearing.
- [ ] **Phase 18 — Cloud Document Vault:** AWS S3 integration with short-lived pre-signed download URLs and automated virus scanning.
- [ ] **Phase 19 — Real-time WebSockets:** Live push notifications for maintenance ticket updates and instant roommate expense split alerts.
- [ ] **Phase 20 — Native Mobile Application:** React Native / Flutter mobile client utilizing the existing `/api/v1` REST interface.

---

## 23. About the Author

- **Developer:** **Haadi Ahmad Zargar**
- **Repository:** [https://github.com/haadizargarr/rentmate-2.0](https://github.com/haadizargarr/rentmate-2.0)
- **Role:** Full-Stack Developer
- **Contact:** `haadizrgr@gmail.com`

---

## 24. License

Proprietary. All rights reserved. Commercial licensing inquiries should be directed to the repository owner.
