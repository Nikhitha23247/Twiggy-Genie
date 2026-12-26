from Backend.auth import hash_password, verify_password, create_access_token, hash_access_token


def test_password_hash_is_salted_and_verifiable():
    first = hash_password("correct-horse-battery")
    second = hash_password("correct-horse-battery")
    assert first != second
    assert verify_password("correct-horse-battery", first)
    assert not verify_password("wrong-password", first)


def test_bearer_token_is_random_and_only_hash_is_persisted():
    raw, stored_hash = create_access_token()
    assert raw and stored_hash == hash_access_token(raw)
    assert raw != stored_hash
