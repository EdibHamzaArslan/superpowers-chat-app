from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy import text

from app.auth.security import create_token, decode_token
from app.config import get_settings

PASSWORD = "password123"


async def signup(client, username="alice", password=PASSWORD):
    return await client.post("/api/auth/signup", json={"username": username, "password": password})


async def test_signup_sets_cookie_and_me_works(client):
    r = await signup(client, "Alice")
    assert r.status_code == 201
    assert r.json()["username"] == "alice"
    assert "session" in r.cookies
    cookie = r.headers["set-cookie"].lower()
    assert "session=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=604800" in cookie
    assert "path=/" in cookie
    assert "secure" not in cookie
    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json() == r.json()


async def test_signup_duplicate_case_insensitive_409(client):
    assert (await signup(client, "alice")).status_code == 201
    r = await signup(client, "ALICE")
    assert r.status_code == 409
    assert r.json() == {"detail": "Username taken"}


async def test_signup_short_password_422(client):
    assert (await signup(client, "alice", "short")).status_code == 422


async def test_signup_bad_username_422(client):
    for bad in ("a b", "ab", "a" * 33):
        assert (await signup(client, bad)).status_code == 422


async def test_login_wrong_password_401(client):
    await signup(client)
    r = await client.post("/api/auth/login", json={"username": "alice", "password": "nope"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid username or password"}


async def test_login_unknown_user_401(client):
    r = await client.post("/api/auth/login", json={"username": "ghost", "password": PASSWORD})
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid username or password"}


async def test_login_success_is_case_insensitive(client):
    await signup(client, "alice")
    client.cookies.clear()
    r = await client.post("/api/auth/login", json={"username": "ALICE", "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["username"] == "alice"
    assert (await client.get("/api/auth/me")).status_code == 200


async def test_me_without_cookie_401(client):
    r = await client.get("/api/auth/me")
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated"}


async def test_logout_clears_session(client):
    await signup(client)
    r = await client.post("/api/auth/logout")
    assert r.status_code == 204
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_tampered_or_expired_token_401(client):
    client.cookies.set("session", "garbage")
    assert (await client.get("/api/auth/me")).status_code == 401
    expired = jwt.encode(
        {"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)},
        get_settings().secret_key,
        algorithm="HS256",
    )
    client.cookies.set("session", expired)
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_token_for_deleted_user_401(client, session):
    await signup(client)
    await session.execute(text("DELETE FROM users"))
    await session.commit()
    assert (await client.get("/api/auth/me")).status_code == 401


def test_token_round_trip_and_invalid_sub():
    assert decode_token(create_token(42)) == 42
    secret = get_settings().secret_key
    exp = datetime.now(UTC) + timedelta(hours=1)
    assert decode_token(jwt.encode({"sub": "abc", "exp": exp}, secret, algorithm="HS256")) is None
    assert decode_token(jwt.encode({"exp": exp}, secret, algorithm="HS256")) is None
    assert decode_token(jwt.encode({"sub": "1", "exp": exp}, "x" * 40, algorithm="HS256")) is None


async def test_password_not_stored_plain(client, session):
    await signup(client)
    stored = (await session.execute(text("SELECT password_hash FROM users"))).scalar_one()
    assert stored != PASSWORD
    assert stored.startswith("$argon2")


async def test_two_auth_clients_have_independent_sessions(auth_client):
    alice = await auth_client("alice")
    bob = await auth_client("bob")
    assert (await alice.get("/api/auth/me")).json()["username"] == "alice"
    assert (await bob.get("/api/auth/me")).json()["username"] == "bob"
