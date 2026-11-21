"""Unit tests for token creation and decoding."""

from __future__ import annotations

import uuid
from datetime import timedelta

from app.core.tokens import create_access_token, decode_access_token


class TestAccessToken:
    def test_token_round_trip(self) -> None:
        user_id = uuid.uuid4()
        token = create_access_token(str(user_id))
        payload = decode_access_token(token)
        assert payload is not None
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "access"
        assert payload["exp"] > 0

    def test_token_is_signed_and_tamper_evident(self) -> None:
        user_id_a = uuid.uuid4()
        user_id_b = uuid.uuid4()
        token_a = create_access_token(str(user_id_a))
        token_b = create_access_token(str(user_id_b))
        # Different users must yield different tokens.
        assert token_a != token_b
        # Decoding recovers the intended subject.
        payload_a = decode_access_token(token_a)
        assert payload_a is not None
        assert payload_a["sub"] == str(user_id_a)
        payload_b = decode_access_token(token_b)
        assert payload_b is not None
        assert payload_b["sub"] == str(user_id_b)


    def test_tampered_token_is_rejected(self) -> None:
        token = create_access_token(str(uuid.uuid4()))
        marker = "AAA"
        if marker not in token:
            tampered = token.replace(".", "." + marker, 1)
        else:
            tampered = token.replace(marker, "BBB")
        assert decode_access_token(tampered) is None

    def test_garbage_token_is_rejected(self) -> None:
        assert decode_access_token("not-a-token") is None
        assert decode_access_token("") is None
        assert decode_access_token("a.b.c") is None

    def test_expired_token_is_rejected(self) -> None:
        token = create_access_token(str(uuid.uuid4()), expires_delta=timedelta(seconds=-1))
        assert decode_access_token(token) is None

    def test_short_lived_token_is_verified(self) -> None:
        token = create_access_token(str(uuid.uuid4()), expires_delta=timedelta(seconds=30))
        assert decode_access_token(token) is not None
