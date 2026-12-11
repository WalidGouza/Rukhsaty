"""Imports every module's models so SQLAlchemy can resolve foreign keys across modules.

Imported by app.main and migrations/env.py. Add each new module's models here.
"""

from app.modules.accounts import models as accounts_models
from app.modules.audit import models as audit_models
from app.modules.auth import models as auth_models
from app.modules.delegations import models as delegations_models
from app.modules.employees import models as employees_models
from app.modules.leave import models as leave_models
from app.modules.notifications import models as notifications_models
from app.modules.organizations import models as organizations_models

__all__ = [
    "accounts_models",
    "audit_models",
    "auth_models",
    "delegations_models",
    "employees_models",
    "leave_models",
    "notifications_models",
    "organizations_models",
]
