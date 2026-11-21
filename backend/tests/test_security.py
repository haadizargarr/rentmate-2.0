"""Unit tests for password hashing."""

from __future__ import annotations

import pytest
from app.core.security import hash_password, verify_password


class TestHashPassword:
    def test_hash_returns_non_plaintext_string(self) -> None:
        hashed = hash_password("SuperSecret123")
        assert isinstance(hashed, str)
        assert hashed != "SuperSecret123"
        assert "$2" in hashed  # bcrypt signature

    def test_same_password_hashes_differentially(self) -> None:
        h1 = hash_password("SuperSecret123")
        h2 = hash_password("SuperSecret123")
        assert h1 != h2

    def test_verify_correct_password(self) -> None:
        hashed = hash_password("SuperSecret123")
        assert verify_password("SuperSecret123", hashed) is True

    def test_verify_wrong_password(self) -> None:
        hashed = hash_password("SuperSecret123")
        assert verify_password("WrongPassword456", hashed) is False

    def test_verify_empty_arguments_are_safe(self) -> None:
        assert verify_password("", "") is False
        assert verify_password("x", "") is False
        assert verify_password("", "not-a-hash") is False

    def test_verify_malformed_hash_returns_false(self) -> None:
        assert verify_password("anything", "$$not-a-real-bcrypt-hash$$") is False

    def test_hash_empty_password_raises(self) -> None:
        with pytest.raises(ValueError):
            hash_password("")

    def test_round_trip_special_characters_unicode(self) -> None:
        hashed = hash_password("Pàsswörd_ラーメン42!")
        assert verify_password("Pàsswörd_ラーメン42!", hashed) is True


class TestHashUniqueness:
    @pytest.mark.parametrize("password", ["abcXYZ123", "xY9!@#foo", "0000AAAAbbbb"])
    def test_distinct_passwords_fail_against_other_hashes(self, password: str) -> None:
        hashed = hash_password(password)
        assert verify_password("AnUnrelatedPass9", hashed) is False
