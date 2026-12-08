from pydantic import BaseModel


class Profile(BaseModel):
    first_name: str
    last_name: str
    email: str
    department: str | None
    manager: str | None
    roles: list[str]
