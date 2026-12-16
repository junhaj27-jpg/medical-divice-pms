from backend.app.security.passwords import hash_password, verify_password
import pytest


def test_password_hash_is_salted_and_verified():
    first = hash_password("a-long-test-password")
    second = hash_password("a-long-test-password")
    assert first != second
    assert verify_password("a-long-test-password", first)
    assert not verify_password("wrong", first)
    assert not verify_password("x", "invalid")
    with pytest.raises(ValueError):
        hash_password("short")
