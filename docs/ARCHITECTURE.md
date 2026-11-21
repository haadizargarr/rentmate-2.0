# RentMate - Architecture Documentation

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENTS                              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │ Desktop  │  │ Laptop   │  │ Tablet   │  │ Mobile   │   │
│  │ Browser  │  │ Browser  │  │ Browser  │  │ Browser  │   │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘   │
│       └──────────────┴──────────────┴──────────────┘        │
│                          │                                   │
│                    HTTP/HTTPS                               │
└──────────────────────────┼──────────────────────────────────┘
                           │
┌──────────────────────────┼──────────────────────────────────┐
│                    FRONTEND                                 │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                 Static Files                          │   │
│  │  HTML5 + Tailwind CSS + Vanilla JS                   │   │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐             │   │
│  │  │  Pages   │ │Components│ │   JS     │             │   │
│  │  └──────────┘ └──────────┘ └──────────┘             │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────┼──────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────┼──────────────────────────────────┐
│                    BACKEND                                  │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                 FastAPI Application                   │   │
│  │  ┌──────────────────────────────────────────────┐   │   │
│  │  │              API Layer (v1)                    │   │   │
│  │  │  ┌──────────┐ ┌──────────┐ ┌──────────┐      │   │   │
│  │  │  │   Auth   │ │Properties│ │ Tenants  │ ...  │   │   │
│  │  │  └──────────┘ └──────────┘ └──────────┘      │   │   │
│  │  └──────────────────────────────────────────────┘   │   │
│  │                      │                               │   │
│  │  ┌──────────────────────────────────────────────┐   │   │
│  │  │            Service Layer                      │   │   │
│  │  │  ┌──────────┐ ┌──────────┐ ┌──────────┐      │   │   │
│  │  │  │  Auth    │ │Property  │ │ Tenant   │ ...  │   │   │
│  │  │  │ Service  │ │ Service  │ │ Service  │      │   │   │
│  │  │  └──────────┘ └──────────┘ └──────────┘      │   │   │
│  │  └──────────────────────────────────────────────┘   │   │
│  │                      │                               │   │
│  │  ┌──────────────────────────────────────────────┐   │   │
│  │  │          Repository Layer                     │   │   │
│  │  │  ┌──────────┐ ┌──────────┐ ┌──────────┐      │   │   │
│  │  │  │  User    │ │Property  │ │  Room    │ ...  │   │   │
│  │  │  │   Repo   │ │  Repo    │ │  Repo    │      │   │   │
│  │  │  └──────────┘ └──────────┘ └──────────┘      │   │   │
│  │  └──────────────────────────────────────────────┘   │   │
│  │                      │                               │   │
│  │  ┌──────────────────────────────────────────────┐   │   │
│  │  │             ORM Layer (SQLAlchemy)             │   │   │
│  │  └──────────────────────────────────────────────┘   │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────────────────────┼──────────────────────────────────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
              ▼            ▼            ▼
┌─────────────────┐ ┌───────────┐ ┌───────────┐
│   PostgreSQL    │ │   Redis   │ │  File     │
│    Database     │ │           │ │  Storage  │
│                 │ │  - Cache  │ │           │
│  - Users        │ │  - Rate   │ │  - Uploads│
│  - Properties   │ │    Limit  │ │  - Docs   │
│  - Rooms        │ │  - Jobs   │ │  - Images │
│  - Tenants      │ │  - Session│ │           │
│  - Payments     │ │           │ │           │
│  - Expenses     │ │           │ │           │
│  └───────────────┘ └───────────┘ └───────────┘
│                           │
│                    ┌──────┴──────┐
│                    │   Celery    │
│                    │   Workers   │
│                    │             │
│                    │  - Email    │
│                    │  - Rent Gen │
│                    │  - Reports  │
│                    └─────────────┘
```

## Layer Responsibilities

### API Layer
- Request validation (Pydantic)
- Authentication/Authorization
- Rate limiting
- Request routing
- Response formatting

### Service Layer
- Business logic
- Transaction management
- Cross-entity operations
- Validation rules
- Notification triggers

### Repository Layer
- Database queries
- CRUD operations
- Query optimization
- Pagination
- Filtering

### ORM Layer
- Model definitions
- Relationships
- Migrations (Alembic)

## Authentication Architecture

```
┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client   │────▶│  FastAPI │────▶│  Redis   │
│          │     │   Auth   │     │  Session │
└────┬─────┘     └────┬─────┘     └──────────┘
     │                │
     │                ▼
     │         ┌──────────┐
     │         │ Database │
     │         │  Users   │
     │         └──────────┘
     │
     ▼
  HTTP-only Cookie
  (access_token)
```

### Flow:
1. User sends credentials
2. Backend validates against database
3. Password verified with Argon2id/bcrypt
4. Session token generated
5. Token stored in Redis
6. HTTP-only cookie set
7. Subsequent requests validated against Redis

### RBAC:
- Roles assigned to users
- Permissions checked on every request
- Ownership verified (multi-tenancy)
- No frontend-only authorization

## Multi-Tenancy Strategy

Row-level security through ownership checks:

```python
# Every protected query includes ownership verification
def get_property(property_id: UUID, user_id: UUID):
    return db.query(Property).filter(
        Property.id == property_id,
        Property.owner_id == user_id  # Ownership check
    ).first()
```

### Data Isolation:
- Owner A cannot see Owner B's properties
- Tenant sees only own data
- Roommate sees only shared household data
- Admin sees aggregated/non-sensitive data

## File Storage Architecture

```python
# Abstraction layer
class FileStorageService:
    def save(file, path) -> str
    def get(path) -> bytes
    def delete(path) -> bool
    def get_url(path) -> str

# Implementations
class LocalFileStorage(FileStorageService): ...
class S3FileStorage(FileStorageService): ...
class R2FileStorage(FileStorageService): ...
```

## Notification System

```
┌──────────┐     ┌──────────┐     ┌──────────┐
│  Event   │────▶│ Notification│──▶│  User    │
│ Trigger  │     │  Service  │     │Dashboard │
└──────────┘     └────┬─────┘     └──────────┘
                      │
                      ▼
                ┌──────────┐
                │  Email   │
                │  Service │
                └──────────┘
```

Events trigger notifications:
- Rent due → Owner + Tenant
- Payment received → Owner
- Maintenance created → Owner
- Maintenance updated → Tenant
- Expense added → Household members

## Background Jobs

Celery workers handle:
- Email sending
- Rent record generation (monthly)
- Overdue rent detection
- Agreement expiry checks
- Report generation

### Idempotency:
Jobs use unique identifiers to prevent duplicate processing.

## API Response Format

### Success:
```json
{
  "data": { ... },
  "meta": {
    "page": 1,
    "limit": 25,
    "total": 150,
    "total_pages": 6
  }
}
```

### Error:
```json
{
  "error": {
    "code": "ROOM_CAPACITY_EXCEEDED",
    "message": "This room cannot accept another tenant."
  }
}
```

## Phase 8 Maintenance Management Architecture

```
┌────────────────────────────────────────────────────────┐
│               Maintenance Management                   │
├────────────────────────────────────────────────────────┤
│ Hierarchy Integration:                                 │
│ Property ──► Building? ──► Unit? ──► Room? ──► Bed?    │
│                                                        │
│ Context Links:                                         │
│ Tenant ──► Tenancy ──► Household (Optional)            │
│                                                        │
│ Lifecycle State Machine:                               │
│ OPEN ──► ACKNOWLEDGED ──► IN_PROGRESS ──► RESOLVED     │
│   │            │                 ▲            │        │
│   │            ▼                 │            ▼        │
│   │         ON_HOLD ─────────────┘          CLOSED     │
│   ▼            │                                       │
│ CANCELLED ◄────┘                                       │
│                                                        │
│ Access Control:                                        │
│ • Owners/Managers: Full lifecycle, costs, staff assign,│
│   internal + public notes.                             │
│ • Tenants: Report, cancel own OPEN/ACK, public notes,  │
│   CANNOT see internal notes or modify costs.           │
│                                                        │
│ Financials:                                            │
│ • Decimal estimated_cost & actual_cost (NUMERIC 12,2)  │
│ • Distinct from Phase 5 rent/charges                   │
└────────────────────────────────────────────────────────┘
```

## Security Architecture

```
┌─────────────────────────────────────────┐
│              Security Layers            │
├─────────────────────────────────────────┤
│ 1. Input Validation (Pydantic)          │
│ 2. Authentication (Session/Token)       │
│ 3. Authorization (RBAC + Ownership)     │
│ 4. Rate Limiting (Redis)                │
│ 5. CSRF Protection                      │
│ 6. XSS Prevention                       │
│ 7. SQL Injection Prevention (ORM)       │
│ 8. Secure File Uploads                  │
│ 9. Audit Logging                        │
│ 10. Security Headers                    │
└─────────────────────────────────────────┘
```

## Document Management & File Storage Architecture (Phase 9)

```
┌────────────────────────────────────────────────────────────────────────┐
│                        UPLOAD / DOWNLOAD PIPELINE                      │
│                                                                        │
│   Client (Multipart Upload)                                           │
│         │                                                              │
│         ▼                                                              │
│   FastAPI Router (/api/v1/documents)                                   │
│         │                                                              │
│         ▼                                                              │
│   Access & Relationship Validation (Anti-IDOR / Hierarchy Checks)      │
│         │                                                              │
│         ▼                                                              │
│   Storage Validation (Magic Bytes, Extension Allowlist, Size Limit)    │
│         │                                                              │
│         ▼                                                              │
│   Stream to Controlled Storage (UUID.bin, Outside Public Web Root)     │
│         │                                                              │
│         ▼                                                              │
│   PostgreSQL Metadata & History Commit                                 │
│         │                                                              │
│   (On Error ───► Automatic Compensating Rollback Deletes Stored File)   │
└────────────────────────────────────────────────────────────────────────┘
```

### Storage Abstraction (`LocalStorageService`)
- **Isolation:** Stored outside web server document roots (`storage/documents/`). Never exposed via `StaticFiles`.
- **Keys:** Random UUID keys (`<uuid>.bin`). Original filenames are sanitized and stored exclusively in metadata.
- **Path Traversal Protection:** Resolved against base directory with `relative_to(base_dir)`. Rejects directory separators (`..`, `/`, `\`).
- **Streaming Transfer:** Files are read and written in 64 KiB chunks; byte counting enforces limits during transfer rather than trusting client headers.
- **Pluggability:** Extends `BaseStorageService` with `save_file`, `open_file`, and `delete_file` protocols so cloud backends (S3/GCS/R2) can be plugged in without refactoring authorization.

### Authorization & IDOR Model
- **Ownership Scoping:**
  - `OWNER`: Unrestricted access across owned properties.
  - `MANAGER`: Limited to properties assigned via `PropertyManager`.
  - `TENANT`: Restricted strictly to documents linked to their own tenant record, their active tenancies, their household memberships, or shared property documents explicitly marked `TENANT_VISIBLE` or `AUTHORIZED_PARTIES`.
- **Anti-IDOR Policy:** Unauthorized lookups raise `AccessError` returning HTTP 404 (not 403), preventing metadata enumeration and existence probing.
- **Auditing:** All actions (`UPLOADED`, `METADATA_UPDATED`, `VERIFIED`, `REJECTED`, `ARCHIVED`, `RESTORED`, `DOWNLOADED`) are immutably logged to `document_history`.

## Phase 10: In-App Notifications & Alerts Architecture

### Notification Pipeline & Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                        DOMAIN EVENT SOURCES                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │ Maintenance  │  │  Documents   │  │ Rent/Payment │  │ Household/ │  │
│  │ (Status/Assn)│  │ (Verify/Rej) │  │ (Due/Paid)   │  │ Tenancy    │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └─────┬──────┘  │
└─────────┼─────────────────┼─────────────────┼────────────────┼─────────┘
          │                 │                 │                │
          ▼                 ▼                 ▼                ▼
┌────────────────────────────────────────────────────────────────────────┐
│             Centralized Notification Dispatchers & Service             │
│            (`app.services.notification_service.py`)                    │
│                                                                        │
│  1. Recipient Scoping (RBAC & property-manager / tenant mapping)       │
│  2. Deduplication check (`idx_notifications_dedup`)                    │
│  3. Transaction Boundary Enforcement (flush/commit within domain DB tx)│
│  4. Creation of `Notification` records with safe internal routes       │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                    PostgreSQL Persistence Layer                        │
│  - Composite indexes: (recipient_user_id, is_read), (recipient, date)  │
│  - Foreign key cascade: User -> Notification                           │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
               ┌────────────────────┴───────────────────┐
               ▼                                        ▼
┌──────────────────────────────┐       ┌────────────────────────────────┐
│   REST API (/notifications)  │       │       Frontend In-App UI       │
│  - GET unread-count          │       │  - Header Bell + Live Badge    │
│  - GET list (pagination)     │ ◄───► │  - Popover Drawer & Dropdown   │
│  - PATCH read / unread       │       │  - All / Unread Filter Tabs    │
│  - POST mark-all-read        │       │  - Mark read / Dismiss actions │
│  - DELETE dismiss            │       │  - Safe internal route jump    │
└──────────────────────────────┘       └────────────────────────────────┘
```

### Recipient Resolution & Authorization Scoping
- **Property Staff:** Resolved using `get_property_staff_user_ids(db, property_id)`, querying property `owner_id` and assigned managers in `property_managers`. Prevents unassigned staff from receiving foreign property alerts.
- **Tenants:** Resolved by mapping `Tenant.email` to `User.id` via `get_tenant_user_id(db, tenant_id)`.
- **Household Members:** Resolved by retrieving all active household member tenants linked to user accounts.
- **Anti-IDOR:** Every notification query is strictly scoped to `recipient_user_id == current_user.id`. Requests for other users' notifications raise `AccessError` (HTTP 404).

### Safe Navigation Whitelist
Notifications contain optional `target_route` fields restricted to internal application views (`properties`, `tenants`, `maintenance`, `finance`, `documents`, `households`, `settlements`, `notifications`). Client navigates via custom internal events (`rentmate:navigate`), rejecting arbitrary external URLs or script injections.

## Deployment Architecture

```
┌─────────────────────────────────────────┐
│              Docker Compose             │
├─────────────────────────────────────────┤
│  ┌────────────┐  ┌────────────┐        │
│  │   FastAPI  │  │  Frontend  │        │
│  │   (8000)   │  │   (80)     │        │
│  └─────┬──────┘  └────────────┘        │
│        │                                 │
│  ┌─────┴──────┐  ┌────────────┐        │
│  │ PostgreSQL │  │   Redis    │        │
│  │   (5432)   │  │   (6379)   │        │
│  └────────────┘  └─────┬──────┘        │
│                        │                │
│                  ┌─────┴──────┐        │
│                  │   Celery   │        │
│                  │  Worker    │        │
│                  └────────────┘        │
└─────────────────────────────────────────┘
```

## Environment Configuration

```env
# Application
APP_NAME=RentMate
APP_ENV=development
SECRET_KEY=<generated>

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/rentmate

# Redis
REDIS_URL=redis://localhost:6379/0

# Email (development)
EMAIL_BACKEND=console
# EMAIL_BACKEND=smtp
# EMAIL_HOST=smtp.gmail.com
# EMAIL_PORT=587

# File Storage
STORAGE_TYPE=local
STORAGE_PATH=./uploads

# Security
BCRYPT_ROUNDS=12
RATE_LIMIT_PER_MINUTE=60
```