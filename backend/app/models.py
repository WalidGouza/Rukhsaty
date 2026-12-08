"""Imports every module's models so SQLAlchemy can resolve foreign keys across modules.

Imported by app.main and migrations/env.py. Add each new module's models here.
"""

from app.modules.auth import models as auth_models
from app.modules.employees import models as employees_models
from app.modules.organizations import models as organizations_models

__all__ = ["auth_models", "employees_models", "organizations_models"]
