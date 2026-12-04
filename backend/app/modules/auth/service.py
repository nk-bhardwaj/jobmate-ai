from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError

from app.core.config import settings
from app.core.database import get_db_connection
from app.modules.auth.schemas import (
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)


class AuthService:
    """Business logic for authentication: password hashing, JWT, user CRUD."""

    def __init__(self) -> None:
        self._ph = PasswordHasher()

    def hash_password(self, password: str) -> str:
        return self._ph.hash(password)

    def verify_password(self, password: str, hashed: str) -> bool:
        try:
            return self._ph.verify(hashed, password)
        except (VerifyMismatchError, VerificationError):
            return False

    def create_access_token(self, user_id: str) -> str:
        expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes)
        payload: dict[str, Any] = {
            "sub": user_id,
            "exp": expire,
            "iat": datetime.now(UTC),
        }
        return jwt.encode(
            payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
        )

    def decode_access_token(self, token: str) -> dict[str, Any] | None:
        try:
            return jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
        except jwt.PyJWTError:
            return None

    def register_user(self, payload: UserRegisterRequest) -> UserResponse:
        hashed = self.hash_password(payload.password)
        try:
            with get_db_connection() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (name, email, password_hash)
                    VALUES (%s, %s, %s)
                    RETURNING id, name, email, created_at
                    """,
                    (payload.name, payload.email, hashed),
                )
                row = cur.fetchone()
                conn.commit()
        except Exception as e:
            raise ValueError("Email already registered") from e

        return UserResponse(
            id=str(row[0]),
            name=row[1],
            email=row[2],
            created_at=row[3].isoformat(),
        )

    def authenticate(self, payload: UserLoginRequest) -> str:
        """Verify credentials and return a JWT access token. Raises ValueError on failure."""
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, password_hash FROM users WHERE email = %s",
                (payload.email,),
            )
            row = cur.fetchone()
            conn.commit()

        if row is None:
            raise ValueError("Invalid credentials")

        user_id, password_hash = row
        if not self.verify_password(payload.password, password_hash):
            raise ValueError("Invalid credentials")

        return self.create_access_token(str(user_id))

    def get_user_by_id(self, user_id: str) -> UserResponse:
        with get_db_connection() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, email, created_at FROM users WHERE id = %s",
                (user_id,),
            )
            row = cur.fetchone()
            conn.commit()

        if row is None:
            raise ValueError("User not found")

        return UserResponse(
            id=str(row[0]),
            name=row[1],
            email=row[2],
            created_at=row[3].isoformat(),
        )


auth_service = AuthService()