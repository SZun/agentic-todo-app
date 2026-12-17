"""Per-request user identity for resolvers.

The auth middleware (Task 7) calls ``set_user`` for every GraphQL request;
resolvers read ``get_user_id()`` to scope every statement. With auth off
(dev) nothing sets it and the ``DEV_USER_ID`` default applies, keeping
resolvers uniform — they always scope by a user id.
"""

import uuid
from contextvars import ContextVar

from .settings import DEV_USER_ID

current_user_id: ContextVar[uuid.UUID] = ContextVar(
    "current_user_id", default=DEV_USER_ID
)


def set_user(uid: uuid.UUID) -> None:
    """Bind the current request to a user (middleware, Task 7)."""
    current_user_id.set(uid)


def get_user_id() -> uuid.UUID:
    """The user every resolver statement must be scoped by."""
    return current_user_id.get()