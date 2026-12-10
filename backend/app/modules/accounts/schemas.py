from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["employee", "manager", "hr", "finance", "admin"]


class InviteIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str = Field(max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    roles: set[Role] = Field(min_length=1)
    confirm_outside_domain: bool = False


class Invitation(BaseModel):
    # Shown once to the inviter: the token itself is never stored
    link: str
    email_sent: bool
    expires_at: datetime


class RolesIn(BaseModel):
    roles: set[Role] = Field(min_length=1)


class TokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class LinkInfo(BaseModel):
    email: str


class SetPasswordIn(TokenIn):
    password: str = Field(min_length=1, max_length=1024)


class ResetRequestIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
