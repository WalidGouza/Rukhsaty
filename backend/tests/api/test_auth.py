from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.modules.auth.rate_limit import RateLimiter
from tests.api.conftest import COOKIE, EMAIL, PASSWORD, login
from tests.conftest import make_settings


def _set_status(engine, user_id, status):
    with engine.begin() as conn:
        conn.execute(
            text('UPDATE "user" SET status = :s WHERE id = :id'), {"s": status, "id": user_id}
        )


def test_login_with_valid_credentials_sets_httponly_session_cookie(client, make_user):
    make_user()
    response = login(client)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{COOKIE}=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert client.get("/auth/session").status_code == 204


def test_login_email_is_case_insensitive(client, make_user):
    make_user()
    assert login(client, email="SALMA@Atlas-Demo.example").status_code == 204


def test_wrong_password_and_unknown_email_get_the_same_generic_error(client, make_user):
    make_user()
    wrong_password = login(client, password="nope")
    unknown_email = login(client, email="nobody@atlas-demo.example")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json() == {"error": "invalid_credentials"}
    assert COOKIE not in client.cookies


def test_auth_account_without_rukhsaty_user_is_refused_generically(client, provider, engine):
    provider.add_user("ghost@atlas-demo.example", PASSWORD)
    response = login(client, email="ghost@atlas-demo.example")
    assert response.json() == {"error": "invalid_credentials"}
    assert len(provider.signed_out) == 1  # the session it got is revoked straight away


def test_br_gen_05_deactivated_user_cannot_log_in(client, make_user, provider):
    make_user(status="deactivated")
    response = login(client)
    assert response.status_code == 403
    assert response.json() == {"error": "account_inactive"}
    assert COOKIE not in client.cookies
    assert len(provider.signed_out) == 1


def test_br_gen_05_deactivation_ends_an_existing_session(client, make_user, engine):
    user_id = make_user()
    assert login(client).status_code == 204
    _set_status(engine, user_id, "deactivated")
    assert client.get("/auth/session").status_code == 401


def test_logout_invalidates_the_token(client, make_user, provider):
    make_user()
    login(client)
    token = client.cookies[COOKIE]

    response = client.post("/auth/logout")
    assert response.status_code == 204
    assert provider.signed_out == [token]
    assert COOKIE not in client.cookies

    # Replaying the old token, even though it hasn't expired, is refused
    client.cookies.clear()
    client.cookies.set(COOKIE, token)
    assert client.get("/auth/session").status_code == 401
    assert client.post("/auth/logout").status_code == 401


def test_requests_without_or_with_tampered_token_are_refused(client, make_user):
    make_user()
    assert client.get("/auth/session").status_code == 401
    login(client)
    tampered = client.cookies[COOKIE][:-2] + "xx"
    client.cookies.clear()
    client.cookies.set(COOKIE, tampered)
    assert client.get("/auth/session").json() == {"error": "not_authenticated"}


def test_login_attempts_are_rate_limited(client, make_user):
    make_user()
    client.app.state.login_limiter = RateLimiter(max_attempts=3, window_seconds=300)
    codes = [login(client, password="nope").status_code for _ in range(3)]
    assert codes == [401, 401, 401]
    blocked = login(client)  # even the right password is blocked now
    assert blocked.status_code == 429
    assert blocked.json() == {"error": "too_many_attempts"}


def test_login_reports_503_when_auth_provider_is_down(client, make_user, provider):
    make_user()
    provider.down = True
    response = login(client)
    assert response.status_code == 503
    assert response.json() == {"error": "auth_unavailable"}


def test_login_rejects_malformed_body(client):
    assert client.post("/auth/login", json={"email": "x"}).status_code == 422


def test_session_cookie_is_secure_in_prod(engine, provider, make_user, test_database_url):
    make_user()
    app = create_app(make_settings(app_env="prod", database_url=test_database_url))
    app.state.auth_provider = provider
    response = TestClient(app).post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    assert "Secure" in response.headers["set-cookie"]
