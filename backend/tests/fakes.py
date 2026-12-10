import time
import uuid

import jwt

from app.core.mail import MailError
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
        self.clock_offset = 0  # seconds added to the time tokens are issued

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
            "iat": int(time.time()) + self.clock_offset,
            "exp": int(time.time()) + self.expires_in,
        }
        token = jwt.encode(claims, self.jwt_secret, algorithm="HS256")
        return Tokens(access_token=token, expires_in=self.expires_in, user_id=user[0])

    def sign_out(self, access_token: str) -> None:
        self.signed_out.append(access_token)

    def admin_create_user(
        self, email: str, password: str, user_id: uuid.UUID | None = None
    ) -> uuid.UUID:
        if self.down:
            raise AuthProviderUnavailable("down")
        if email.lower() in self.users:
            raise EmailAlreadyRegistered
        auth_id = user_id or uuid.uuid4()
        self.users[email.lower()] = (auth_id, password)
        return auth_id

    def admin_set_password(self, user_id: uuid.UUID, password: str) -> None:
        for email, (auth_id, _) in self.users.items():
            if auth_id == user_id:
                self.users[email] = (auth_id, password)
                return
        raise AuthProviderUnavailable("unknown user")


class FakeMailer:
    """Keeps the emails instead of sending them."""

    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []  # to, subject, body
        self.down = False

    def send(self, to: str, subject: str, body: str) -> None:
        if self.down:
            raise MailError("down")
        self.sent.append((to, subject, body))
