# RentMate 2.0 — AI Assistants & Intelligence Suite

## 1. Architectural Philosophy & Design Principles

RentMate 2.0 integrates artificial intelligence directly into the rental and roommate lifecycle. Rather than treating AI as a superficial chatbot widget, RentMate adheres to strict enterprise software design principles:

1. **Decoupled Provider Abstraction (`BaseAIProvider`):** The application core interacts exclusively with an abstract provider interface. The active implementation (`OpenAIProvider`) connects to OpenAI's Chat Completions API (`gpt-4o-mini`).
2. **Deterministic Offline Fallbacks (`MockAIProvider`):** If an API key is unconfigured, rate-limited, or unreachable, the system automatically falls back to deterministic, domain-accurate mock responses without throwing HTTP 500 errors.
3. **Strict Read-Only Execution:** AI assistants never perform direct state mutations (e.g. creating tenancies or charging cards). They analyze authoritative database records and return structured guidance.
4. **Structured Schema Validation:** All model outputs are parsed through Pydantic v2 schemas (`app.schemas.ai`) before reaching the frontend. Ill-formed JSON or hallucinations outside the schema are caught and remediated.
5. **Privacy & Explicit Consent:** Roommate matching and financial querying enforce strict user boundaries. Roommate preferences are never compared without mutual consent.

```mermaid
flowchart TD
    subgraph Client["Client (Browser ES6)"]
        UI["UI Modal / Assistant Card"]
    end

    subgraph API["FastAPI Transport Layer"]
        Router["AI API Router (/api/v1/ai/*)"]
        Auth["JWT & Workspace Auth Dependency"]
        Schema["Pydantic Input Validation"]
    end

    subgraph Service["Service Layer (Business Logic)"]
        AIService["AI Service Layer (Listing / Finance / Roommate / Support)"]
        DBQuery["Authoritative SQL Query (Decimal-Safe Math)"]
        PromptBuilder["Prompt Builder & Input Sanitizer"]
    end

    subgraph Provider["AI Provider Abstraction"]
        ProviderInt["BaseAIProvider Interface"]
        OpenAIImpl["OpenAIProvider (gpt-4o-mini)"]
        MockImpl["MockAIProvider (Deterministic Fallback)"]
    end

    UI -->|JSON Request + Auth Token| Router
    Router --> Auth
    Auth --> Schema
    Schema --> AIService
    AIService --> DBQuery
    AIService --> PromptBuilder
    PromptBuilder --> ProviderInt
    ProviderInt -->|Live API Key| OpenAIImpl
    ProviderInt -->|Key Missing / Network Err| MockImpl
    OpenAIImpl -->|Parsed JSON| AIService
    MockImpl -->|Deterministic JSON| AIService
    AIService -->|Validated Pydantic Model| Router
    Router -->|Structured JSON Response| UI
```

---

## 2. Assistant 1: Rental Listing Copywriter

- **Endpoint:** `POST /api/v1/ai/listing/generate`
- **Authorized Roles:** `property_owner`, `property_manager`, `admin`
- **Service Module:** `app.services.ai_listing`
- **Frontend Controller:** `frontend/js/properties/ai_listing.js`

### Purpose & Capabilities
Generates marketing-ready rental listings directly from property specifications (property type, address, bedrooms, bathrooms, square footage, amenities, pet policies, and pricing). Eliminates landlord writer's block and guarantees consistent portfolio presentation.

### Technical Specification
- **Input Parameters:**
  ```json
  {
    "property_name": "Sunset Heights Apartment 4B",
    "property_type": "APARTMENT",
    "bedrooms": 2,
    "bathrooms": 2,
    "rent_amount": 2400.00,
    "amenities": ["In-unit Laundry", "Balcony", "Covered Parking", "Gym"],
    "pet_policy": "Cats allowed, dogs under 25 lbs",
    "neighborhood": "Downtown Arts District"
  }
  ```
- **Output Schema (`ListingResponse`):**
  - `title` (str, max 8 words): High-impact headline.
  - `summary` (str, 1-2 sentences): Elevator pitch for mobile previews.
  - `description` (str, 150-250 words): Rich description highlighting light, lifestyle, and layout.
  - `selling_points` (list[str], 3-5 items): Bulleted key highlights.
- **Resilience:** If OpenAI is unavailable, `MockAIProvider` synthesizes a deterministic, grammatically flawless listing tailored specifically to the submitted property type and amenities.

---

## 3. Assistant 2: Roommate Compatibility Matcher

- **Endpoint:** `POST /api/v1/ai/roommates/compatibility`
- **Authorized Roles:** `tenant`, `roommate`, `property_owner`, `property_manager`, `admin`
- **Service Module:** `app.services.ai_compatibility`
- **Frontend Controller:** `frontend/js/roommates/roommate.js`

### Purpose & Capabilities
Assesses living compatibility between co-living candidates across 13 lifestyle dimensions, identifying shared values, potential points of friction, and actionable compromise recommendations.

### The 13 Lifestyle Dimensions
1. **Cleanliness Expectations** (e.g. daily cleaning vs. weekly chores)
2. **Sleeping & Waking Schedule** (early bird vs. night owl)
3. **Noise Tolerance** (quiet study environment vs. casual music/gaming)
4. **Social Activity Preferences** (home as sanctuary vs. frequent gatherings)
5. **Guests & Visitor Expectations** (advance notice rules, overnight policies)
6. **Smoking Preferences** (strictly non-smoking vs. outdoor only)
7. **Pet Preferences** (allergies, pet ownership, comfort around animals)
8. **Shared vs. Private Spaces** (communal cooking vs. private refrigeration)
9. **Furnishing Preferences** (fully furnished vs. bringing personal furniture)
10. **Living Arrangements** (room sharing vs. private bedroom)
11. **Accommodation Budget** (monthly rent tolerance interval)
12. **Shared Expense Expectations** (equal splits vs. itemized consumption)
13. **Rent Payment Habits** (early payment vs. on due date)

### Privacy & Consent Verification
- Tenants must set `allow_matching: true` before their profile can be evaluated.
- Candidate profiles are anonymized during evaluation; sensitive personal identifiers (phone numbers, full addresses) are stripped.

### Output Schema (`CompatibilityResult`)
- `score` (int, 0-100): Weighted overall alignment index.
- `compatibility_level` (str): `EXCELLENT` (>=80), `MODERATE` (60-79), or `LOW` (<60).
- `strengths` (list[str]): Key lifestyle alignments.
- `potential_conflicts` (list[str]): Divergent habits requiring discussion.
- `recommendations` (list[str]): Practical house rules or compromises.

---

## 4. Assistant 3: Rental & Expense Finance Advisor

- **Endpoint:** `POST /api/v1/ai/finance/ask`
- **Authorized Roles:** All authenticated roles (responses scoped strictly by tenancy/workspace)
- **Service Module:** `app.services.ai_finance`
- **Frontend Controller:** `frontend/js/finance/ai_finance.js`

### Purpose & Capabilities
Allows property owners and tenants to query their financial records in plain English (e.g. *"What are my outstanding balances this month?"*, *"How much have I spent on groceries and utilities?"*, *"Summarize my rent payments for Q3"*).

### Deterministic Calculation Engine
To prevent hallucinated numbers:
1. The service queries the SQL database directly for relevant `RentCharge`, `Payment`, `SharedExpense`, and `Settlement` records.
2. Totals, overdue amounts, paid amounts, and category distributions are computed using Python `Decimal` arithmetic with `ROUND_HALF_UP`.
3. The verified numbers and category breakdowns are injected into the prompt context alongside the user's question.
4. The LLM generates the conversational narrative while echoing the verified database figures.

### Output Schema (`FinanceQuestionResponse`)
- `answer` (str): Concise conversational explanation.
- `figures` (`FinancialFigures`):
  - `total_billed`: Exact decimal sum of rent charges.
  - `total_paid`: Exact decimal sum of completed payments.
  - `balance_due`: Net outstanding balance.
  - `currency`: Workspace currency symbol (e.g. USD, INR, EUR).
- `breakdowns` (list[`CategoryBreakdown`]): Itemized totals by expense category (Rent, Utilities, Groceries, Internet, Maintenance).

---

## 5. Assistant 4: In-App Rental Support Guide

- **Endpoint:** `POST /api/v1/ai/support/ask`
- **Authorized Roles:** All authenticated roles
- **Service Module:** `app.services.ai_support`
- **Frontend Controller:** `frontend/js/support/ai_support.js`

### Purpose & Capabilities
Provides role-aware product guidance, troubleshooting steps, and operational explanations directly within the application. Grounded in an authoritative knowledge base of RentMate's actual modules.

### Knowledge Base Modules
1. **Properties & Hierarchy:** Explains the Property -> Building -> Unit -> Room -> Bed asset tree.
2. **Tenants & Leases:** Walkthroughs for onboarding tenants, creating tenancy contracts, and occupancy derivation.
3. **Rent Billing & Payments:** Guidance on charge generation, recording payments, and receipts.
4. **Shared Expenses & Settlements:** Explaining split calculation rules (equal, percentage, fixed) and debt settlement matrices.
5. **Maintenance Requests:** Work order ticket submission, severity levels, and lifecycle status changes.
6. **Document Vault:** Secure upload categories, versioning, and verification stamps.
7. **Role-Based Access Control:** Role hierarchy, granular permission codes, and custom role creation.
8. **Workspaces & Multitenancy:** Explains customer workspace isolation and support session elevation.

### Output Schema (`SupportQuestionResponse`)
- `answer` (str): Plain-language procedural guidance.
- `feature_name` (str): Primary RentMate module referenced.
- `steps` (list[str]): Numbered step-by-step click path.
- `related_features` (list[str]): Ancillary modules that may assist the user.
- `role_guidance` (str): Role-specific notes (e.g. informing a tenant that only owners can add properties).

---

## 6. Testing & Quality Verification

All four AI assistants are rigorously tested in both backend integration tests and frontend unit tests:
- **Backend Tests:**
  - `backend/tests/test_ai_listing.py` (live provider + mock fallback)
  - `backend/tests/test_ai_compatibility.py` (consent verification + 13-dimension scoring)
  - `backend/tests/test_ai_finance.py` (decimal accuracy + SQL record assembly)
  - `backend/tests/test_ai_support.py` (knowledge base grounding + role filtering)
- **Frontend Tests:**
  - `frontend/tests/ai_listing.test.js` (DOM rendering, XSS sanitization, validation)
  - `frontend/tests/ai_finance.test.js` (figure formatting, overdue alerts, category pills)
  - `frontend/tests/ai_support.test.js` (step cards, feature badges, role title-casing)
  - `frontend/tests/roommate.test.js` (budget validation, alignment score color-coding)
