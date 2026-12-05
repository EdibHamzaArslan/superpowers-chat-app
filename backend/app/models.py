"""Import hub: import every model module here so Base.metadata sees all tables."""

from app.auth import models as auth_models  # noqa: F401
from app.chats import models as chats_models  # noqa: F401
from app.keys import models as keys_models  # noqa: F401
