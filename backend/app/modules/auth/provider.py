"""Client for Supabase Auth (GoTrue). Passwords are stored and hashed there, never here."""

import time
import uuid
from dataclasses import dataclass

import httpx2
import jwt


class InvalidProviderCredentials(Exception):
    """Wrong email or password. The provider doesn't say which."""


class EmailAlreadyRegistered(Exception):
    pass


class AuthProviderUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Tokens:
    access_token: str
    expires_in: int
    user_id: uuid.UUID


class SupabaseAuth:
    def __init__(self, base_url: str, jwt_secret: str, timeout: float = 5.0):
        self.base_url = base_url
        self.jwt_secret = jwt_secret
        self.timeout = timeout

    def _post(self, path: str, token: str | None = None, **kwargs) -> httpx2.Response:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            return httpx2.post(
                f"{self.base_url}{path}", headers=headers, timeout=self.timeout, **kwargs
            )
        except httpx2.HTTPError as error:
            raise AuthProviderUnavailable(str(error)) from error

    def password_sign_in(self, email: str, password: str) -> Tokens:
        response = self._post(
            "/token?grant_type=password", json={"email": email, "password": password}
        )
        if response.status_code == 400:
            raise InvalidProviderCredentials
        if response.status_code != 200:
            raise AuthProviderUnavailable(f"sign-in returned {response.status_code}")
        body = response.json()
        return Tokens(
            access_token=body["access_token"],
            expires_in=int(body["expires_in"]),
            user_id=uuid.UUID(body["user"]["id"]),
        )

    def sign_out(self, access_token: str) -> None:
        """Revokes the session at the provider. An already-revoked session is fine."""
        response = self._post("/logout?scope=local", token=access_token)
        if response.status_code >= 500:
            raise AuthProviderUnavailable(f"logout returned {response.status_code}")

    def admin_create_user(self, email: str, password: str) -> uuid.UUID:
        response = self._post(
            "/admin/users",
            token=self._admin_token(),
            json={"email": email, "password": password, "email_confirm": True},
        )
        if response.status_code == 422 and response.json().get("error_code") == "email_exists":
            raise EmailAlreadyRegistered
        if response.status_code != 200:
            raise AuthProviderUnavailable(f"create user returned {response.status_code}")
        return uuid.UUID(response.json()["id"])

    def _admin_token(self) -> str:
        # Short-lived service-role token for the admin API, signed with the shared secret
        claims = {"role": "service_role", "exp": int(time.time()) + 60}
        return jwt.encode(claims, self.jwt_secret, algorithm="HS256")
