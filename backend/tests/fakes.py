import time
import uuid

import jwt

from app.modules.auth.provider import (
    AuthProviderUnavailable,
    EmailAlreadyRegistered,
    InvalidProviderCredentials,
    Tokens,
)


class FakeAuthProvider:
    """In-memory stand-in for Supabase Auth: same token shape, signed with the test secret."""

    def __init__(self, jwt_secret: str, expires_in: int = 3600):
        self.jwt_secret = jwt_secret
        self.expires_in = expires_in
        self.users: dict[str, tuple[uuid.UUID, str]] = {}  # email -> (auth id, password)
        self.signed_out: list[str] = []
        self.down = False

    def add_user(self, email: str, password: str) -> uuid.UUID:
        auth_id = uuid.uuid4()
        self.users[email.lower()] = (auth_id, password)
        return auth_id

    def password_sign_in(self, email: str, password: str) -> Tokens:
        if self.down:
            raise AuthProviderUnavailable("down")
        user = self.users.get(email.lower())
        if user is None or user[1] != password:
            raise InvalidProviderCredentials
        claims = {
            "sub": str(user[0]),
            "session_id": str(uuid.uuid4()),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) + self.expires_in,
        }
        token = jwt.encode(claims, self.jwt_secret, algorithm="HS256")
        return Tokens(access_token=token, expires_in=self.expires_in, user_id=user[0])

    def sign_out(self, access_token: str) -> None:
        self.signed_out.append(access_token)

    def admin_create_user(self, email: str, password: str) -> uuid.UUID:
        if email.lower() in self.users:
            raise EmailAlreadyRegistered
        return self.add_user(email, password)
