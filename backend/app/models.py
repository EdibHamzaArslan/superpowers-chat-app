"""Import hub: import every model module here so Base.metadata sees all tables."""

from app.auth import models as auth_models  # noqa: F401
