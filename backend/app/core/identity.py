"""Identity used to key private learning data.

The local edition supports several profiles on one machine. The client names the
profile it acts as and the server verifies that it exists; a request without a
profile falls back to the first one, so single-user installs need no extra step.

The header carries a profile id, not a credential: this is a partition, not a
security boundary, because anyone who can read the SQLite file can read every
profile. When authentication arrives, the verified session replaces this lookup
and the same ``user_id`` flows through every private query unchanged.
"""

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.api.errors import raise_api_error
from app.db.session import get_db
from app.models.user import User

DEFAULT_USER_ID = 1
USER_HEADER = "X-Yuelane-User"

CurrentUser = Annotated[int, Depends(lambda: DEFAULT_USER_ID)]


def current_user_id(
    session: Annotated[Session, Depends(get_db)],
    x_yuelane_user: Annotated[int | None, Header()] = None,
) -> int:
    """Resolve the acting profile. A fresh database has none until onboarding."""
    user_id = x_yuelane_user if x_yuelane_user is not None else DEFAULT_USER_ID
    if session.get(User, user_id) is None:
        raise_api_error(401, "user_not_found", "用户档案不存在，请重新选择")
    return user_id
