from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

security = HTTPBearer()


def require_auth(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> str:
    """Dependency that decodes the JWT and returns the user ID.

    Raises HTTPException 401 if the token is missing, invalid, or expired.
    """

    from app.modules.auth.service import auth_service

    payload = auth_service.decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    return user_id
