from tdl.security import hash_password, verify_password, create_access_token
from tdl.database import ROLE_PERMISSIONS


def test_password_hash_round_trip():
    hashed = hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert verify_password("correct horse battery staple", hashed)
    assert not verify_password("wrong password", hashed)


def test_role_matrix_has_expected_roles():
    assert {"admin", "developer", "analyst", "viewer", "member"}.issubset(ROLE_PERMISSIONS)
    assert "users:manage" in ROLE_PERMISSIONS["admin"]
    assert "users:manage" not in ROLE_PERMISSIONS["member"]


def test_jwt_contains_subject_and_version():
    import jwt
    token = create_access_token(7, "x" * 40, 30, token_version=3)
    payload = jwt.decode(token, "x" * 40, algorithms=["HS256"])
    assert payload["sub"] == "7"
    assert payload["ver"] == 3
