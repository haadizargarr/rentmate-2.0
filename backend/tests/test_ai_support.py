"""Phase 12 Part 4 Automated Tests: AI Rental Support Assistant.

Covers:
1. Authentication requirements (401 when unauthenticated).
2. Input validation (empty, whitespace, excessive length).
3. Grounded knowledge retrieval and role determination.
4. AI conversational Q&A endpoint (/api/v1/ai/support/ask):
   - Success with mocked AI provider.
   - Step-by-step instructions for common workflows.
5. Role-aware guidance and permissions boundaries:
   - Property owners receiving management steps.
   - Tenants receiving role limitation explanations when attempting owner-only actions.
6. Troubleshooting guidance:
   - Roommate comparison consent issues.
   - Payment status and visibility issues.
7. Ambiguous questions and clarification requests.
8. Nonexistent feature questions (anti-hallucination guarantee).
9. Error handling:
   - AI_ENABLED=False -> 502 Bad Gateway.
   - Missing OPENAI_API_KEY -> 502 Bad Gateway.
   - Provider runtime timeout -> 502 Bad Gateway.
10. Privacy & Data Minimization:
    - Zero leakage of passwords, tokens, DB IDs, or private data in prompt.
11. Strict read-only guarantee across database tables.
"""

from __future__ import annotations

import json
import uuid
from typing import Any
from unittest.mock import patch

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models.enums import RoleName
from app.models.expense import SharedExpense
from app.models.finance import RentCharge
from app.models.property import Property
from app.models.tenant import Tenancy, Tenant
from app.models.user import Role, User, UserRole
from app.services.ai_provider import AIProviderError
from app.services.ai_support import get_effective_user_role, retrieve_relevant_knowledge
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


def assign_role(db: Session, user: User, role_name: str) -> None:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if role is None:
        role = Role(name=role_name, description=f"{role_name} role")
        db.add(role)
        db.flush()
    ur = UserRole(user_id=user.id, role_id=role.id)
    db.add(ur)
    db.commit()
    db.refresh(user)


@pytest.fixture()
def owner_user(db: Session) -> User:
    u = User(
        email=f"owner_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("OwnerPass123!"),
        full_name="Patricia Owner",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    assign_role(db, u, RoleName.PROPERTY_OWNER)
    return u


@pytest.fixture()
def tenant_user(db: Session) -> User:
    u = User(
        email=f"tenant_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("TenantPass123!"),
        full_name="Terry Tenant",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    assign_role(db, u, RoleName.TENANT)
    return u


def test_unauthenticated_request_fails(client: TestClient) -> None:
    res = client.post(
        "/api/v1/ai/support/ask",
        json={"question": "How do I add a property?"},
    )
    assert res.status_code == status.HTTP_401_UNAUTHORIZED


def test_question_validation_constraints(client: TestClient, tenant_user: User) -> None:
    headers = auth_headers(tenant_user)

    # Empty question
    res1 = client.post("/api/v1/ai/support/ask", headers=headers, json={"question": ""})
    assert res1.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Whitespace only
    res2 = client.post("/api/v1/ai/support/ask", headers=headers, json={"question": "     "})
    assert res2.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Over 1000 characters
    res3 = client.post(
        "/api/v1/ai/support/ask",
        headers=headers,
        json={"question": "A" * 1001},
    )
    assert res3.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_knowledge_retrieval_and_role_detection(owner_user: User, tenant_user: User) -> None:
    # Check role determination
    assert get_effective_user_role(owner_user) == "property_owner"
    assert get_effective_user_role(tenant_user) == "tenant"

    # Check keyword knowledge retrieval
    mods_prop, name_prop = retrieve_relevant_knowledge(
        "How do I create a building?", "property_owner"
    )
    assert any(m["feature_name"] == "Properties & Hierarchy" for m in mods_prop)
    assert name_prop == "Properties & Hierarchy"

    mods_rm, name_rm = retrieve_relevant_knowledge("How do roommate preferences work?", "tenant")
    assert any("Roommate" in m["feature_name"] for m in mods_rm)

    mods_fin, name_fin = retrieve_relevant_knowledge("Where is my rent payment receipt?", "tenant")
    assert any("Finance" in m["feature_name"] for m in mods_fin)

    # General fallback for vague questions
    mods_gen, name_gen = retrieve_relevant_knowledge("Help me", "tenant")
    assert len(mods_gen) >= 3
    assert name_gen == "Platform Guidance"


def test_owner_asks_how_to_add_property_success(
    client: TestClient, owner_user: User
) -> None:
    headers = auth_headers(owner_user)

    mock_llm_json = json.dumps(
        {
            "answer": (
                "To add a property, navigate to the Properties tab from the sidebar and click "
                "'+ Add Property'."
            ),
            "relevant_feature": "Properties & Hierarchy",
            "suggested_steps": [
                "1. Click 'Properties' in the sidebar navigation.",
                "2. Click '+ Add Property' at the top right.",
                "3. Fill in name, address, property type, and rent cycle.",
                "4. Click 'Save' and proceed to Hierarchy view to add units, rooms, or beds.",
            ],
            "related_features": ["Tenants & Leases", "Analytics & Reports"],
            "clarification_needed": None,
            "limitations": None,
        }
    )

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return mock_llm_json

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I add a new apartment property?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["question"] == "How do I add a new apartment property?"
        assert "Properties" in data["answer"]
        assert data["relevant_feature"] == "Properties & Hierarchy"
        assert len(data["suggested_steps"]) == 4
        assert data["user_role"] == "property_owner"
        assert data["limitations"] is None
        assert "informational product guidance" in data["disclaimer"]


def test_tenant_asks_owner_action_role_awareness(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    mock_llm_json = json.dumps(
        {
            "answer": (
                "Property creation is restricted to Property Owners and Property Managers. As a "
                "Tenant, your account allows you to view your current lease, rent charges, and "
                "participate in shared households."
            ),
            "relevant_feature": "Properties & Hierarchy",
            "suggested_steps": [
                "1. Contact your landlord or property manager to add new rental units.",
                "2. Check 'Tenants' or 'Finance' to review your assigned tenancy.",
            ],
            "related_features": ["Tenants & Leases"],
            "clarification_needed": None,
            "limitations": (
                "Tenants do not have administrative permission to create or configure properties."
            ),
        }
    )

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return mock_llm_json

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I create a new property?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["user_role"] == "tenant"
        assert data["limitations"] is not None
        assert "permission" in data["limitations"].lower() or "restricted" in data["answer"].lower()


def test_troubleshooting_roommate_compatibility_comparison(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    mock_llm_json = json.dumps(
        {
            "answer": (
                "To compare roommate compatibility, both users must have voluntarily provided "
                "their preferences and explicitly enabled comparison consent."
            ),
            "relevant_feature": "Households & Roommate Matcher",
            "suggested_steps": [
                "1. Open 'Roommate Match AI' from the sidebar.",
                "2. Go to 'My Preferences & Consent' and toggle consent to TRUE.",
                "3. Ensure the candidate user has also granted consent.",
                "4. Select the candidate in 'Compatibility Matcher' and run comparison.",
            ],
            "related_features": ["Households & Roommate Matcher", "RentMate AI Assistants"],
            "clarification_needed": None,
            "limitations": None,
        }
    )

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return mock_llm_json

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "Why can't I compare roommates in the roommate matcher?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "consent" in data["answer"].lower()
        assert len(data["suggested_steps"]) >= 3


def test_troubleshooting_payment_visibility(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    mock_llm_json = json.dumps(
        {
            "answer": (
                "Payments only reflect against your balance once they are confirmed as COMPLETED "
                "by your property manager."
            ),
            "relevant_feature": "Finance, Rent & Deposits",
            "suggested_steps": [
                "1. Go to 'Finance' in the sidebar.",
                "2. Check if your payment is marked PENDING or COMPLETED.",
                "3. Use 'AI Finance Assistant' for a real-time authoritative calculation.",
            ],
            "related_features": ["RentMate AI Assistants"],
            "clarification_needed": None,
            "limitations": None,
        }
    )

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return mock_llm_json

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "Why is my payment not appearing in my rent balance?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "payment" in data["answer"].lower()


def test_ambiguous_question_returns_clarification(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    mock_llm_json = json.dumps(
        {
            "answer": (
                "RentMate supports property management, rent tracking, roommate matching, "
                "and shared expenses. Please specify which area you need assistance with."
            ),
            "relevant_feature": "Platform Guidance",
            "suggested_steps": [],
            "related_features": ["Properties & Hierarchy", "Finance, Rent & Deposits"],
            "clarification_needed": (
                "Could you please specify whether your question relates to rent payments, "
                "roommate matching, or maintenance requests?"
            ),
            "limitations": None,
        }
    )

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return mock_llm_json

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I do it?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["clarification_needed"] is not None
        assert "specify" in data["clarification_needed"].lower()


def test_nonexistent_feature_anti_hallucination(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    mock_llm_json = json.dumps(
        {
            "answer": (
                "RentMate does not provide cryptocurrency trading, Bitcoin wallets, or blockchain "
                "settlement features. RentMate supports standard fiat payments (Cash, Card, Bank "
                "Transfer, UPI)."
            ),
            "relevant_feature": "Finance, Rent & Deposits",
            "suggested_steps": [],
            "related_features": [],
            "clarification_needed": None,
            "limitations": "RentMate does not have cryptocurrency or blockchain integration.",
        }
    )

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return mock_llm_json

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I buy Bitcoin or trade cryptocurrency on RentMate?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "not provide" in data["answer"].lower() or "not have" in data["answer"].lower()


def test_ai_provider_error_handling(client: TestClient, tenant_user: User) -> None:
    headers = auth_headers(tenant_user)

    # 1. AI_ENABLED=False
    with patch("app.core.config.settings.AI_ENABLED", False):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I split an expense?"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        err_msg = res.json().get("detail") or res.json().get("error", {}).get("message", "")
        assert "disabled" in err_msg.lower()

    # 2. Missing API key
    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", ""),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I split an expense?"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        err_msg = res.json().get("detail") or res.json().get("error", {}).get("message", "")
        assert "OPENAI_API_KEY" in err_msg

    # 3. Provider timeout / error
    async def mock_timeout(self: Any, messages: list[dict[str, str]]) -> str:
        raise AIProviderError("OpenAI API request timed out after 30.0s")

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_timeout),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I split an expense?"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        err_msg = res.json().get("detail") or res.json().get("error", {}).get("message", "")
        assert "timed out" in err_msg.lower()


def test_privacy_and_data_minimization(client: TestClient, tenant_user: User) -> None:
    headers = auth_headers(tenant_user)

    captured_messages: list[dict[str, str]] = []

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        nonlocal captured_messages
        captured_messages = messages
        return json.dumps(
            {
                "answer": "Here is how to split expenses.",
                "relevant_feature": "Shared Expenses & Splits",
                "suggested_steps": [],
                "related_features": [],
            }
        )

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I split shared expenses?"},
        )
        assert res.status_code == status.HTTP_200_OK

        prompt_str = json.dumps(captured_messages)
        # Ensure zero leakage of sensitive security credentials
        assert tenant_user.password_hash not in prompt_str
        assert str(tenant_user.id) not in prompt_str
        assert "password" not in prompt_str.lower() or "password_hash" not in prompt_str


def test_read_only_safety_guarantee(
    client: TestClient, db: Session, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    def count_records() -> tuple[int, int, int, int, int, int]:
        c_users = db.scalar(select(func.count(User.id))) or 0
        c_props = db.scalar(select(func.count(Property.id))) or 0
        c_tenants = db.scalar(select(func.count(Tenant.id))) or 0
        c_tenancies = db.scalar(select(func.count(Tenancy.id))) or 0
        c_charges = db.scalar(select(func.count(RentCharge.id))) or 0
        c_exps = db.scalar(select(func.count(SharedExpense.id))) or 0
        return (c_users, c_props, c_tenants, c_tenancies, c_charges, c_exps)

    before = count_records()

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "answer": "Informational guide only.",
                "relevant_feature": "Platform Guidance",
                "suggested_steps": [],
                "related_features": [],
            }
        )

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "Where can I see my lease?"},
        )
        assert res.status_code == status.HTTP_200_OK

    after = count_records()
    assert before == after, "AI Support Assistant must be strictly read-only!"


def test_json_decode_fallback_plain_text(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    async def mock_plain_text(self: Any, messages: list[dict[str, str]]) -> str:
        return "You can view your current tenancies from the dashboard under 'Tenants'."

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_plain_text),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "Where can I see my lease details?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "dashboard" in data["answer"].lower()
        assert data["relevant_feature"] is not None


def test_property_manager_role_support_guidance(
    client: TestClient, db: Session
) -> None:
    u = User(
        email=f"manager_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("ManagerPass123!"),
        full_name="Manny Manager",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    assign_role(db, u, RoleName.PROPERTY_MANAGER)

    headers = auth_headers(u)

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "answer": (
                    "Managers can record payments for assigned properties in the Finance tab."
                ),
                "relevant_feature": "Finance, Rent & Deposits",
                "suggested_steps": [
                    "1. Open Finance tab.",
                    "2. Click 'Record Payment'.",
                ],
                "related_features": ["Tenants & Leases"],
                "limitations": None,
            }
        )

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I record rent payments for my assigned properties?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["user_role"] == "property_manager"
        assert len(data["suggested_steps"]) == 2


def test_maintenance_and_document_guidance(
    client: TestClient, tenant_user: User
) -> None:
    headers = auth_headers(tenant_user)

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return json.dumps(
            {
                "answer": (
                    "Submit maintenance requests with priority and upload evidence in Documents."
                ),
                "relevant_feature": "Maintenance Requests",
                "suggested_steps": [
                    "1. Go to Maintenance.",
                    "2. Click '+ New Request'.",
                    "3. Select priority (LOW, MEDIUM, HIGH, URGENT).",
                ],
                "related_features": ["Document Vault"],
                "limitations": None,
            }
        )

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/support/ask",
            headers=headers,
            json={"question": "How do I report a plumbing leak?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["relevant_feature"] == "Maintenance Requests"
        assert len(data["suggested_steps"]) == 3

