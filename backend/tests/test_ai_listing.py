"""Phase 12 Part 1 Automated Tests: AI Rental Listing Assistant.

Covers:
1. Generate listing endpoint with mocked AI provider.
2. Improve description endpoint with mocked AI provider.
3. Provider disabled / error handling.
"""

from __future__ import annotations

import json
import uuid
from unittest.mock import patch

from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models.user import User
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


MOCK_LISTING_JSON = json.dumps(
    {
        "title": "Charming 2-Bedroom Apartment in Downtown",
        "description": "Bright and spacious apartment located in the heart of the city.",
        "summary": "Lovely 2-bed flat with modern amenities.",
        "selling_points": [
            "Walking distance to metro",
            "In-unit laundry",
            "Private balcony",
        ],
    }
)


def test_generate_listing_endpoint_success(client: TestClient, db: Session) -> None:
    user = User(
        email=f"owner_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("OwnerPass123!"),
        full_name="Listing Owner",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    async def mock_chat(self, messages):
        return MOCK_LISTING_JSON

    with patch("app.core.config.settings.AI_ENABLED", True), \
         patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"), \
         patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat):
        res = client.post(
            "/api/v1/ai/listing/generate",
            headers=auth_headers(user),
            json={
                "property_type": "Apartment",
                "location": "Downtown",
                "monthly_rent": 1800,
                "bedrooms": 2,
                "bathrooms": 1,
            },
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["title"] == "Charming 2-Bedroom Apartment in Downtown"
        assert len(data["selling_points"]) == 3


def test_improve_description_endpoint_success(client: TestClient, db: Session) -> None:
    user = User(
        email=f"owner_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("OwnerPass123!"),
        full_name="Listing Owner",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    async def mock_chat(self, messages):
        return MOCK_LISTING_JSON

    with patch("app.core.config.settings.AI_ENABLED", True), \
         patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"), \
         patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat):
        res = client.post(
            "/api/v1/ai/listing/improve?description=Nice%20place",
            headers=auth_headers(user),
            json={
                "property_type": "Apartment",
                "location": "Downtown",
            },
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["title"] == "Charming 2-Bedroom Apartment in Downtown"


def test_generate_listing_disabled(client: TestClient, db: Session) -> None:
    user = User(
        email=f"owner_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("OwnerPass123!"),
        full_name="Listing Owner",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    with patch("app.core.config.settings.AI_ENABLED", False):
        res = client.post(
            "/api/v1/ai/listing/generate",
            headers=auth_headers(user),
            json={"property_type": "Apartment"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
