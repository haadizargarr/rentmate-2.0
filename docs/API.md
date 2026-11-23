# RentMate - API Documentation

## Overview

RESTful API versioned under `/api/v1/`. All responses use consistent JSON format.

## Base URL

```
http://localhost:8000/api/v1
```

## Authentication

### Headers
```http
Authorization: Bearer <token>
```

## Response Format

### Success (Single Resource)
```json
{
  "data": {
    "id": "uuid",
    "name": "Green View PG",
    ...
  }
}
```

### Success (List)
```json
{
  "data": [...],
  "meta": {
    "page": 1,
    "limit": 25,
    "total": 150,
    "total_pages": 6
  }
}
```

### Error
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": {}
  }
}
```

## Authentication Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | /auth/register | Create account | No |
| POST | /auth/login | Login | No |
| POST | /auth/logout | Logout | Yes |
| GET | /auth/me | Get current user | Yes |
| POST | /auth/forgot-password | Request password reset | No |
| POST | /auth/reset-password | Reset password | No |
| POST | /auth/verify-email | Verify email | No |

### Register
```json
POST /api/v1/auth/register
{
  "email": "user@example.com",
  "password": "securePass123",
  "full_name": "John Doe",
  "phone": "+91-9876543210"
}

Response: 201
{
  "data": {
    "id": "uuid",
    "email": "user@example.com",
    "full_name": "John Doe",
    "is_active": true,
    "is_verified": false
  }
}
```

### Login
```json
POST /api/v1/auth/login
{
  "email": "user@example.com",
  "password": "securePass123"
}

Response: 200
Set-Cookie: access_token=...; HttpOnly; Secure; SameSite=Strict
{
  "data": {
    "id": "uuid",
    "email": "user@example.com",
    "full_name": "John Doe",
    "roles": ["property_owner"]
  }
}
```

## Property Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /properties | List properties | Yes |
| POST | /properties | Create property | Yes |
| GET | /properties/{id} | Get property | Yes |
| PATCH | /properties/{id} | Update property | Yes |
| DELETE | /properties/{id} | Archive property | Yes |
| GET | /properties/{id}/stats | Property statistics | Yes |
| GET | /properties/{id}/timeline | Activity timeline | Yes |

### Create Property
```json
POST /api/v1/properties
{
  "name": "Green View PG",
  "property_type": "PG",
  "description": "A modern PG for working professionals",
  "address": "123 Main Street",
  "city": "Mumbai",
  "state": "Maharashtra",
  "country": "India",
  "postal_code": "400001",
  "currency": "INR",
  "rent_cycle": "MONTHLY"
}

Response: 201
{
  "data": {
    "id": "uuid",
    "name": "Green View PG",
    "property_type": "PG",
    "status": "ACTIVE",
    ...
  }
}
```

## Building Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /properties/{id}/buildings | List buildings | Yes |
| POST | /properties/{id}/buildings | Create building | Yes |
| PATCH | /buildings/{id} | Update building | Yes |
| DELETE | /buildings/{id} | Delete building | Yes |

## Unit Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /buildings/{id}/units | List units | Yes |
| POST | /buildings/{id}/units | Create unit | Yes |
| PATCH | /units/{id} | Update unit | Yes |
| DELETE | /units/{id} | Delete unit | Yes |

## Room Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /rooms | List rooms (with filters) | Yes |
| POST | /rooms | Create room | Yes |
| GET | /rooms/{id} | Get room | Yes |
| PATCH | /rooms/{id} | Update room | Yes |
| DELETE | /rooms/{id} | Delete room | Yes |
| GET | /rooms/{id}/occupants | Get current occupants | Yes |

### List Rooms
```json
GET /api/v1/rooms?property_id=uuid&status=AVAILABLE&page=1&limit=25

Response: 200
{
  "data": [
    {
      "id": "uuid",
      "number": "101",
      "name": "Room 101",
      "room_type": "DOUBLE",
      "capacity": 2,
      "current_occupancy": 0,
      "rent_amount": 12000,
      "deposit_amount": 30000,
      "status": "AVAILABLE",
      "property_id": "uuid"
    }
  ],
  "meta": {
    "page": 1,
    "limit": 25,
    "total": 50,
    "total_pages": 2
  }
}
```

## Bed Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /rooms/{id}/beds | List beds | Yes |
| POST | /rooms/{id}/beds | Create bed | Yes |
| PATCH | /beds/{id} | Update bed | Yes |
| DELETE | /beds/{id} | Delete bed | Yes |

## Tenant Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /tenants | List tenants | Yes |
| POST | /tenants | Create tenant | Yes |
| GET | /tenants/{id} | Get tenant | Yes |
| PATCH | /tenants/{id} | Update tenant | Yes |
| DELETE | /tenants/{id} | Archive tenant | Yes |
| GET | /tenants/{id}/tenancies | Get tenancy history | Yes |
| GET | /tenants/{id}/payments | Get payment history | Yes |

### Create Tenant
```json
POST /api/v1/tenants
{
  "name": "Rahul Sharma",
  "email": "rahul@example.com",
  "phone": "+91-9876543211",
  "dob": "1995-05-15",
  "emergency_contact": {
    "name": "Suresh Sharma",
    "phone": "+91-9876543212",
    "relation": "Father"
  },
  "id_type": "AADHAR",
  "id_number": "1234-5678-9012"
}

Response: 201
{
  "data": {
    "id": "uuid",
    "name": "Rahul Sharma",
    "status": "ACTIVE",
    ...
  }
}
```

## Tenancy Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /tenancies | List tenancies | Yes |
| POST | /tenancies | Create tenancy (assign) | Yes |
| PATCH | /tenancies/{id} | Update tenancy | Yes |
| POST | /tenancies/{id}/move-out | Move out tenant | Yes |

### Create Tenancy (Assign Tenant)
```json
POST /api/v1/tenancies
{
  "tenant_id": "uuid",
  "property_id": "uuid",
  "room_id": "uuid",
  "bed_id": "uuid",  // optional
  "start_date": "2026-09-01",
  "expected_end_date": "2027-08-31",
  "monthly_rent": 12000,
  "deposit_amount": 30000
}

Response: 201
{
  "data": {
    "id": "uuid",
    "tenant_id": "uuid",
    "room_id": "uuid",
    "status": "ACTIVE",
    "monthly_rent": 12000,
    ...
  }
}
```

## Rent Charge Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /rent-charges | List rent charges | Yes |
| POST | /rent-charges | Generate rent (bulk) | Yes |
| GET | /rent-charges/{id} | Get rent charge | Yes |
| PATCH | /rent-charges/{id} | Update rent charge | Yes |
| POST | /rent-charges/generate | Generate monthly rent | Yes |
| GET | /rent-charges/calendar | Rent calendar | Yes |

### Generate Monthly Rent
```json
POST /api/v1/rent-charges/generate
{
  "property_id": "uuid",
  "month": 9,
  "year": 2026
}

Response: 200
{
  "data": {
    "generated": 25,
    "skipped": 2,
    "month": 9,
    "year": 2026
  }
}
```

## Payment Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /payments | List payments | Yes |
| POST | /payments | Record payment | Yes |
| GET | /payments/{id} | Get payment | Yes |
| POST | /payments/{id}/refund | Refund payment | Yes |

### Record Payment
```json
POST /api/v1/payments
{
  "tenant_id": "uuid",
  "rent_id": "uuid",
  "amount": 12000,
  "payment_method": "UPI",
  "transaction_reference": "UPI-TXN-123456",
  "payment_date": "2026-09-05",
  "notes": "September rent"
}

Response: 201
{
  "data": {
    "id": "uuid",
    "amount": 12000,
    "status": "COMPLETED",
    ...
  }
}
```

## Security Deposit Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /deposits | List deposits | Yes |
| POST | /deposits | Record deposit received | Yes |
| POST | /deposits/{id}/refund | Refund deposit | Yes |
| POST | /deposits/{id}/deduct | Add deduction | Yes |

## Household Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /households | List households | Yes |
| POST | /households | Create household | Yes |
| GET | /households/{id} | Get household | Yes |
| PATCH | /households/{id} | Update household | Yes |
| GET | /households/{id}/members | List members | Yes |
| POST | /households/{id}/members | Add member | Yes |
| DELETE | /households/{id}/members/{id} | Remove member | Yes |

## Expense Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /expenses | List expenses | Yes |
| POST | /expenses | Create expense | Yes |
| GET | /expenses/{id} | Get expense | Yes |
| PATCH | /expenses/{id} | Update expense | Yes |
| DELETE | /expenses/{id} | Delete expense | Yes |
| GET | /expenses/{id}/splits | Get expense splits | Yes |

### Create Expense
```json
POST /api/v1/expenses
{
  "household_id": "uuid",
  "title": "Electricity Bill",
  "description": "September electricity",
  "amount": 3200,
  "category": "ELECTRICITY",
  "split_type": "EQUAL",
  "paid_by": "tenant_uuid",
  "split_between": ["tenant1", "tenant2", "tenant3", "tenant4"],
  "date": "2026-09-01"
}

Response: 201
{
  "data": {
    "id": "uuid",
    "title": "Electricity Bill",
    "amount": 3200,
    "split_type": "EQUAL",
    "splits": [
      {"tenant_id": "t1", "amount": 800, "is_paid": false},
      {"tenant_id": "t2", "amount": 800, "is_paid": false},
      {"tenant_id": "t3", "amount": 800, "is_paid": false},
      {"tenant_id": "t4", "amount": 800, "is_paid": false}
    ]
  }
}
```

## Settlement Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /households/{id}/balances | Get balances | Yes |
| GET | /households/{id}/settlements | Get settlement plan | Yes |
| POST | /settlements | Record settlement | Yes |

### Get Balances
```json
GET /api/v1/households/{id}/balances

Response: 200
{
  "data": {
    "balances": [
      {"tenant_id": "t1", "name": "Haadi", "balance": 2000},
      {"tenant_id": "t2", "name": "Ali", "balance": -500},
      {"tenant_id": "t3", "name": "John", "balance": -1500}
    ],
    "settlements": [
      {"from": "Ali", "to": "Haadi", "amount": 500},
      {"from": "John", "to": "Haadi", "amount": 1500}
    ]
  }
}
```

## Maintenance Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /maintenance | List maintenance requests with filters & pagination | Yes |
| POST | /maintenance | Create a maintenance request (atomic validation) | Yes |
| GET | /maintenance/stats | Operational statistics (open, in_progress, urgent, resolved, total) | Yes |
| GET | /maintenance/{id} | Get request detail and notes (internal notes protected) | Yes |
| PATCH | /maintenance/{id} | Update fields, location hierarchy, or Decimal costs | Yes |
| POST | /maintenance/{id}/status | Advance or transition status through state machine | Yes |
| POST | /maintenance/{id}/assign | Assign or reassign request to manager/staff | Yes |
| POST | /maintenance/{id}/cancel | Cancel an open or acknowledged request | Yes |
| GET | /maintenance/{id}/notes | List chronological notes (internal notes hidden from tenants) | Yes |
| POST | /maintenance/{id}/notes | Add a public or internal maintenance note | Yes |
| GET | /properties/{property_id}/maintenance | List requests under a specific property | Yes |
| GET | /households/{household_id}/maintenance | List requests under a specific household | Yes |
| GET | /tenants/me/maintenance | List requests belonging to the authenticated tenant | Yes |

### Create Maintenance Request
```json
POST /api/v1/maintenance
{
  "property_id": "uuid",
  "building_id": "uuid (optional)",
  "unit_id": "uuid (optional)",
  "room_id": "uuid (optional)",
  "bed_id": "uuid (optional)",
  "tenant_id": "uuid (optional)",
  "household_id": "uuid (optional)",
  "title": "Bathroom tap dripping",
  "description": "Continuous water drip from the cold water valve.",
  "category": "PLUMBING",
  "priority": "HIGH",
  "estimated_cost": "500.00"
}

Response: 201 Created
{
  "id": "uuid",
  "property_id": "uuid",
  "title": "Bathroom tap dripping",
  "category": "PLUMBING",
  "priority": "HIGH",
  "status": "OPEN",
  "estimated_cost": "500.00",
  "actual_cost": null,
  "reported_at": "2026-10-08T18:00:00Z"
}
```

### Status Transition
```json
POST /api/v1/maintenance/{id}/status
{
  "status": "IN_PROGRESS"
}

Allowed Transitions:
- OPEN -> ACKNOWLEDGED, CANCELLED
- ACKNOWLEDGED -> IN_PROGRESS, ON_HOLD, CANCELLED
- IN_PROGRESS -> ON_HOLD, RESOLVED, CANCELLED
- ON_HOLD -> IN_PROGRESS, CANCELLED
- RESOLVED -> CLOSED, IN_PROGRESS
- CLOSED / CANCELLED -> (Terminal)
```

## Notification Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /notifications | List notifications | Yes |
| GET | /notifications/unread-count | Get unread count | Yes |
| PATCH | /notifications/{id}/read | Mark as read | Yes |
| POST | /notifications/read-all | Mark all as read | Yes |

## Invitation Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | /invitations | Create invitation | Yes |
| POST | /invitations/{token}/accept | Accept invitation | Yes |

### Create Invitation
```json
POST /api/v1/invitations
{
  "household_id": "uuid",
  "email": "roommate@example.com",
  "message": "Join our household!"
}

Response: 201
{
  "data": {
    "id": "uuid",
    "token": "secure_token",
    "expires_at": "2026-09-08T00:00:00Z",
    "status": "PENDING"
  }
}
```

## Document Endpoints (Phase 9)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | /documents | Upload document (multipart form) | Yes (All roles) |
| GET | /documents | List authorized documents (with filters & pagination) | Yes (All roles) |
| GET | /documents/stats | Aggregated metrics & verification status counts | Yes (All roles) |
| GET | /documents/{id} | Get document metadata | Yes (Scoped) |
| GET | /documents/{id}/download | Download / stream file content | Yes (Scoped) |
| PATCH | /documents/{id} | Update metadata (title, description, visibility, expiry) | Yes (Owner/Manager/Uploader) |
| POST | /documents/{id}/verify | Verify document | Yes (Owner/Manager) |
| POST | /documents/{id}/reject | Reject document with reason notes | Yes (Owner/Manager) |
| POST | /documents/{id}/archive | Soft-archive document (preserves history & file) | Yes (Owner/Manager/Uploader) |
| POST | /documents/{id}/restore | Restore archived document | Yes (Owner/Manager) |
| GET | /documents/{id}/history | Get immutable audit history | Yes (Scoped) |
| GET | /properties/{property_id}/documents | Shortcut for property-scoped documents | Yes (Scoped) |
| GET | /tenants/me/documents | Shortcut for logged-in tenant's documents | Tenant |

### Upload Document
```http
POST /api/v1/documents
Content-Type: multipart/form-data

Parameters (form-data):
- file: (binary, max 10 MiB, allowed: .pdf, .png, .jpg, .jpeg, .txt)
- title: string (1-200 chars, required)
- category: DocumentCategory (required)
- description: string (optional)
- property_id: UUID (optional)
- building_id: UUID (optional)
- unit_id: UUID (optional)
- room_id: UUID (optional)
- bed_id: UUID (optional)
- tenant_id: UUID (optional)
- tenancy_id: UUID (optional)
- household_id: UUID (optional)
- maintenance_request_id: UUID (optional)
- rent_charge_id: UUID (optional)
- payment_id: UUID (optional)
- visibility: DocumentVisibility (default: OWNER_MANAGER_ONLY)
- expiry_date: YYYY-MM-DD (optional)
- verification_required: boolean (optional)
```

### Document Response Schema
```json
{
  "data": {
    "id": "uuid",
    "owner_user_id": "uuid",
    "property_id": "uuid",
    "title": "Tenancy Agreement 2026",
    "description": "Executed standard residential lease",
    "category": "TENANCY_CONTRACT",
    "original_filename": "lease_signed.pdf",
    "mime_type": "application/pdf",
    "file_extension": ".pdf",
    "file_size_bytes": 1048576,
    "visibility": "TENANT_VISIBLE",
    "verification_status": "VERIFIED",
    "expiry_date": "2027-09-01",
    "is_expired": false,
    "uploaded_by_user_id": "uuid",
    "verified_by_user_id": "uuid",
    "verified_at": "2026-10-10T12:00:00Z",
    "created_at": "2026-10-10T10:00:00Z",
    "updated_at": "2026-10-10T12:00:00Z",
    "archived_at": null
  }
}
```

## Notification Endpoints (Phase 10)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /notifications | List notifications for authenticated user (paginated) | Yes |
| GET | /notifications/unread-count | Get authenticated user's unread notification count | Yes |
| PATCH | /notifications/{id}/read | Mark specific notification as read | Yes |
| PATCH | /notifications/{id}/unread | Mark specific notification as unread | Yes |
| POST | /notifications/mark-all-read | Mark all authenticated user's notifications as read | Yes |
| DELETE | /notifications/{id} | Dismiss/delete notification | Yes |

### List Notifications
```http
GET /api/v1/notifications?page=1&limit=25&is_read=false
```

Response (200 OK):
```json
{
  "items": [
    {
      "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "recipient_user_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "notification_type": "MAINTENANCE_CREATED",
      "priority": "HIGH",
      "title": "New Maintenance Request",
      "message": "Water pipe leak in Unit 102 reported.",
      "is_read": false,
      "read_at": null,
      "related_entity_type": "MAINTENANCE_REQUEST",
      "related_entity_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "target_route": "maintenance",
      "extra_data": {
        "property_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6"
      },
      "created_at": "2026-10-11T12:00:00Z",
      "updated_at": "2026-10-11T12:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "limit": 25,
  "pages": 1,
  "unread_count": 1
}
```

### Get Unread Count
```http
GET /api/v1/notifications/unread-count
```

Response (200 OK):
```json
{
  "unread_count": 3
}
```

### Mark Read / Unread
```http
PATCH /api/v1/notifications/{id}/read
PATCH /api/v1/notifications/{id}/unread
```

Response (200 OK): NotificationResponse object.

### Mark All as Read
```http
POST /api/v1/notifications/mark-all-read
```

Response (200 OK):
```json
{
  "updated_count": 5
}
```

## Audit Log Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /audit-logs | List audit logs | Admin |

## Analytics & Reporting Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /analytics/overview | Portfolio overview metrics (capacity, occupancy, collections, health) | Owner, Manager, Admin |
| GET | /analytics/financial | Financial collections, balances, deposits, monthly trends & property breakdown | Owner, Manager, Admin |
| GET | /analytics/occupancy | Capacity, occupancy rate, move-ins/outs, upcoming lease expirations | Owner, Manager, Admin |
| GET | /analytics/maintenance | Work order volume, status/priority breakdown, avg resolution time | Owner, Manager, Admin |
| GET | /analytics/properties | Property comparison matrix across occupancy, financials & maintenance | Owner, Manager, Admin |
| GET | /analytics/trends | Historical monthly financial time-series trends | Owner, Manager, Admin |
| GET | /analytics/export | Export property comparison metrics to sanitized CSV | Owner, Manager, Admin |

## Admin Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /admin/users | List all users | Admin |
| GET | /admin/properties | List all properties | Admin |
| GET | /admin/stats | System statistics | Admin |
| PATCH | /admin/users/{id}/status | Update user status | Admin |

## Query Parameters

### Pagination
```
?page=1&limit=25
```

### Filtering
```
?status=ACTIVE&property_type=PG
```

### Search
```
?search=green+view
```

### Sorting
```
?sort=created_at&order=desc
```

### Date Range
```
?start_date=2026-09-01&end_date=2026-09-30
```

## Rate Limits

| Endpoint | Limit |
|----------|-------|
| POST /auth/login | 5/minute |
| POST /auth/register | 3/minute |
| POST /auth/forgot-password | 3/minute |
| All other endpoints | 60/minute |

## AI Assistant Endpoints (Phase 12)

### Rental Listing Assistant (Part 1)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | /ai/listing/generate | Generate listing title, description, summary & selling points | Bearer Token |
| POST | /ai/listing/improve | Professionally rewrite description and enhance property listing | Bearer Token |

### Roommate Compatibility Assistant (Part 2)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /ai/roommates/preferences/me | Retrieve authenticated tenant's voluntarily provided living preferences | Bearer Token |
| PUT | /ai/roommates/preferences/me | Create or update living, accommodation, and financial preferences | Bearer Token |
| POST | /ai/roommates/compatibility/consent | Explicitly grant (`consent: true`) or withdraw (`consent: false`) comparison consent | Bearer Token |
| GET | /ai/roommates/candidates | List potential roommate candidates who have granted consent or share household | Bearer Token |
| POST | /ai/roommates/compatibility/compare | Run privacy-preserving AI compatibility assessment between consenting roommates | Bearer Token |

#### Compatibility Comparison Request
```json
{
  "other_user_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6"
}
```

#### Compatibility Comparison Response
```json
{
  "overall_summary": "Alice and Bob demonstrate high mutual compatibility in living habits...",
  "compatible_preferences": [
    "Both prefer early morning waking schedules.",
    "Both maintain high kitchen cleanliness standards."
  ],
  "potential_conflicts": [
    "Alice prefers quiet evenings while Bob occasionally hosts study groups."
  ],
  "differences_to_discuss": [
    "Shared grocery division."
  ],
  "recommendations": [
    "Establish quiet hours after 10 PM on weekdays."
  ],
  "compatibility_estimate": 85,
  "disclaimer": "This compatibility assessment is an illustrative AI estimate based solely on voluntarily provided living preferences. It is not a scientific measurement or guarantee of cohabitation success.",
  "user_a_id": "...",
  "user_b_id": "...",
  "compared_at": "2026-11-13T19:30:00Z"
}
```

### Rental & Expense Assistant (Part 3)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | /ai/finance/ask | Submit natural-language question about rental finances and receive authoritative AI explanation | Bearer Token |
| GET | /ai/finance/summary | Retrieve authoritative calculated financial figures (rent, deposits, split net balance) | Bearer Token |

#### Financial Question Request
```json
POST /api/v1/ai/finance/ask
{
  "question": "What is my current rent balance and upcoming due date?"
}
```

#### Financial Question Response
```json
{
  "question": "What is my current rent balance and upcoming due date?",
  "explanation": "You currently have an outstanding balance of $950.00 for the April 2026 billing period, due on April 5, 2026. You have no overdue rent charges and your security deposit of $950.00 is held securely.",
  "financial_figures": {
    "total_rent_charged": "950.00",
    "total_rent_paid": "0.00",
    "total_rent_outstanding": "950.00",
    "total_rent_overdue": "0.00",
    "next_payment_amount": "950.00",
    "next_payment_due_date": "2026-04-05",
    "security_deposit_agreed": "950.00",
    "security_deposit_held": "950.00",
    "total_expenses_paid_by_user": "0.00",
    "total_expense_share_owed_by_user": "0.00",
    "net_household_balance": "0.00",
    "settlements_completed_amount": "0.00",
    "settlements_pending_amount": "0.00"
  },
  "category_breakdowns": [],
  "record_categories_used": [
    "rent_charges",
    "deposit_transactions"
  ],
  "limitations_or_missing_info": null,
  "disclaimer": "This assistant provides informational explanations based strictly on existing RentMate platform records. It is not a financial adviser, bank, or professional accounting service.",
  "answered_at": "2026-11-14T01:50:00Z"
}
```

#### Financial Summary Quick Response
```json
GET /api/v1/ai/finance/summary
{
  "total_rent_charged": "3600.00",
  "total_rent_paid": "1700.00",
  "total_rent_outstanding": "1900.00",
  "total_rent_overdue": "1000.00",
  "next_payment_amount": "1000.00",
  "next_payment_due_date": "2026-02-05",
  "security_deposit_agreed": "2000.00",
  "security_deposit_held": "1300.00",
  "total_expenses_paid_by_user": "120.00",
  "total_expense_share_owed_by_user": "100.00",
  "net_household_balance": "10.00",
  "settlements_completed_amount": "10.00",
  "settlements_pending_amount": "5.00"
}
```

### Rental Support Assistant (Part 4)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | /ai/support/ask | Ask natural-language questions about RentMate features, navigation, workflows, or troubleshooting | Bearer Token |

#### Support Question Request
```json
POST /api/v1/ai/support/ask
{
  "question": "How do I add a new property and configure units?"
}
```

#### Support Question Response
```json
{
  "question": "How do I add a new property and configure units?",
  "answer": "To add a property, navigate to the Properties section from the sidebar and click '+ Add Property'. Once created, open the property's Hierarchy view to configure buildings, units, rooms, and beds.",
  "relevant_feature": "Properties & Hierarchy",
  "suggested_steps": [
    "Navigate to 'Properties' in the sidebar.",
    "Click '+ Add Property' and enter the property name, address, property type, and rent cycle.",
    "Click into the created property to open Hierarchy view.",
    "Add Buildings, Units, Rooms, and Beds as needed."
  ],
  "related_features": [
    "Tenants & Leases",
    "Analytics & Reports"
  ],
  "clarification_needed": null,
  "limitations": null,
  "user_role": "property_owner",
  "disclaimer": "This support assistant provides informational product guidance based on RentMate platform features and permissions. It does not perform administrative changes or execute actions on your behalf.",
  "answered_at": "2026-11-14T12:00:00Z"
}
```

---

## Workspace Endpoints (Phase 16 Multi-Tenancy)

Endpoints for customer workspace provisioning, context resolution, and workspace switching.

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /workspaces/my-workspaces | List all workspaces the authenticated user belongs to | Bearer Token / Cookie |
| GET | /workspaces/active | Return the currently active workspace context for session/header | Bearer Token / Cookie |
| POST | /workspaces | Create a new workspace owned by the current user | Bearer Token / Cookie |
| POST | /workspaces/switch | Validate switching session context to a target workspace | Bearer Token / Cookie |

### List My Workspaces
```http
GET /api/v1/workspaces/my-workspaces
```
#### Response (200 OK)
```json
[
  {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "Acme Living",
    "slug": "acme-living",
    "owner_id": "22222222-2222-2222-2222-222222222222",
    "is_active": true,
    "created_at": "2026-11-19T20:00:00Z",
    "updated_at": "2026-11-19T20:00:00Z",
    "role_name": "property_owner",
    "property_count": 3,
    "member_count": 5
  }
]
```

### Create Workspace
```http
POST /api/v1/workspaces
Content-Type: application/json

{
  "name": "Blue Horizon Properties"
}
```
#### Response (201 Created)
```json
{
  "id": "33333333-3333-3333-3333-333333333333",
  "name": "Blue Horizon Properties",
  "slug": "blue-horizon-properties",
  "owner_id": "22222222-2222-2222-2222-222222222222",
  "is_active": true,
  "created_at": "2026-11-21T10:00:00Z",
  "updated_at": "2026-11-21T10:00:00Z",
  "role_name": "property_owner",
  "property_count": 0,
  "member_count": 1
}
```

### Switch Active Workspace
```http
POST /api/v1/workspaces/switch
Content-Type: application/json

{
  "workspace_id": "33333333-3333-3333-3333-333333333333"
}
```
#### Response (200 OK)
```json
{
  "workspace": {
    "id": "33333333-3333-3333-3333-333333333333",
    "name": "Blue Horizon Properties",
    "slug": "blue-horizon-properties",
    "owner_id": "22222222-2222-2222-2222-222222222222",
    "is_active": true,
    "created_at": "2026-11-21T10:00:00Z",
    "updated_at": "2026-11-21T10:00:00Z",
    "role_name": "property_owner",
    "property_count": 0,
    "member_count": 1
  },
  "active_role": "property_owner",
  "message": "Switched to workspace 'Blue Horizon Properties'"
}
```

---

## Platform Super Admin Endpoints (Phase 16)

Administrative controls restricted to users with global platform administrator privileges (`admin` role).

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | /superadmin/stats | Platform-wide aggregate metrics (workspaces, users, properties, sessions) | Admin Only |
| GET | /superadmin/workspaces | Paginated directory of all customer workspaces with asset counts | Admin Only |
| POST | /superadmin/support-sessions | Initiate an audited, time-limited customer support session | Admin Only |
| GET | /superadmin/support-sessions | List active support sessions for the authenticated administrator | Admin Only |
| DELETE | /superadmin/support-sessions/{session_id} | Terminate and revoke an active customer support session | Admin Only |

### Platform Telemetry Stats
```http
GET /api/v1/superadmin/stats
```
#### Response (200 OK)
```json
{
  "total_workspaces": 12,
  "active_workspaces": 12,
  "total_users": 145,
  "total_properties": 28,
  "total_tenancies": 110,
  "active_support_sessions": 1
}
```

### List Customer Workspaces
```http
GET /api/v1/superadmin/workspaces?page=1&limit=50
```
#### Response (200 OK)
```json
[
  {
    "id": "11111111-1111-1111-1111-111111111111",
    "name": "Acme Living",
    "slug": "acme-living",
    "owner_id": "22222222-2222-2222-2222-222222222222",
    "is_active": true,
    "created_at": "2026-11-19T20:00:00Z",
    "updated_at": "2026-11-19T20:00:00Z",
    "role_name": "superadmin",
    "property_count": 4,
    "member_count": 85
  }
]
```

### Launch Support Session
```http
POST /api/v1/superadmin/support-sessions
Content-Type: application/json

{
  "workspace_id": "11111111-1111-1111-1111-111111111111",
  "reason": "Investigating tenant lease renewal discrepancy",
  "duration_minutes": 60,
  "is_read_only": true
}
```
#### Response (201 Created)
```json
{
  "id": "44444444-4444-4444-4444-444444444444",
  "admin_user_id": "00000000-0000-0000-0000-000000000001",
  "workspace_id": "11111111-1111-1111-1111-111111111111",
  "workspace_name": "Acme Living",
  "reason": "Investigating tenant lease renewal discrepancy",
  "is_read_only": true,
  "is_active": true,
  "started_at": "2026-11-21T12:00:00Z",
  "expires_at": "2026-11-21T13:00:00Z"
}
```

### Terminate Support Session
```http
DELETE /api/v1/superadmin/support-sessions/44444444-4444-4444-4444-444444444444
```
#### Response (204 No Content)
