"""Staff authentication. The only door for facilitators and admins.

Participants never come through here: they hold a per-session participant token and nothing
else (OVERVIEW §7, Authentication). This module is the single place Keycloak will plug in:
replace `verify_staff_token` with JWKS verification and the routes do not change.
"""

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings

_bearer = HTTPBearer(auto_error=False)


def verify_staff_token(token: str | None, settings: Settings) -> bool:
    expected = settings.staff_token
    if not expected or not token:
        return False
    return secrets.compare_digest(token.encode(), expected.encode())


def require_staff(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> None:
    token = credentials.credentials if credentials else None
    if not verify_staff_token(token, request.app.state.settings):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Staff authentication required")
