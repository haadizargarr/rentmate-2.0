# RentMate 2.0 — System Architecture & Technical Design

## 1. High-Level Architectural Overview

RentMate 2.0 is designed as a modular, multi-tenant SaaS application built on FastAPI, SQLAlchemy 2.x, PostgreSQL 16, and modern ES6 JavaScript. It balances enterprise-grade tenant isolation with zero-build developer ergonomics.

```mermaid
flowchart TD
    subgraph Clients["Client Tier"]
        Desktop["Desktop Browsers (Chrome / Firefox / Safari / Edge)"]
        Mobile["Mobile & Tablet Browsers (Responsive Viewports)"]
    end

    subgraph Presentation["Presentation Tier (Frontend SPA)"]
        SPA["Native ES6 Single-Page Application (Served at /)"]
        Tailwind["Tailwind CSS UI Layer"]
        APIClient["Centralized API Client (Fetch Wrapper + Headers)"]
        AuthMgr["AuthManager (Session, Role Normalization, Permissions)"]
    end

    subgraph Transport["Transport & Security Ingress"]
        FastAPIApp["FastAPI Application (ASGI Server)"]
        CORSMw["CORS & Error Enveloping Middleware"]
        RouterV1["APIRouter (/api/v1)"]
    end

    subgraph SecurityTier["Authentication & Authorization Tier"]
        JWTDep["JWT Token & HttpOnly Cookie Verifier"]
        WorkspaceDep["Workspace Context Resolver (X-Workspace-ID)"]
        RBACResolver["Dynamic RBAC Engine (104 Granular Permissions)"]
        AntiIDOR["Anti-IDOR Ownership & Assignment Validator"]
    end

    subgraph ServiceTier["Domain Service Tier"]
        AuthSvc["Auth & Invitation Service"]
        PropSvc["Property Hierarchy Engine"]
        TenantSvc["Tenancy & Occupancy Engine"]
        FinanceSvc["Finance, Rent & Deposit Service"]
        ExpenseSvc["Expense Split & Settlement Engine"]
        MaintSvc["Maintenance Workflow Service"]
        DocSvc["Document Storage Service"]
        AuditSvc["Audit Logging Service"]
        AISvc["AI Intelligence Suite (4 Assistants)"]
    end

    subgraph PersistenceTier["Data & Integration Tier"]
        SQLAlchemyORM["SQLAlchemy 2.x Declarative Models"]
        PostgreSQL[("PostgreSQL 16 Database (Alembic Head: o3p4)")]
        FileStorage["File Vault (Local / S3 Compatible)"]
        OpenAIAPI["OpenAI API (gpt-4o-mini) / Deterministic Fallback"]
    end

    Clients --> SPA
    SPA --> Tailwind
    SPA --> AuthMgr
    SPA --> APIClient
    APIClient -->|REST JSON + JWT + X-Workspace-ID| FastAPIApp
    FastAPIApp --> CORSMw
    CORSMw --> RouterV1
    RouterV1 --> JWTDep
    JWTDep --> WorkspaceDep
    WorkspaceDep --> RBACResolver
    RBACResolver --> AntiIDOR
    AntiIDOR --> ServiceTier
    ServiceTier --> SQLAlchemyORM
    ServiceTier --> FileStorage
    AISvc --> OpenAIAPI
    SQLAlchemyORM --> PostgreSQL
```

---

## 2. Request Lifecycle & Execution Pipeline

Every HTTP request traverses an orchestrated sequence of validation, security dependencies, domain execution, and structured response serialization.

```mermaid
sequenceDiagram
    autonumber
    actor User as Client Browser
    participant API as FastAPI Router
    participant Auth as Dependencies (Auth & RBAC)
    participant Service as Domain Service Layer
    participant DB as SQLAlchemy / PostgreSQL

    User->>API: HTTP Request (Method, Path, JSON Body, Bearer Token, X-Workspace-ID)
    API->>API: Validate Request Payload against Pydantic Schema
    alt Invalid Schema / Malformed Payload
        API-->>User: 422 Unprocessable Content (Error Envelope)
    end
    API->>Auth: Resolve Current User (Token Cookie / Header)
    alt Invalid or Expired Token
        Auth-->>User: 401 Unauthorized
    end
    Auth->>Auth: Validate Workspace Membership (X-Workspace-ID)
    alt User Not Member of Workspace
        Auth-->>User: 403 Forbidden (Cross-Tenant Access Denied)
    end
    Auth->>Auth: Evaluate Dynamic RBAC Permissions
    alt Permission Missing
        Auth-->>User: 403 Forbidden (Permission Code Required)
    end
    API->>Service: Execute Business Operation (Validated User, Workspace, DTO)
    Service->>DB: Query / Mutate Records (Scoped by Workspace / Ownership)
    alt Resource Not Found or Foreign Tenant
        DB-->>Service: None
        Service-->>User: 404 Not Found (Anti-IDOR: Obscures Resource Existence)
    end
    alt State Conflict (e.g. Overlapping Tenancy, Closed Charge)
        Service-->>User: 409 Conflict
    end
    DB-->>Service: Success (Commit / Flush)
    Service-->>API: Return Domain Entity / Value Object
    API->>API: Serialize Output through Response Schema
    API-->>User: 200 OK / 201 Created (JSON Payload)
```

---

## 3. Multi-Tenant Workspace Architecture

RentMate 2.0 separates platform administrative operations from individual customer tenant data using a multi-workspace isolation pattern:

```mermaid
flowchart TD
    subgraph PlatformScope["Platform Administration Scope"]
        SuperAdmin["Platform Super Admin (admin role)"]
        Telemetry["Cross-Tenant Telemetry & Aggregate Stats"]
        SupportEngine["Audited Support Elevation Engine"]
    end

    subgraph TenantA["Customer Workspace A (Acme Real Estate)"]
        OwnerA["Property Owner A"]
        ManagerA["Property Manager A"]
        PropsA["Properties / Buildings / Units A"]
        TenantsA["Tenants / Leases / Billing A"]
    end

    subgraph TenantB["Customer Workspace B (Apex Student Housing)"]
        OwnerB["Property Owner B"]
        PropsB["Co-Living Properties / Rooms / Beds B"]
        TenantsB["Households / Roommate Splits B"]
    end

    SuperAdmin -.->|Audited, Time-Limited Session| TenantA
    SuperAdmin -.->|Audited, Time-Limited Session| TenantB
    SuperAdmin --> Telemetry
    SuperAdmin --> SupportEngine

    OwnerA --> PropsA
    OwnerA --> TenantsA
    ManagerA --> PropsA

    OwnerB --> PropsB
    OwnerB --> TenantsB

    TenantA x-- "Hard Partition Fence (X-Workspace-ID)" --x TenantB
```

### Architectural Tenets of Workspace Isolation:
1. **Explicit Scoping:** Every business entity (`Property`, `Tenant`, `RentCharge`, `MaintenanceRequest`) belongs to a specific `Workspace`.
2. **Context Resolution:** The client sends the active workspace identifier via the `X-Workspace-ID` header.
3. **Database Validation:** The backend dependency checks the `workspace_memberships` table. If the authenticated user is not an active member of that workspace, the request is immediately rejected with `403 Forbidden`.
4. **Anti-IDOR Defense:** Lookups across workspace boundaries raise `NotFoundError` (returning HTTP 404 rather than 403). This prevents attackers from enumerating IDs of other customers.
5. **Audited Support Elevation:** Platform Super Admins do not possess ambient access to customer data. To inspect a customer's workspace for debugging, an admin must generate an audited `SupportSession` with a documented operational justification, logged to `audit_logs` with a mandatory expiration timestamp.

---

## 4. Property Hierarchy Engine

RentMate 2.0 implements a flexible 5-tier asset tree accommodating conventional single-family homes, multi-story apartment complexes, and high-density student co-living:

```mermaid
flowchart TD
    P["Property (e.g. Skyline Towers)"]
    B1["Building A (North Wing)"]
    B2["Building B (South Wing)"]
    U1["Unit 101"]
    U2["Unit 102"]
    R1["Room 1 (Master)"]
    R2["Room 2 (Guest)"]
    Bed1["Bed A"]
    Bed2["Bed B"]

    P --> B1
    P --> B2
    P --> U2
    B1 --> U1
    U1 --> R1
    U1 --> R2
    R1 --> Bed1
    R1 --> Bed2

    classDef prop fill:#10b981,stroke:#047857,color:#ffffff,stroke-width:2px;
    classDef bld fill:#3b82f6,stroke:#1d4ed8,color:#ffffff,stroke-width:1px;
    classDef unit fill:#8b5cf6,stroke:#6d28d9,color:#ffffff,stroke-width:1px;
    classDef room fill:#f59e0b,stroke:#b45309,color:#ffffff,stroke-width:1px;
    classDef bed fill:#ef4444,stroke:#b91c1c,color:#ffffff,stroke-width:1px;

    class P prop;
    class B1,B2 bld;
    class U1,U2 unit;
    class R1,R2 room;
    class Bed1,Bed2 bed;
```

### Uniqueness & Eager Tree Assembly:
- **NULL-Safe Uniqueness:** Room and unit numbers must be unique within their container. Using `func.coalesce(Room.building_id, _NULL_UUID)` guarantees uniqueness collision detection works reliably across both PostgreSQL and SQLite fixtures without SQL NULL-equality pitfalls.
- **Tree Loading Optimization:** The hierarchy tree is loaded using SQLAlchemy `selectinload` strategy across all 5 tiers, assembling full property structures in 5 consolidated queries rather than recursive $O(N)$ query loops.
- **Dynamic Occupancy:** Occupancy statuses are derived directly from the date intervals of active `Tenancy` records. Client-submitted occupancy overrides are disallowed.

---

## 5. Security & Cryptographic Architecture

```mermaid
flowchart LR
    subgraph AuthInput["Authentication Ingress"]
        Creds["Email & Password"]
        Bcrypt["bcrypt Password Hashing (Salt + Cost 12)"]
    end

    subgraph Tokens["Session Credentials"]
        JWT["Signed JWT Bearer Token (HS256)"]
        Cookie["HttpOnly, SameSite=Lax Session Cookie"]
    end

    subgraph RBAC["RBAC Engine"]
        RoleTable["7 System Roles + Custom Roles"]
        PermCatalogue["104 Granular Permissions"]
        UserOverrides["Per-User Custom Grants / Denials"]
    end

    Creds --> Bcrypt
    Bcrypt -->|Match| Tokens
    Tokens --> RBAC
    RBAC -->|Resolved Matrix| AccessGranted["Authorized Domain Operation"]
```

- **Password Storage:** Industry-standard `bcrypt` hashing with auto-generated salts.
- **Token Delivery:** Dual delivery (Authorization header for programmatic / mobile clients; HttpOnly cookie for browser sessions).
- **Session Validation:** All requests validate token signature and expiration.
- **Audit Trails:** Immutably records security events (role creation, permission edits, support session elevations, document status updates).
