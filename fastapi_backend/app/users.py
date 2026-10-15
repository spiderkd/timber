import uuid
import re

from typing import Optional

from fastapi import Depends, Request
from fastapi_users import (
    BaseUserManager,
    FastAPIUsers,
    UUIDIDMixin,
    InvalidPasswordException,
)

from fastapi_users.authentication import (
    AuthenticationBackend,
    BearerTransport,
    JWTStrategy,
)
from fastapi_users.db import SQLAlchemyUserDatabase

from .config import settings
from .database import get_user_db
from .email import send_reset_password_email
from .models import User
from .schemas import UserCreate
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

AUTH_URL_PATH = "auth"


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    reset_password_token_secret = settings.RESET_PASSWORD_SECRET_KEY
    verification_token_secret = settings.VERIFICATION_SECRET_KEY

    async def on_after_register(self, user: User, request: Optional[Request] = None):
        print(f"User {user.id} has registered.")

    async def on_after_forgot_password(
        self, user: User, token: str, request: Optional[Request] = None
    ):
        await send_reset_password_email(user, token)

    async def on_after_request_verify(
        self, user: User, token: str, request: Optional[Request] = None
    ):
        print(f"Verification requested for user {user.id}.")

    async def validate_password(
        self,
        password: str,
        user: UserCreate,
    ) -> None:
        errors = []

        if len(password) < 8:
            errors.append("Password should be at least 8 characters.")
        if user.email in password:
            errors.append("Password should not contain e-mail.")
        if not any(char.isupper() for char in password):
            errors.append("Password should contain at least one uppercase letter.")
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
            errors.append("Password should contain at least one special character.")

        if errors:
            raise InvalidPasswordException(reason=errors)


async def get_user_manager(user_db: SQLAlchemyUserDatabase = Depends(get_user_db)):
    yield UserManager(user_db)


bearer_transport = BearerTransport(tokenUrl=f"{AUTH_URL_PATH}/jwt/login")


class NotebookAuthStrategy(JWTStrategy):
    async def read_token(self, token, user_manager):
        if settings.AUTH_MODE != "better-auth":
            return await super().read_token(token, user_manager)
        if not token or not token.startswith("ba_"):
            return None
        db = user_manager.user_db.session
        identity = (await db.execute(text('''
            SELECT u.id, u.email, u."emailVerified" AS verified
            FROM auth_session s JOIN auth_user u ON u.id=s."userId"
            WHERE s.token=:token AND s."expiresAt">CURRENT_TIMESTAMP
        '''), {"token": token[3:]})).mappings().first()
        if not identity:
            return None
        try:
            user_id = uuid.UUID(identity["id"])
        except ValueError:
            return None
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            await db.execute(insert(User).values(id=user_id, email=identity["email"], hashed_password="managed-by-better-auth", is_active=True, is_verified=identity["verified"], is_superuser=False, preferences={}).on_conflict_do_nothing(index_elements=["id"]))
            await db.commit()
            user = (await db.execute(select(User).where(User.id == user_id))).scalar_one()
        elif user.email != identity["email"] or user.is_verified != identity["verified"]:
            user.email, user.is_verified = identity["email"], identity["verified"]
            await db.commit()
        return user


def get_jwt_strategy() -> JWTStrategy:
    return NotebookAuthStrategy(
        secret=settings.ACCESS_SECRET_KEY,
        lifetime_seconds=settings.ACCESS_TOKEN_EXPIRE_SECONDS,
    )


auth_backend = AuthenticationBackend(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

fastapi_users = FastAPIUsers[User, uuid.UUID](get_user_manager, [auth_backend])

current_active_user = fastapi_users.current_user(active=True)
