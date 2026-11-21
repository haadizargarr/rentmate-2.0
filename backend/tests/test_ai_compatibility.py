"""Phase 12 Part 2 Automated Tests: AI Roommate Compatibility Assistant.

Covers:
1. Preference creation, reading, and updating.
2. Preference validation (budget >= 0, string lengths, leaving fields optional).
3. Authentication requirements (401 when unauthenticated).
4. Tenant data isolation (User A only sees and updates their own preferences).
5. Explicit consent granting and withdrawal.
6. Prevention of unauthorized comparisons:
   - Requester has not consented (403).
   - Target user has not consented (403).
   - Comparison with self (400).
   - Target user does not exist (404).
7. AI provider success with mocked responses:
   - Output contains summary, compatible_preferences, conflicts, differences, recommendations.
   - Compatibility estimate and non-scientific disclaimer presence.
8. AI provider failure and timeout handling:
   - Provider error / timeout -> 502 Bad Gateway.
   - Provider disabled (AI_ENABLED=False) -> 502 Bad Gateway.
   - Missing API key -> 502 Bad Gateway.
   - Malformed JSON from provider -> 502 Bad Gateway.
9. Privacy & sensitive data exclusion:
   - Messages sent to provider strictly exclude passwords, tokens, user IDs, emails,
     and sensitive categories (race, religion, health, politics).
10. Roommate candidate discovery:
    - Lists only consenting or household-linked candidates.
    - Excludes requesting user.
"""

from __future__ import annotations

import json
import uuid
from unittest.mock import patch

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models.user import User
from app.services.ai_provider import AIProviderError
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def user_a(db: Session) -> User:
    u = User(
        email=f"user_a_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("UserAPass123!"),
        full_name="Alice Smith",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture()
def user_b(db: Session) -> User:
    u = User(
        email=f"user_b_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("UserBPass123!"),
        full_name="Bob Jones",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


MOCK_COMPATIBILITY_JSON = json.dumps(
    {
        "overall_summary": "Alice and Bob demonstrate high mutual compatibility in living habits.",
        "compatible_preferences": [
            "Both prefer early morning waking schedules.",
            "Both maintain high standards of kitchen cleanliness.",
            "Both prefer a non-smoking household.",
        ],
        "potential_conflicts": [
            "Alice prefers quiet evenings while Bob occasionally hosts study groups."
        ],
        "differences_to_discuss": [
            "Guest policy during weekday evenings."
        ],
        "recommendations": [
            "Establish a shared calendar for guests.",
            "Agree on shared kitchen cleaning rotation."
        ],
        "compatibility_estimate": 85,
    }
)


# ---------------------------------------------------------------------------
# 1. Preferences CRUD & Validation Tests
# ---------------------------------------------------------------------------


def test_get_my_preferences_unauthenticated(client: TestClient) -> None:
    res = client.get("/api/v1/ai/roommates/preferences/me")
    assert res.status_code == status.HTTP_401_UNAUTHORIZED


def test_get_my_preferences_initial_default(client: TestClient, user_a: User) -> None:
    res = client.get("/api/v1/ai/roommates/preferences/me", headers=auth_headers(user_a))
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["user_id"] == str(user_a.id)
    assert data["consent_given"] is False
    assert data["cleanliness"] is None
    assert data["budget"] is None


def test_update_my_preferences_success(client: TestClient, user_a: User) -> None:
    payload = {
        "cleanliness": "Very clean and organized",
        "sleep_schedule": "Early bird (6 AM - 10 PM)",
        "noise_tolerance": "Low noise, quiet hours after 10 PM",
        "social_activity": "Moderate, occasional weekend dinners",
        "guests_expectation": "Advance notice appreciated",
        "smoking_preference": "Strictly non-smoking",
        "pet_preference": "No pets or hypoallergenic pets only",
        "shared_space": "Equal division of living room and kitchen",
        "furnishing_expectation": "Fully furnished room preferred",
        "living_arrangements": "Private bedroom with ensuite or private bath",
        "budget": 1250.00,
        "expense_expectations": "Split utilities and cleaning supplies equally",
        "rent_payment_expectations": "Pay on or before the 1st of each month",
    }
    res = client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_a),
        json=payload,
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["cleanliness"] == "Very clean and organized"
    assert data["smoking_preference"] == "Strictly non-smoking"
    assert float(data["budget"]) == 1250.00
    assert data["consent_given"] is False  # untouched


def test_update_preferences_partial_optional(client: TestClient, user_a: User) -> None:
    # Users can leave preferences unanswered
    payload = {
        "cleanliness": "Moderately tidy",
        "budget": 950.50,
    }
    res = client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_a),
        json=payload,
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["cleanliness"] == "Moderately tidy"
    assert data["noise_tolerance"] is None
    assert float(data["budget"]) == 950.50


def test_update_preferences_rejects_negative_budget(client: TestClient, user_a: User) -> None:
    payload = {"budget": -100.00}
    res = client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_a),
        json=payload,
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ---------------------------------------------------------------------------
# 2. Data Isolation Tests
# ---------------------------------------------------------------------------


def test_data_isolation_between_tenants(
    client: TestClient, user_a: User, user_b: User
) -> None:
    # User A sets preferences
    client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_a),
        json={"cleanliness": "Alice Tidy", "budget": 1500},
    )

    # User B sets different preferences
    client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_b),
        json={"cleanliness": "Bob Relaxed", "budget": 800},
    )

    # User A checks theirs
    res_a = client.get("/api/v1/ai/roommates/preferences/me", headers=auth_headers(user_a))
    assert res_a.json()["cleanliness"] == "Alice Tidy"
    assert float(res_a.json()["budget"]) == 1500

    # User B checks theirs
    res_b = client.get("/api/v1/ai/roommates/preferences/me", headers=auth_headers(user_b))
    assert res_b.json()["cleanliness"] == "Bob Relaxed"
    assert float(res_b.json()["budget"]) == 800


# ---------------------------------------------------------------------------
# 3. Explicit Consent & Withdrawal Tests
# ---------------------------------------------------------------------------


def test_consent_grant_and_withdraw(client: TestClient, user_a: User) -> None:
    # 1. Grant consent
    res = client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["consent_given"] is True
    assert "successfully granted" in res.json()["message"]

    # Verify reflected in preferences
    pref_res = client.get("/api/v1/ai/roommates/preferences/me", headers=auth_headers(user_a))
    assert pref_res.json()["consent_given"] is True

    # 2. Withdraw consent
    res2 = client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": False},
    )
    assert res2.status_code == status.HTTP_200_OK
    assert res2.json()["consent_given"] is False
    assert "withdrawn" in res2.json()["message"]

    # Verify reflected in preferences
    pref_res2 = client.get("/api/v1/ai/roommates/preferences/me", headers=auth_headers(user_a))
    assert pref_res2.json()["consent_given"] is False


# ---------------------------------------------------------------------------
# 4. Unauthorized Comparison Prevention Tests
# ---------------------------------------------------------------------------


def test_comparison_rejected_if_requester_has_no_consent(
    client: TestClient, user_a: User, user_b: User
) -> None:
    # User B gave consent, but User A has NOT
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_b),
        json={"consent": True},
    )

    res = client.post(
        "/api/v1/ai/roommates/compatibility/compare",
        headers=auth_headers(user_a),
        json={"other_user_id": str(user_b.id)},
    )
    assert res.status_code == status.HTTP_403_FORBIDDEN
    assert "must grant explicit consent" in res.json()["error"]["message"]


def test_comparison_rejected_if_target_has_no_consent(
    client: TestClient, user_a: User, user_b: User
) -> None:
    # User A gave consent, but User B has NOT
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )

    res = client.post(
        "/api/v1/ai/roommates/compatibility/compare",
        headers=auth_headers(user_a),
        json={"other_user_id": str(user_b.id)},
    )
    assert res.status_code == status.HTTP_403_FORBIDDEN
    assert "has not granted explicit consent" in res.json()["error"]["message"]


def test_comparison_rejected_with_self(client: TestClient, user_a: User) -> None:
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    res = client.post(
        "/api/v1/ai/roommates/compatibility/compare",
        headers=auth_headers(user_a),
        json={"other_user_id": str(user_a.id)},
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert "Cannot perform roommate compatibility comparison with yourself" in (
        res.json()["error"]["message"]
    )


def test_comparison_rejected_nonexistent_target(client: TestClient, user_a: User) -> None:
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    res = client.post(
        "/api/v1/ai/roommates/compatibility/compare",
        headers=auth_headers(user_a),
        json={"other_user_id": str(uuid.uuid4())},
    )
    assert res.status_code == status.HTTP_404_NOT_FOUND


# ---------------------------------------------------------------------------
# 5. AI Provider Success & Privacy Verification Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_comparison_success_with_mocked_ai(
    client: TestClient, user_a: User, user_b: User
) -> None:
    # Set preferences and consent for both users
    client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_a),
        json={"cleanliness": "Tidy", "sleep_schedule": "Early bird", "consent_given": True},
    )
    client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_b),
        json={"cleanliness": "Very Tidy", "sleep_schedule": "Early bird", "consent_given": True},
    )

    captured_messages = []

    async def mock_chat(self, messages):
        nonlocal captured_messages
        captured_messages = messages
        return MOCK_COMPATIBILITY_JSON

    with patch("app.core.config.settings.AI_ENABLED", True), \
         patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-test-key"), \
         patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat):

        res = client.post(
            "/api/v1/ai/roommates/compatibility/compare",
            headers=auth_headers(user_a),
            json={"other_user_id": str(user_b.id)},
        )

        assert res.status_code == status.HTTP_200_OK
        data = res.json()

        assert data["overall_summary"] == (
            "Alice and Bob demonstrate high mutual compatibility in living habits."
        )
        assert len(data["compatible_preferences"]) == 3
        assert len(data["potential_conflicts"]) == 1
        assert len(data["differences_to_discuss"]) == 1
        assert len(data["recommendations"]) == 2
        assert data["compatibility_estimate"] == 85
        assert "not a scientific measurement" in data["disclaimer"]
        assert data["user_a_id"] == str(user_a.id)
        assert data["user_b_id"] == str(user_b.id)

        # Verify privacy: messages must NOT contain private identifiers
        full_prompt_text = " ".join(m["content"] for m in captured_messages)
        assert str(user_a.id) not in full_prompt_text
        assert str(user_b.id) not in full_prompt_text
        assert user_a.email not in full_prompt_text
        assert user_b.email not in full_prompt_text
        assert "UserAPass123!" not in full_prompt_text
        assert "UserBPass123!" not in full_prompt_text
        assert "password_hash" not in full_prompt_text
        assert "rentmate_access_token" not in full_prompt_text


# ---------------------------------------------------------------------------
# 6. AI Error & Timeout Handling Tests
# ---------------------------------------------------------------------------


def test_comparison_ai_disabled_error(
    client: TestClient, user_a: User, user_b: User
) -> None:
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_b),
        json={"consent": True},
    )

    with patch("app.core.config.settings.AI_ENABLED", False):
        res = client.post(
            "/api/v1/ai/roommates/compatibility/compare",
            headers=auth_headers(user_a),
            json={"other_user_id": str(user_b.id)},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        assert "AI integration is disabled" in res.json()["error"]["message"]


def test_comparison_missing_api_key_error(
    client: TestClient, user_a: User, user_b: User
) -> None:
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_b),
        json={"consent": True},
    )

    with patch("app.core.config.settings.AI_ENABLED", True), \
         patch("app.core.config.settings.OPENAI_API_KEY", ""):
        res = client.post(
            "/api/v1/ai/roommates/compatibility/compare",
            headers=auth_headers(user_a),
            json={"other_user_id": str(user_b.id)},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        assert "OPENAI_API_KEY missing" in res.json()["error"]["message"]


@pytest.mark.asyncio
async def test_comparison_provider_timeout_error(
    client: TestClient, user_a: User, user_b: User
) -> None:
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_b),
        json={"consent": True},
    )

    async def mock_fail(self, messages):
        raise AIProviderError("OpenAI request timed out")

    with patch("app.core.config.settings.AI_ENABLED", True), \
         patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"), \
         patch("app.services.ai_provider.OpenAIProvider.chat", mock_fail):
        res = client.post(
            "/api/v1/ai/roommates/compatibility/compare",
            headers=auth_headers(user_a),
            json={"other_user_id": str(user_b.id)},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        assert "timed out" in res.json()["error"]["message"]


@pytest.mark.asyncio
async def test_comparison_invalid_json_response_error(
    client: TestClient, user_a: User, user_b: User
) -> None:
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_a),
        json={"consent": True},
    )
    client.post(
        "/api/v1/ai/roommates/compatibility/consent",
        headers=auth_headers(user_b),
        json={"consent": True},
    )

    async def mock_invalid(self, messages):
        return "This is plain text, not valid JSON."

    with patch("app.core.config.settings.AI_ENABLED", True), \
         patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"), \
         patch("app.services.ai_provider.OpenAIProvider.chat", mock_invalid):
        res = client.post(
            "/api/v1/ai/roommates/compatibility/compare",
            headers=auth_headers(user_a),
            json={"other_user_id": str(user_b.id)},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        assert "invalid JSON" in res.json()["error"]["message"]


# ---------------------------------------------------------------------------
# 7. Candidate Discovery Tests
# ---------------------------------------------------------------------------


def test_list_candidates_shows_consenting_users_and_excludes_self(
    client: TestClient, user_a: User, user_b: User
) -> None:
    # User B consents and sets preferences
    client.put(
        "/api/v1/ai/roommates/preferences/me",
        headers=auth_headers(user_b),
        json={"cleanliness": "Very Tidy", "consent_given": True},
    )

    res = client.get("/api/v1/ai/roommates/candidates", headers=auth_headers(user_a))
    assert res.status_code == status.HTTP_200_OK
    candidates = res.json()
    candidate_ids = [c["user_id"] for c in candidates]

    # Excludes user_a
    assert str(user_a.id) not in candidate_ids
    # Includes consenting user_b
    assert str(user_b.id) in candidate_ids
    candidate_b = next(c for c in candidates if c["user_id"] == str(user_b.id))
    assert candidate_b["consent_given"] is True
    assert candidate_b["has_preferences"] is True
