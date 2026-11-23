# RentMate 2.0 — Feature Specifications & Capabilities Catalog

## 1. Feature Classification & Verification Matrix

To ensure complete technical honesty for software architects, recruiters, and prospective buyers, all platform capabilities are classified by actual implementation and verification status:

| Capability / Module | Status | Verification Evidence | Notes |
| :--- | :---: | :--- | :--- |
| **Multi-Tenant Workspace Context** | **Implemented & Verified** | 357 passing backend tests; `test_workspace_isolation.py` | Tenant scoping via `X-Workspace-ID` header; database isolation |
| **Property Hierarchy Engine** | **Implemented & Verified** | `test_property_hierarchy.py`, `test_hierarchy_services.py` | 5-tier tree (Property -> Building -> Unit -> Room -> Bed) with NULL-safe unique constraints |
| **Tenancy & Occupancy Lifecycle** | **Implemented & Verified** | `test_tenants_and_tenancies.py` | Date overlap validation; dynamic occupancy derivation |
| **Recurring Rent Charges & Billing** | **Implemented & Verified** | `test_finance.py`, `test_financial_integrity.py` | Decimal-accurate prorated calculations; automated charge generation |
| **Pessimistic Payment Allocation** | **Implemented & Verified** | `test_concurrency_and_integrity.py` | `with_for_update` row locks prevent double-credit race conditions |
| **Security Deposit Ledgers** | **Implemented & Verified** | `test_finance.py` | Full transaction audit trail (Collection, Refund, Retention) |
| **Shared Expenses & Debt Matrix** | **Implemented & Verified** | `test_expenses.py`, `test_settlements.py` | Equal, percentage, and fixed split logic; debt settlement clearing |
| **Maintenance Ticket Lifecycle** | **Implemented & Verified** | `test_maintenance.py` | Status workflow (Open, In Progress, Resolved, Closed); priority tiers |
| **Document Vault & Category Index** | **Implemented & Verified** | `test_documents.py` | Local file storage with category tagging; version history |
| **Role-Based Access Control (RBAC)** | **Implemented & Verified** | `test_rbac.py`, `test_rbac_management.py` | 7 system roles, 104 granular permissions, custom roles, audit log |
| **Executive Analytics & KPI Charts** | **Implemented & Verified** | `test_analytics.py`, `frontend/tests/analytics.test.js` | Real-time occupancy, revenue trends, responsive SVG bar charts |
| **AI Listing Copywriter** | **Implemented & Verified** | `test_ai_listing.py`, `frontend/tests/ai_listing.test.js` | OpenAI `gpt-4o-mini` with deterministic mock fallback |
| **AI Roommate Matcher** | **Implemented & Verified** | `test_ai_compatibility.py`, `frontend/tests/roommate.test.js`| 13-dimension lifestyle scoring with bilateral consent gates |
| **AI Finance Assistant** | **Implemented & Verified** | `test_ai_finance.py`, `frontend/tests/ai_finance.test.js` | Decimal-safe SQL aggregation with conversational insights |
| **AI Rental Support Guide** | **Implemented & Verified** | `test_ai_support.py`, `frontend/tests/ai_support.test.js` | 8-module authoritative knowledge base with role filtering |
| **Platform Super Admin Console** | **Implemented & Verified** | `superadmin.py`, CDP browser tests | Cross-tenant metrics; audited, expiring support sessions |
| **Self-Registration (Owner Onboarding)** | **Implemented & Verified** | `test_auth_api.py`, `login_flow.test.js` | Atomic owner + workspace creation; role escalation prevented |
| **Invitation-Based Member Onboarding** | **Implemented & Verified** | `test_user_management.py` | Secure token invitations for managers, tenants, roommates |
| **AWS S3 Cloud Document Storage** | **Partially Implemented** | `document_storage.py` abstraction | Interface supports S3 via `boto3`, currently configured for local filesystem |
| **Distributed Redis Session Denylist** | **Partially Implemented** | `config.py` Redis URL | Redis connection wired; currently runs single-process in-memory |
| **Automated S3 Database Backups** | **Planned** | `verify_backup_and_recovery.sh` | Local pg_dump verified; scheduled S3 upload pipeline is planned |
| **Payment Gateway Integration** | **Planned** | Mock payment flows implemented | Stripe / Razorpay direct webhook integration on roadmap |

---

## 2. Deep Dive: Core Platform Modules

### 2.1 Multi-Tenant Workspace Context
- **Customer Isolation:** Data belonging to one property owner is strictly partition-fenced from other owners.
- **Header Scoping:** Every authenticated request dispatches the `X-Workspace-ID` header. The backend dependency (`get_current_workspace`) verifies active user membership in that workspace before executing any query.
- **Workspace Switcher:** Users belonging to multiple workspaces (e.g. a manager operating properties across two owner portfolios) can instantly switch workspace contexts without re-logging in.
- **Support Session Elevation:** Platform Super Admins can request audited, time-limited support access to assist a customer. Every elevation generates an audit log event with an explicit administrative reason and automatic expiration.

### 2.2 Property Hierarchy Engine
RentMate enforces an intuitive, 5-tier real estate asset hierarchy:
```text
Workspace
  └── Property (Apartment Complex, Commercial Building, Single-Family Home, PG / Co-living)
        └── Building (Optional: Building A, Tower 1, East Wing)
              └── Unit (Optional: Apt 4B, Suite 300)
                    └── Room (Room 101, Master Bedroom)
                          └── Bed (Bed A, Bed B - for co-living & student housing)
```
- **NULL-Safe Uniqueness Constraints:** Room numbers and unit numbers are validated for container-level uniqueness using SQL `COALESCE` logic (`func.coalesce(Room.building_id, _NULL_UUID)`). This prevents duplicate numbers in both PostgreSQL and SQLite fixtures regardless of whether building or unit containers are present.
- **Dynamic Occupancy Calculation:** Occupancy states (`VACANT`, `PARTIALLY_OCCUPIED`, `OCCUPIED`) are never supplied by clients. The system dynamically computes status from active, valid lease contracts (`Tenancy`).

### 2.3 Tenancy, Lease Agreements & Occupancy
- **Lease Creation:** Binds a verified tenant profile to a specific room, unit, or bed.
- **Date Interval Guards:** Enforces `start_date <= end_date`. Checks for overlapping active tenancies for the same bed or single-occupancy room.
- **Tenancy Transfers:** Seamlessly moves a tenant from one unit or room to another within the same property, terminating the prior agreement and opening the new contract within an atomic transaction.
- **Automated Vacancy Updates:** Concluding or terminating a tenancy immediately marks the underlying room/bed available for lease generation.

### 2.4 Financial Ledger, Recurring Rent & Payments
- **Prorated Rent Calculator:** Calculates exact prorated charges for mid-month move-ins using exact calendar month days and Python `Decimal` arithmetic.
- **Automated Billing Generation:** Recurring rent charges are generated on a scheduled cycle with configurable grace periods and due dates.
- **Payment Application & Concurrency:** When a payment is recorded, the finance service applies pessimistic database locking (`with_for_update`) to open rent charges. Payments are allocated in chronological order (oldest charge first) to eliminate race conditions under concurrent requests.
- **Security Deposit Management:** Tracks security deposits from initial collection through active escrow to final disposition (Full Refund, Partial Retention, or Total Forfeiture with documented deduction line items).

### 2.5 Households, Shared Expenses & Debt Matrix
- **Co-Living Households:** Groups roommates living in shared units into distinct household units.
- **Expense Splits:**
  - *Equal Split:* Divides expense evenly across all participants, handling penny rounding anomalies cleanly.
  - *Percentage Split:* Allocates proportional shares ensuring total equals exactly 100%.
  - *Fixed Exact Split:* Assigns explicit currency amounts to each participant.
- **Debt Matrix & Settlements:** A specialized graph calculation engine computes net balances between roommates. Debts can be cleared via recorded cash or digital settlements, updating all ledger balances in real time.

### 2.6 Maintenance Ticketing System
- **Ticket Submission:** Tenants can submit work order requests with title, description, category (Plumbing, Electrical, HVAC, Appliance, Structural), and urgency level (Low, Medium, High, Emergency).
- **Owner & Manager Triage:** Staff can assign maintenance tickets to vendors or internal technicians, adjust estimated completion dates, and update statuses:
  `OPEN` -> `IN_PROGRESS` -> `RESOLVED` -> `CLOSED`.
- **Discussion Thread:** Full chronological internal notes and tenant-facing comments on every ticket.

### 2.7 Document Vault & Verification
- **Category Indexing:** Securely organizes documents by category: Leases, ID Proofs, Inspection Reports, Receipts, Insurance Policies, and Property Deeds.
- **Metadata & Versioning:** Tracks original filename, MIME type, file size, upload timestamp, and version lineage.
- **Verification Audit Trail:** Property managers can mark documents as `VERIFIED` or `REJECTED` with timestamped auditor notes.

### 2.8 Dynamic Role-Based Access Control (RBAC)
- **7 Canonical Roles:**
  1. `admin` (Platform Super Admin)
  2. `property_owner` (Portfolio Owner & Workspace Administrator)
  3. `senior_property_manager` (Senior Manager with portfolio-wide oversight)
  4. `property_manager` (Manager scoped to assigned properties)
  5. `tenant` (Full tenant access to leases, payments, and roommates)
  6. `limited_tenant` (Restricted tenant view without household management)
  7. `roommate` (Co-living roommate with expense and settlement rights)
- **104 Granular Permissions:** Structured as `<resource>.<action>` (e.g. `properties.create`, `payments.view`, `expenses.delete`, `users.invite`).
- **Dynamic Role Management UI:** Property owners can create custom roles, customize permissions, inspect user overrides, and review security audit logs.

### 2.9 Executive Analytics & Reporting
- **Real-Time KPIs:** Portfolio occupancy rate, total active units, active tenant count, monthly recurring rent, and overdue balance totals.
- **Responsive SVG Visualizations:** Pure zero-dependency SVG bar charts displaying 6-month revenue and collection trends.
- **Date Range Presets:** Quick filtering by Last 30 Days, Last 90 Days, Year-to-Date, or custom calendar boundaries.
