# RentMate - Database Documentation

## Overview

PostgreSQL database with SQLAlchemy ORM. UUIDs for public-facing IDs, SERIAL for internal keys where appropriate.

## Entity Relationship Diagram (ERD)

```
┌─────────────┐
│    users     │
├─────────────┤
│ id (PK)     │
│ email        │
│ password_hash│
│ full_name    │
│ phone        │
│ is_active    │
│ is_verified  │
│ created_at   │
│ updated_at   │
└──────┬──────┘
       │
       ├─────────────────────────────────────────┐
       │                                         │
       ▼                                         ▼
┌──────────────┐                      ┌──────────────┐
│  user_roles   │                      │  properties   │
├──────────────┤                      ├──────────────┤
│ id (PK)      │                      │ id (PK, UUID)│
│ user_id (FK) │                      │ owner_id (FK)│
│ role_id (FK) │                      │ name         │
│ created_at   │                      │ property_type│
└──────┬───────┘                      │ description  │
       │                              │ address      │
       ▼                              │ city         │
┌──────────────┐                      │ state        │
│    roles      │                      │ country      │
├──────────────┤                      │ postal_code  │
│ id (PK)      │                      │ currency     │
│ name         │                      │ status       │
│ description  │                      │ created_at   │
└──────────────┘                      │ updated_at   │
                                      └──────┬───────┘
                                             │
                                             ▼
                                      ┌──────────────┐
                                      │  buildings    │
                                      ├──────────────┤
                                      │ id (PK, UUID)│
                                      │ property_id   │
                                      │ name          │
                                      │ address       │
                                      │ floors        │
                                      │ created_at    │
                                      └──────┬───────┘
                                             │
                                             ▼
                                      ┌──────────────┐
                                      │    units      │
                                      ├──────────────┤
                                      │ id (PK, UUID)│
                                      │ building_id   │
                                      │ number        │
                                      │ floor         │
                                      │ unit_type     │
                                      │ status        │
                                      │ created_at    │
                                      └──────┬───────┘
                                             │
                                             ▼
                                      ┌──────────────┐
                                      │    rooms      │
                                      ├──────────────┤
                                      │ id (PK, UUID)│
                                      │ property_id   │
                                      │ unit_id (FK)  │
                                      │ building_id   │
                                      │ number        │
                                      │ name          │
                                      │ room_type     │
                                      │ capacity      │
                                      │ current_occupancy│
                                      │ rent_amount   │
                                      │ deposit_amount│
                                      │ amenities     │
                                      │ status        │
                                      │ created_at    │
                                      └──────┬───────┘
                                             │
                                             ▼
                                      ┌──────────────┐
                                      │    beds       │
                                      ├──────────────┤
                                      │ id (PK, UUID)│
                                      │ room_id (FK)  │
                                      │ number        │
                                      │ bed_type      │
                                      │ rent_amount   │
                                      │ status        │
                                      │ created_at    │
                                      └──────┬───────┘
                                             │
                                             ▼
                                      ┌──────────────┐
                                      │   tenancies   │
                                      ├──────────────┤
                                      │ id (PK, UUID)│
                                      │ tenant_id (FK)│
                                      │ property_id   │
                                      │ unit_id (FK)  │
                                      │ room_id (FK)  │
                                      │ bed_id (FK)   │
                                      │ start_date    │
                                      │ expected_end  │
                                      │ actual_end    │
                                      │ monthly_rent  │
                                      │ deposit_amount│
                                      │ status        │
                                      │ created_at    │
                                      │ updated_at    │
                                      └──────┬───────┘
                                             │
                                             ▼
                                      ┌──────────────┐
                                      │   tenants     │
                                      ├──────────────┤
                                      │ id (PK, UUID)│
                                      │ user_id (FK)  │
                                      │ name          │
                                      │ email         │
                                      │ phone         │
                                      │ dob           │
                                      │ emergency_contact│
                                      │ id_type       │
                                      │ id_number     │
                                      │ profile_photo │
                                      │ move_in_date  │
                                      │ move_out_date │
                                      │ status        │
                                      │ created_at    │
                                      └──────┬───────┘
                                             │
          ┌──────────────────────────────────┼──────────────┐
          │                                  │              │
          ▼                                  ▼              ▼
┌──────────────┐                   ┌──────────────┐ ┌──────────────┐
│  payments     │                   │ rent_charges  │ │security_deposits│
├──────────────┤                   ├──────────────┤ ├──────────────┤
│ id (PK, UUID)│                   │ id (PK, UUID)│ │ id (PK, UUID)│
│ tenant_id(FK)│                   │ tenant_id(FK)│ │ tenant_id(FK)│
│ rent_id (FK) │                   │ tenancy_id(FK)│ │ tenancy_id(FK)│
│ amount       │                   │ amount       │ │ amount       │
│ payment_method│                  │ due_date     │ │ status       │
│ transaction_ref│                │ paid_amount  │ │ created_at   │
│ payment_date │                   │ remaining_amt│ │ updated_at   │
│ status       │                   │ status       │ └──────────────┘
│ notes        │                   │ late_fee     │
│ created_at   │                   │ payment_date │
└──────────────┘                   │ created_at   │
                                   └──────────────┘
┌──────────────┐
│  expenses     │                   ┌──────────────┐
├──────────────┤                   │ maintenance  │
│ id (PK, UUID)│                   │_requests     │
│ household_id │                   ├──────────────┤
│ created_by   │                   │ id (PK, UUID)│
│ title        │                   │ property_id  │
│ description  │                   │ room_id (FK) │
│ amount       │                   │ tenant_id(FK)│
│ category     │                   │ title        │
│ split_type   │                   │ description  │
│ paid_by      │                   │ category     │
│ date         │                   │ priority     │
│ status       │                   │ status       │
│ created_at   │                   │ images       │
└──────┬───────┘                   │ created_at   │
       │                           │ updated_at   │
       ▼                           └──────────────┘
┌──────────────┐
│expense_splits │                   ┌──────────────┐
├──────────────┤                   │notifications │
│ id (PK, UUID)│                   ├──────────────┤
│ expense_id   │                   │ id (PK, UUID)│
│ tenant_id    │                   │ user_id (FK) │
│ amount       │                   │ type         │
│ is_paid      │                   │ title        │
│ created_at   │                   │ message      │
└──────────────┘                   │ is_read      │
                                   │ created_at   │
┌──────────────┐                   └──────────────┘
│  households   │
├──────────────┤                   ┌──────────────┐
│ id (PK, UUID)│                   │  audit_logs   │
│ name         │                   ├──────────────┤
│ property_id  │                   │ id (PK, UUID)│
│ created_by   │                   │ user_id (FK) │
│ created_at   │                   │ action       │
└──────┬───────┘                   │ entity_type  │
       │                           │ entity_id    │
       ▼                           │ ip_address   │
┌──────────────┐                   │ metadata     │
│household_    │                   │ created_at   │
│members       │                   └──────────────┘
├──────────────┤
│ id (PK, UUID)│
│ household_id │
│ tenant_id    │
│ joined_at    │
└──────────────┘
```

## Table Descriptions

### Users

Core authentication table. Stores login credentials and profile info.

- **password_hash:** Argon2id hash, never plaintext
- **is_verified:** Email verification status
- **is_active:** Account status (can be disabled)

### Roles & Permissions

RBAC system:
- **Platform Admin:** Full system access
- **Property Owner:** Manage own properties
- **Property Manager:** Manage assigned properties
- **Tenant:** View own data
- **Roommate:** Shared household access

### Properties

Top-level entity. One property belongs to one owner.

- **property_type:** Apartment, House, PG, Hostel, Shared House, Other
- **status:** ACTIVE, INACTIVE, ARCHIVED
- **currency:** Default INR, configurable per property

### Buildings

Optional level for multi-building properties (PG, hostel).

### Units

Optional level (apartment units, e.g., 101, 102).

### Rooms

Core entity. Has capacity, occupancy, rent, deposit.

**Statuses:**
- AVAILABLE: No active tenants
- PARTIALLY_OCCUPIED: Some beds occupied
- FULL: All beds occupied
- MAINTENANCE: Under maintenance
- INACTIVE: Not in use

**current_occupancy** is calculated, not stored (see business rules).

### Beds

Optional for PG/hostel. Each bed can hold one tenant.

### Tenants

Profile information. Linked to users when a tenant has an account.

### Tenancies

Occupancy records. Connects tenant → room/bed with dates and financial terms.

**Statuses:**
- ACTIVE
- NOTICE_PERIOD
- COMPLETED
- TERMINATED

### Rent Charges

Generated monthly obligations. Created by scheduled jobs.

**Statuses:**
- UPCOMING
- DUE
- PARTIALLY_PAID
- PAID
- OVERDUE
- WAIVED

### Payments

Actual payment records. Linked to rent charges.

**Statuses:**
- PENDING
- COMPLETED
- FAILED
- REFUNDED

### Security Deposits

Track deposit status: required, received, refunded, deductions.

### Settlements

Track balance settlements between roommates.

### Maintenance Requests & Notes

Track maintenance lifecycle: `OPEN` → `ACKNOWLEDGED` → `IN_PROGRESS` → `RESOLVED` → `CLOSED` (with `ON_HOLD` and `CANCELLED`).

**Tables:**
- `maintenance_requests`:
  - `id` (UUID PK)
  - `property_id` (UUID FK -> properties, NOT NULL)
  - `building_id`, `unit_id`, `room_id`, `bed_id` (UUID FKs, nullable, cascading location hierarchy)
  - `tenant_id` (UUID FK -> tenants, nullable)
  - `tenancy_id` (UUID FK -> tenancies, nullable)
  - `household_id` (UUID FK -> households, nullable)
  - `title` (VARCHAR(150), NOT NULL)
  - `description` (TEXT, NOT NULL)
  - `category` (VARCHAR(32), NOT NULL)
  - `priority` (VARCHAR(32), NOT NULL)
  - `status` (VARCHAR(32), NOT NULL)
  - `reported_by_user_id` (UUID FK -> users, NOT NULL)
  - `assigned_to_user_id` (UUID FK -> users, nullable)
  - `estimated_cost`, `actual_cost` (NUMERIC(12, 2) >= 0, nullable)
  - `reported_at`, `acknowledged_at`, `started_at`, `resolved_at`, `closed_at` (TIMESTAMPTZ)
  - `created_at`, `updated_at` (TIMESTAMPTZ)

- `maintenance_notes`:
  - `id` (UUID PK)
  - `maintenance_request_id` (UUID FK -> maintenance_requests, CASCADE)
  - `author_user_id` (UUID FK -> users, SET NULL)
  - `note` (TEXT, NOT NULL)
  - `is_internal` (BOOLEAN DEFAULT FALSE: internal notes visible ONLY to owners/managers)
  - `created_at`, `updated_at` (TIMESTAMPTZ)

### Documents & Agreements (Phase 9)

Secure rental document management module with metadata tracking, entity associations, verification workflows, and immutable audit history.

- `documents`:
  - `id` (UUID PK)
  - `owner_user_id` (UUID FK -> users, NOT NULL, RESTRICT)
  - `property_id` (UUID FK -> properties, nullable, SET NULL)
  - `building_id` (UUID FK -> buildings, nullable, SET NULL)
  - `unit_id` (UUID FK -> units, nullable, SET NULL)
  - `room_id` (UUID FK -> rooms, nullable, SET NULL)
  - `bed_id` (UUID FK -> beds, nullable, SET NULL)
  - `tenant_id` (UUID FK -> tenants, nullable, SET NULL)
  - `tenancy_id` (UUID FK -> tenancies, nullable, SET NULL)
  - `household_id` (UUID FK -> households, nullable, SET NULL)
  - `maintenance_request_id` (UUID FK -> maintenance_requests, nullable, SET NULL)
  - `rent_charge_id` (UUID FK -> rent_charges, nullable, SET NULL)
  - `payment_id` (UUID FK -> payments, nullable, SET NULL)
  - `title` (VARCHAR(200), NOT NULL)
  - `description` (TEXT, nullable)
  - `category` (VARCHAR(50), NOT NULL - `DocumentCategory`)
  - `original_filename` (VARCHAR(255), NOT NULL)
  - `storage_key` (VARCHAR(255), NOT NULL, UNIQUE)
  - `mime_type` (VARCHAR(100), NOT NULL)
  - `file_extension` (VARCHAR(20), NOT NULL)
  - `file_size_bytes` (INTEGER, NOT NULL)
  - `visibility` (VARCHAR(50), NOT NULL - `DocumentVisibility`)
  - `verification_status` (VARCHAR(50), NOT NULL - `DocumentVerificationStatus`)
  - `expiry_date` (DATE, nullable)
  - `uploaded_by_user_id` (UUID FK -> users, NOT NULL, RESTRICT)
  - `verified_by_user_id` (UUID FK -> users, nullable, SET NULL)
  - `verified_at` (TIMESTAMPTZ, nullable)
  - `created_at`, `updated_at` (TIMESTAMPTZ, NOT NULL)
  - `archived_at` (TIMESTAMPTZ, nullable)

- `document_history`:
  - `id` (UUID PK)
  - `document_id` (UUID FK -> documents, NOT NULL, CASCADE)
  - `actor_user_id` (UUID FK -> users, nullable, SET NULL)
  - `action` (VARCHAR(50), NOT NULL - `DocumentAction`)
  - `details` (JSONB / JSON text, nullable)
  - `created_at` (TIMESTAMPTZ, NOT NULL)

### Notifications

Internal notification system. Type-based (RENT_DUE, PAYMENT_RECEIVED, etc.).

### Audit Logs

Track important actions for security and debugging.

## Indexes

```sql
-- Users
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_is_active ON users(is_active);

-- Properties
CREATE INDEX idx_properties_owner_id ON properties(owner_id);
CREATE INDEX idx_properties_status ON properties(status);

-- Rooms
CREATE INDEX idx_rooms_property_id ON rooms(property_id);
CREATE INDEX idx_rooms_status ON rooms(status);

-- Tenancies
CREATE INDEX idx_tenancies_tenant_id ON tenancies(tenant_id);
CREATE INDEX idx_tenancies_room_id ON tenancies(room_id);
CREATE INDEX idx_tenancies_status ON tenancies(status);
CREATE INDEX idx_tenancies_dates ON tenancies(start_date, end_date);

-- Rent Charges
CREATE INDEX idx_rent_charges_tenant_id ON rent_charges(tenant_id);
CREATE INDEX idx_rent_charges_due_date ON rent_charges(due_date);
CREATE INDEX idx_rent_charges_status ON rent_charges(status);

-- Payments
CREATE INDEX idx_payments_tenant_id ON payments(tenant_id);
CREATE INDEX idx_payments_rent_id ON payments(rent_id);
CREATE INDEX idx_payments_payment_date ON payments(payment_date);

-- Expenses
CREATE INDEX idx_expenses_household_id ON expenses(household_id);
CREATE INDEX idx_expenses_created_at ON expenses(created_at);

-- Maintenance
CREATE INDEX idx_maintenance_property_id ON maintenance_requests(property_id);
CREATE INDEX idx_maintenance_status ON maintenance_requests(status);

-- Documents (Phase 9)
CREATE INDEX ix_documents_owner_user_id ON documents(owner_user_id);
CREATE INDEX ix_documents_property_id ON documents(property_id);
CREATE INDEX ix_documents_tenant_id ON documents(tenant_id);
CREATE INDEX ix_documents_tenancy_id ON documents(tenancy_id);
CREATE INDEX ix_documents_household_id ON documents(household_id);
CREATE INDEX ix_documents_maintenance_id ON documents(maintenance_request_id);
CREATE INDEX ix_documents_rent_charge_id ON documents(rent_charge_id);
CREATE INDEX ix_documents_payment_id ON documents(payment_id);
CREATE INDEX ix_documents_category ON documents(category);
CREATE INDEX ix_documents_visibility ON documents(visibility);
CREATE INDEX ix_documents_verification ON documents(verification_status);
CREATE INDEX ix_documents_expiry_date ON documents(expiry_date);
CREATE INDEX ix_documents_archived_at ON documents(archived_at);
CREATE INDEX ix_doc_history_doc_id ON document_history(document_id);
CREATE INDEX ix_doc_history_created_at ON document_history(created_at);

-- Notifications (Phase 10)
CREATE INDEX idx_notifications_recipient_unread ON notifications(recipient_user_id, is_read);
CREATE INDEX idx_notifications_recipient_created ON notifications(recipient_user_id, created_at);
CREATE INDEX idx_notifications_dedup ON notifications(recipient_user_id, deduplication_key);
CREATE INDEX idx_notifications_related_entity ON notifications(related_entity_type, related_entity_id);
CREATE INDEX ix_notifications_recipient_user_id ON notifications(recipient_user_id);
CREATE INDEX ix_notifications_notification_type ON notifications(notification_type);
CREATE INDEX ix_notifications_is_read ON notifications(is_read);
CREATE INDEX ix_notifications_deduplication_key ON notifications(deduplication_key);

-- Audit Logs
CREATE INDEX idx_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_entity ON audit_logs(entity_type, entity_id);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at);
```

## Constraints

```sql
-- Ensure non-negative amounts
ALTER TABLE rooms ADD CONSTRAINT chk_rent_amount CHECK (rent_amount >= 0);
ALTER TABLE rooms ADD CONSTRAINT chk_deposit_amount CHECK (deposit_amount >= 0);
ALTER TABLE rooms ADD CONSTRAINT chk_capacity CHECK (capacity > 0);

-- Unique room numbers per property
ALTER TABLE rooms ADD CONSTRAINT uq_room_number_property 
    UNIQUE (property_id, number);

-- Valid email format
ALTER TABLE users ADD CONSTRAINT chk_email_format 
    CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$');

-- Tenancy date constraints
ALTER TABLE tenancies ADD CONSTRAINT chk_tenancy_dates 
    CHECK (end_date IS NULL OR end_date >= start_date);

-- Documents constraints (Phase 9)
ALTER TABLE documents ADD CONSTRAINT ck_documents_file_size_positive CHECK (file_size_bytes > 0);
ALTER TABLE documents ADD CONSTRAINT ck_documents_title_not_empty CHECK (length(trim(title)) > 0);
ALTER TABLE documents ADD CONSTRAINT ck_documents_storage_key_not_empty CHECK (length(trim(storage_key)) > 0);

-- Notifications constraints (Phase 10)
ALTER TABLE notifications ADD CONSTRAINT chk_notifications_title_not_empty CHECK (length(trim(title)) > 0);
ALTER TABLE notifications ADD CONSTRAINT chk_notifications_message_not_empty CHECK (length(trim(message)) > 0);
```

## Soft Delete Strategy

Use `is_active` or `status` fields instead of deleting records:
- Properties: status → ARCHIVED
- Tenants: status → MOVED_OUT
- Tenancies: status → COMPLETED/TERMINATED
- Rooms: status → INACTIVE

Financial records (payments, rent charges) are never deleted.