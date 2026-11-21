"""AI Rental Support Assistant Service.

Provides intelligent in-app guidance, navigation assistance, feature explanations,
and role-aware troubleshooting grounded strictly in authoritative RentMate features.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import RoleName
from app.models.user import User
from app.schemas.ai import SupportQuestionResponse
from app.services.ai_listing import _get_provider
from app.services.ai_provider import AIProviderError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Authoritative RentMate Knowledge Base
# ---------------------------------------------------------------------------

RENTMATE_KNOWLEDGE_MODULES: dict[str, dict[str, Any]] = {
    "properties_hierarchy": {
        "feature_name": "Properties & Hierarchy",
        "keywords": [
            "property",
            "building",
            "unit",
            "room",
            "bed",
            "hierarchy",
            "add property",
            "create building",
            "real estate",
        ],
        "authorized_roles": ["property_owner", "property_manager", "admin"],
        "summary": (
            "RentMate organizes rental assets in a strict hierarchy: Property -> Building "
            "(optional) -> Unit (optional) -> Room -> Bed. Occupancy is never set directly; "
            "it is dynamically computed from active tenancies."
        ),
        "steps": [
            "1. Navigate to 'Properties' from the sidebar.",
            "2. Click '+ Add Property' and enter property name, type (Apartment, House, PG, "
            "Hostel, etc.), address, currency, and rent cycle.",
            "3. Click on the created property to open Hierarchy view.",
            "4. Add Buildings (floors/blocks), Units (apartments), Rooms (Single, Double, "
            "Dorm, Studio), and Beds as needed.",
        ],
        "role_notes": (
            "Only Property Owners and Property Managers can add or manage properties and units. "
            "Tenants only view the property/room linked to their active lease."
        ),
    },
    "tenants_tenancies": {
        "feature_name": "Tenants & Leases",
        "keywords": [
            "tenant",
            "tenancy",
            "lease",
            "occupancy",
            "contract",
            "register tenant",
            "create tenancy",
            "difference between tenant and tenancy",
        ],
        "authorized_roles": ["property_owner", "property_manager", "admin"],
        "summary": (
            "A 'Tenant' is the personal renter profile (name, email, phone, ID number, "
            "emergency contacts). A 'Tenancy' is the legal occupancy lease agreement linking a "
            "tenant to a specific property, room, or bed for a date range with agreed monthly "
            "rent and security deposit."
        ),
        "steps": [
            "1. Navigate to 'Tenants' from the sidebar.",
            "2. Click '+ Register Tenant' to add the tenant's personal and contact details.",
            "3. Open the tenant's record and click 'Create Tenancy'.",
            "4. Select the target property, unit/room/bed, start date, end date, monthly rent, "
            "and security deposit.",
            "5. Save to activate the lease. The room/bed occupancy updates automatically.",
        ],
        "role_notes": (
            "Property Owners and Managers manage tenant registrations and leases. Tenants can "
            "view their own active and historical leases."
        ),
    },
    "finance_rent_deposits": {
        "feature_name": "Finance, Rent & Deposits",
        "keywords": [
            "finance",
            "rent",
            "payment",
            "deposit",
            "security deposit",
            "receipt",
            "charge",
            "overdue",
            "record payment",
            "refund",
            "retention",
            "why is payment not appearing",
        ],
        "authorized_roles": ["property_owner", "property_manager", "admin", "tenant"],
        "summary": (
            "Rent Charges represent monthly rental dues. Payments are recorded against rent "
            "charges using cash, card, bank transfer, or UPI. Security deposits are managed in "
            "separate deposit transactions (PAYMENT, REFUND, RETENTION) and are NEVER conflated "
            "with ordinary rent."
        ),
        "steps": [
            "1. Navigate to 'Finance' from the sidebar.",
            "2. View Rent Charges tab for billed, paid, and overdue balances.",
            "3. Managers click 'Record Payment' to credit a rent charge and generate a receipt.",
            "4. Security deposits are tracked on the Deposits tab: held = payments - refunds - "
            "retentions.",
        ],
        "troubleshooting": (
            "Payments will only reduce outstanding rent once marked COMPLETED. If a payment is "
            "pending or cancelled, the rent charge remains unpaid. Tenants can also ask the 'AI "
            "Finance Assistant' for real-time breakdowns."
        ),
        "role_notes": (
            "Property Owners and Managers create charges and record payments/refunds. Tenants "
            "view invoices, receipts, and deposit balances."
        ),
    },
    "households_roommates": {
        "feature_name": "Households & Roommate Matcher",
        "keywords": [
            "household",
            "roommate",
            "roommates",
            "compatibility",
            "living preference",
            "sleep",
            "cleanliness",
            "noise",
            "compare roommates",
            "why cant i compare roommates",
        ],
        "authorized_roles": ["tenant", "roommate", "property_owner", "admin"],
        "summary": (
            "A Household groups tenants sharing an apartment or living space. The AI Roommate "
            "Compatibility Assistant allows tenants to find compatible roommates based on "
            "voluntary lifestyle habits (sleep schedule, cleanliness, study habits, noise "
            "tolerance) with strict dual explicit consent."
        ),
        "steps": [
            "1. Navigate to 'Roommate Match AI' from the sidebar.",
            "2. Complete 'My Preferences & Consent' and enable 'Allow Roommate Compatibility "
            "Comparisons' (consent: true).",
            "3. Switch to 'Compatibility Matcher' tab to discover consenting candidates.",
            "4. Select a candidate and click 'Compare Compatibility' to view alignment scores, "
            "pros, potential friction points, and recommendations.",
        ],
        "troubleshooting": (
            "If you cannot compare with another user, verify: (a) you have granted consent, (b) "
            "the target user has also granted consent, and (c) you are not comparing with yourself."
        ),
        "role_notes": (
            "Available to all authenticated tenants. House managers create households; tenants "
            "manage their own voluntary preferences."
        ),
    },
    "shared_expenses_settlements": {
        "feature_name": "Shared Expenses & Splits",
        "keywords": [
            "expense",
            "split",
            "shared expense",
            "settlement",
            "debt",
            "groceries",
            "internet",
            "utilities",
            "who owes who",
            "settle balance",
        ],
        "authorized_roles": ["tenant", "roommate", "admin"],
        "summary": (
            "Household members can log shared expenses paid upfront by one person and split "
            "equally, by percentage, or custom amounts. Net balance determines who owes who. "
            "Settlements record debt payoffs between members."
        ),
        "steps": [
            "1. Navigate to 'Shared Expenses' from the sidebar.",
            "2. Click '+ Add Expense', enter the title, category, total amount, and expense date.",
            "3. Select participants and the split method (Equal, Percentage, Custom).",
            "4. Save to update balances. When a roommate pays back, record a 'Settlement' to clear "
            "the balance.",
        ],
        "role_notes": (
            "Available to all tenants who are active members of a household."
        ),
    },
    "maintenance": {
        "feature_name": "Maintenance Requests",
        "keywords": [
            "maintenance",
            "repair",
            "broken",
            "plumbing",
            "electrical",
            "leak",
            "appliance",
            "ticket",
            "request",
        ],
        "authorized_roles": ["tenant", "property_owner", "property_manager", "admin"],
        "summary": (
            "Tenants submit maintenance tickets with priority (LOW, MEDIUM, HIGH, URGENT) and "
            "category (Plumbing, Electrical, HVAC, Internet, etc.). Owners and managers track, "
            "assign contractors, update status, and log resolution costs."
        ),
        "steps": [
            "1. Navigate to 'Maintenance' from the sidebar.",
            "2. Click '+ New Request', specify property/unit, category, priority, and "
            "issue details.",
            "3. Track status updates: OPEN -> IN_PROGRESS -> RESOLVED -> CLOSED.",
        ],
        "role_notes": (
            "Tenants submit and monitor requests. Owners and managers update statuses, assign "
            "work, and record contractor costs."
        ),
    },
    "documents": {
        "feature_name": "Document Vault",
        "keywords": [
            "document",
            "contract",
            "agreement",
            "id",
            "upload",
            "verification",
            "pdf",
            "utility bill",
            "receipt",
        ],
        "authorized_roles": ["tenant", "property_owner", "property_manager", "admin"],
        "summary": (
            "Secure document repository for leases, IDs, utility bills, and inspection forms. "
            "Supports visibility controls (Tenant Visible vs Owner/Manager Only) and verification "
            "workflows (PENDING, VERIFIED, REJECTED)."
        ),
        "steps": [
            "1. Navigate to 'Documents' from the sidebar.",
            "2. Click '+ Upload Document' and select the category and visibility.",
            "3. Owners and managers review pending documents and mark them Verified or Rejected.",
        ],
        "role_notes": (
            "Tenants can upload identification and personal documents. Owners/managers verify them."
        ),
    },
    "analytics": {
        "feature_name": "Analytics & Reports",
        "keywords": [
            "analytics",
            "report",
            "metrics",
            "occupancy rate",
            "revenue",
            "collection rate",
            "trends",
            "dashboard",
        ],
        "authorized_roles": ["property_owner", "property_manager", "admin"],
        "summary": (
            "Analytics dashboard provides portfolio metrics: Occupancy rates across units/beds, "
            "rent collection efficiency, outstanding arrears, maintenance resolution times, and "
            "expense category distributions."
        ),
        "steps": [
            "1. Navigate to 'Analytics' from the sidebar.",
            "2. Filter by property or date range (Last 30 Days, Year-to-Date, etc.).",
            "3. Review occupancy cards, financial summaries, and SVG trend charts.",
        ],
        "role_notes": (
            "Geared for Property Owners and Property Managers to monitor portfolio performance."
        ),
    },
    "ai_assistants": {
        "feature_name": "RentMate AI Assistants",
        "keywords": [
            "ai",
            "assistant",
            "ai listing",
            "roommate match",
            "ai finance",
            "ai support",
            "capabilities",
            "what can ai do",
        ],
        "authorized_roles": ["property_owner", "property_manager", "tenant", "roommate", "admin"],
        "summary": (
            "RentMate features 4 specialized AI assistants:\n"
            "1. AI Rental Listing Assistant: Generates catchy titles, descriptions, and highlights "
            "for property listings (located in Properties).\n"
            "2. AI Roommate Compatibility Assistant: Analyzes lifestyle compatibility between "
            "consenting tenants (located in Roommate Match AI).\n"
            "3. AI Rental & Expense Assistant: Answers conversational questions about rent "
            "balances, overdue dues, deposits, and split net balances (located in AI Finance "
            "Assistant).\n"
            "4. AI Rental Support Assistant: In-app product guide and troubleshooting assistant "
            "(located in AI Rental Support)."
        ),
        "steps": [
            "Select the specialized assistant from the sidebar corresponding to your task.",
        ],
        "role_notes": "All assistants are read-only and enforce verified RBAC permissions.",
    },
}


def get_effective_user_role(user: User) -> str:
    """Identify the user's primary effective role for role-aware support guidance."""
    if user.has_role(RoleName.ADMIN):
        return "admin"
    if user.has_role(RoleName.PROPERTY_OWNER):
        return "property_owner"
    if user.has_role(RoleName.PROPERTY_MANAGER):
        return "property_manager"
    if user.has_role(RoleName.TENANT):
        return "tenant"
    if user.has_role(RoleName.ROOMMATE):
        return "roommate"
    return "tenant"


def retrieve_relevant_knowledge(
    question: str, role: str
) -> tuple[list[dict[str, Any]], str | None]:
    """Match user question against RentMate knowledge base and identify role boundaries."""
    q_lower = question.lower()
    matched_modules: list[dict[str, Any]] = []
    primary_feature: str | None = None

    for _key, mod in RENTMATE_KNOWLEDGE_MODULES.items():
        score = sum(1 for kw in mod["keywords"] if kw in q_lower)
        if score > 0:
            matched_modules.append(mod)
            if primary_feature is None:
                primary_feature = str(mod["feature_name"])

    # Fallback to general modules if no direct keyword match
    if not matched_modules:
        matched_modules = [
            RENTMATE_KNOWLEDGE_MODULES["properties_hierarchy"],
            RENTMATE_KNOWLEDGE_MODULES["tenants_tenancies"],
            RENTMATE_KNOWLEDGE_MODULES["finance_rent_deposits"],
            RENTMATE_KNOWLEDGE_MODULES["ai_assistants"],
        ]
        primary_feature = "Platform Guidance"

    return matched_modules, primary_feature


async def answer_support_question(
    db: Session, user: User, question: str
) -> SupportQuestionResponse:
    """Provide grounded, role-aware support guidance for RentMate."""
    try:
        provider = _get_provider()
    except AIProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    role = get_effective_user_role(user)
    knowledge_modules, primary_feature = retrieve_relevant_knowledge(question, role)

    # Compile structured context
    context_str = json.dumps(
        [
            {
                "module": m["feature_name"],
                "summary": m["summary"],
                "steps": m.get("steps", []),
                "role_notes": m.get("role_notes", ""),
                "troubleshooting": m.get("troubleshooting", ""),
                "authorized_roles": m.get("authorized_roles", []),
            }
            for m in knowledge_modules
        ],
        indent=2,
    )

    system_prompt = (
        "You are the RentMate AI Rental Support Assistant. Your mission is to provide accurate, "
        "polite, and actionable in-app product support, feature explanations, and "
        "troubleshooting guidance for the RentMate rental and roommate management platform.\n\n"
        "STRICT GROUNDING & SECURITY RULES:\n"
        "1. Base your answers EXCLUSIVELY on the verified RentMate knowledge context provided "
        "below. Do NOT invent nonexistent features, external integrations, settings, or buttons.\n"
        "2. ROLE AWARENESS: The authenticated user's verified role is: '" + role + "'.\n"
        "   - If the user asks to perform an action their role does NOT have permission for "
        "(e.g. a tenant asking how to add a property or create a rent charge), clearly explain in "
        "the 'limitations' field and in the answer that this action requires a Property Owner or "
        "Manager account, and explain what the user CAN do.\n"
        "3. Provide clear, numbered steps in 'suggested_steps' when explaining how to complete a "
        "workflow.\n"
        "4. If the question asks about something not offered by RentMate (e.g. crypto, flights, "
        "mortgages), state clearly that RentMate does not provide this capability.\n"
        "5. If the user's question is vague, ambiguous, or lacks context, provide a helpful "
        "general answer and specify 'clarification_needed'.\n"
        "6. Do NOT expose internal technical details, passwords, secret keys, or database IDs.\n"
        "7. Format your response strictly as valid JSON adhering to this schema:\n"
        "{\n"
        '  "answer": "Detailed, polite, markdown-formatted conversational answer",\n'
        '  "relevant_feature": "Name of main RentMate module or feature",\n'
        '  "suggested_steps": ["Step 1 description", "Step 2 description"],\n'
        '  "related_features": ["Feature name 1", "Feature name 2"],\n'
        '  "clarification_needed": null or "Question asking for more details if ambiguous",\n'
        '  "limitations": null or "Role-based restriction explanation"\n'
        "}"
    )

    user_message = (
        f"Authenticated User Role: {role}\n"
        f"User Question: {question.strip()}\n\n"
        f"Authoritative RentMate Knowledge:\n{context_str}\n\n"
        "Provide your grounded support response in valid JSON."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        raw_response = await provider.chat(messages)
    except AIProviderError as exc:
        logger.error("AI provider error during support question: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI service error: {exc}",
        ) from exc
    except Exception as exc:
        logger.error("Unexpected error in AI support service: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI provider request failed: {exc}",
        ) from exc

    # Parse JSON response
    clean_json = raw_response.strip()
    if clean_json.startswith("```"):
        lines = clean_json.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        clean_json = "\n".join(lines).strip()

    try:
        parsed = json.loads(clean_json)
        if not isinstance(parsed, dict):
            parsed = {"answer": clean_json}
    except json.JSONDecodeError:
        parsed = {"answer": clean_json}

    answer = str(parsed.get("answer", clean_json))
    feature = str(parsed.get("relevant_feature", primary_feature or "RentMate Platform"))
    steps = [str(s) for s in parsed.get("suggested_steps", []) if s]
    related = [str(r) for r in parsed.get("related_features", []) if r]
    clarification = parsed.get("clarification_needed")
    if clarification:
        clarification = str(clarification)
    limitations = parsed.get("limitations")
    if limitations:
        limitations = str(limitations)

    return SupportQuestionResponse(
        question=question.strip(),
        answer=answer,
        relevant_feature=feature,
        suggested_steps=steps,
        related_features=related,
        clarification_needed=clarification,
        limitations=limitations,
        user_role=role,
    )
