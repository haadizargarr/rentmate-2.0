# RentMate 2.0 — Database Schema & Data Models Documentation

## 1. Overview & Database Architecture

RentMate 2.0 utilizes **PostgreSQL 16+** as its primary relational database engine, managed via **SQLAlchemy 2.x Declarative Models** and version-controlled using **Alembic**.

### Key Architectural Characteristics
- **Primary Keys:** Cryptographically random UUID v4 strings for all customer-facing entities (`users`, `workspaces`, `properties`, `tenants`, `rent_charges`, `payments`), preventing ID enumeration and scraping.
- **Foreign Keys & Integrity:** Strictly defined foreign key constraints with explicit `ON DELETE CASCADE` or `RESTRICT` rules to prevent orphaned records.
- **Decimal Precision:** All currency amounts (`monthly_rent`, `amount_due`, `amount_paid`, `deposit_amount`, `split_amount`) are stored as `NUMERIC(12, 2)` or `DECIMAL(12, 2)` to eliminate floating-point rounding errors.
- **NULL-Safe Uniqueness:** Multi-column unique constraints employ `COALESCE` sentinels to enforce uniqueness across nullable parent containers (e.g. room numbers within units, buildings, or standalone properties).
- **Current Alembic Migration Head:** `o3p4q5r6s7t8 (head)` across 12 sequential revisions.

---

## 2. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    WORKSPACES ||--o{ PROPERTIES : owns
    WORKSPACES ||--o{ WORKSPACE_MEMBERSHIPS : contains
    USERS ||--o{ WORKSPACE_MEMBERSHIPS : holds
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : defines
    ROLES ||--o{ ROLE_PERMISSIONS : grants
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : catalogue

    PROPERTIES ||--o{ BUILDINGS : contains
    BUILDINGS ||--o{ UNITS : contains
    UNITS ||--o{ ROOMS : contains
    PROPERTIES ||--o{ ROOMS : "direct rooms"
    ROOMS ||--o{ BEDS : contains

    PROPERTIES ||--o{ TENANCIES : hosts
    TENANTS ||--o{ TENANCIES : holds
    TENANCIES ||--o{ RENT_CHARGES : generates
    RENT_CHARGES ||--o{ PAYMENTS : settles
    TENANCIES ||--o{ DEPOSIT_TRANSACTIONS : tracks

    HOUSEHOLDS ||--o{ HOUSEHOLD_MEMBERSHIPS : groups
    TENANTS ||--o{ HOUSEHOLD_MEMBERSHIPS : joins
    HOUSEHOLDS ||--o{ SHARED_EXPENSES : incurs
    SHARED_EXPENSES ||--o{ EXPENSE_PARTICIPANTS : splits
    HOUSEHOLDS ||--o{ SETTLEMENTS : resolves

    PROPERTIES ||--o{ MAINTENANCE_REQUESTS : reports
    USERS ||--o{ NOTIFICATIONS : receives
    WORKSPACES ||--o{ DOCUMENTS : stores
    USERS ||--o{ AUDIT_LOGS : records
    WORKSPACES ||--o{ SUPPORT_SESSIONS : elevates

    WORKSPACES {
        uuid id PK
        string name
        string slug UK
        uuid owner_id FK
        boolean is_active
        timestamp created_at
    }

    USERS {
        uuid id PK
        string email UK
        string password_hash
        string full_name
        string phone
        boolean is_active
        boolean is_verified
        string status
        timestamp created_at
    }

    PROPERTIES {
        uuid id PK
        uuid workspace_id FK
        uuid owner_id FK
        string name
        string property_type
        string address
        string city
        string state
        string currency
        timestamp created_at
    }

    TENANTS {
        uuid id PK
        uuid workspace_id FK
        uuid user_id FK
        uuid owner_id FK
        string full_name
        string email
        string phone
        string status
        timestamp created_at
    }

    TENANCIES {
        uuid id PK
        uuid property_id FK
        uuid tenant_id FK
        uuid unit_id FK
        uuid room_id FK
        uuid bed_id FK
        date start_date
        date end_date
        numeric monthly_rent
        numeric security_deposit
        string status
    }

    RENT_CHARGES {
        uuid id PK
        uuid tenancy_id FK
        uuid property_id FK
        date period_start
        date period_end
        date due_date
        numeric amount_due
        numeric amount_paid
        string status
    }

    PAYMENTS {
        uuid id PK
        uuid rent_charge_id FK
        uuid property_id FK
        numeric amount
        date payment_date
        string payment_method
        string status
        string receipt_number UK
    }

    SHARED_EXPENSES {
        uuid id PK
        uuid household_id FK
        uuid payer_tenant_id FK
        string title
        numeric total_amount
        string split_type
        string status
    }
```

---

## 3. Database Tables Catalog

The application defines 37 domain models on `Base.metadata` plus the Alembic migration history table (`alembic_version`), totaling **38 database tables** in PostgreSQL:

### 3.1 Multi-Tenancy & Access (3 tables)
1. `workspaces`: Top-level tenant account (name, slug, owner reference, active flag).
2. `workspace_memberships`: Join table linking users to workspaces with assigned workspace-level role codes.
3. `support_sessions`: Audited, time-limited elevation tokens enabling Platform Super Admins to enter customer workspaces.

### 3.2 Authentication & Dynamic RBAC (9 tables)
4. `users`: Core identity table (UUID, unique email, bcrypt hash, status).
5. `roles`: Role definitions (7 system roles + custom roles, category, active status).
6. `permissions`: Central catalogue of 104 granular permission codes.
7. `role_permissions`: Many-to-many table mapping permissions to roles (416 system assignments).
8. `user_roles`: Global role assignments for platform administration.
9. `user_permission_overrides`: Per-user explicit grants or denials overriding role policies.
10. `rbac_audit_logs`: Immutable trail of administrative role and permission change events.
11. `password_reset_tokens`: Cryptographically hashed single-use password recovery tokens.
12. `user_invitations`: Secure account setup tokens for managers, tenants, and roommates.

### 3.3 Property Hierarchy & Manager Assignments (7 tables)
13. `properties`: Real estate portfolio assets (name, type, location, currency).
14. `property_managers`: Join table assigning property managers to specific properties.
15. `manager_delegation_policies`: Granular delegation rules specifying which actions managers can execute on assigned properties.
16. `buildings`: Multi-story structures or towers within a property.
17. `units`: Apartments, flats, or commercial suites within buildings.
18. `rooms`: Individual bedrooms within units or properties.
19. `beds`: Individual sleeping spaces for co-living and student accommodations.

### 3.4 Tenancy & Occupancy (2 tables)
20. `tenants`: Tenant profile records scoped to workspace and owner.
21. `tenancies`: Active and historical lease agreements binding tenants to rooms/units.

### 3.5 Financial Operations & Billing (3 tables)
22. `rent_charges`: Billed rent obligations with period dates, due date, amount, and balance due.
23. `payments`: Recorded payment transactions linked to rent charges with receipt numbers.
24. `deposit_transactions`: Security deposit collection, retention deductions, and refund ledger.

### 3.6 Households & Roommate Splits (6 tables)
25. `households`: Roommate groups sharing living quarters.
26. `household_memberships`: Tenant membership records within a household group.
27. `shared_expenses`: Shared bills and utility expenses incurred by household members.
28. `expense_participants`: Individual split allocations (equal, percentage, fixed).
29. `settlements`: Debt balance clearing payments between roommates.
30. `roommate_preferences`: 13-dimension lifestyle preference matrices with consent flags.

### 3.7 Operations, Documents & Background Workers (7 tables)
31. `maintenance_requests`: Work order tickets with categories, urgency, and statuses.
32. `maintenance_notes`: Chronological discussion and resolution notes on work orders.
33. `documents`: Uploaded files with MIME types, storage keys, and category tags.
34. `document_history`: Verification stamps, metadata updates, and download logs.
35. `notifications`: In-app user alerts with unread flags and deep-link routes.
36. `scheduled_job_executions`: Execution audit log for recurring background cron worker jobs.
37. `scheduled_reminder_logs`: Log tracking scheduled rent reminder and lease renewal alerts.

### 3.8 Migration Versioning (1 table)
38. `alembic_version`: Database migration tracking table maintaining the current schema revision (`o3p4q5r6s7t8`).

---

## 4. Key Constraints & Optimization Indexes

- **Container-Level Room Uniqueness:**
  ```sql
  CREATE UNIQUE INDEX uq_room_number_container ON rooms (
      property_id,
      COALESCE(building_id, '00000000-0000-0000-0000-000000000000'::uuid),
      COALESCE(unit_id, '00000000-0000-0000-0000-000000000000'::uuid),
      LOWER(TRIM(room_number))
  );
  ```
- **Tenancy Date Constraints:**
  ```sql
  ALTER TABLE tenancies ADD CONSTRAINT chk_tenancy_dates CHECK (start_date <= end_date);
  ```
- **Pessimistic Concurrency Indexing:**
  `rent_charges` and `payments` feature composite indexes on `(tenancy_id, status)` and `(property_id, due_date)` to support rapid row-locking during payment application.
- **Tenant Isolation Indexing:**
  Every multi-tenant table includes a B-Tree index on `workspace_id` to ensure $O(\log N)$ partition filtering on all queries.
