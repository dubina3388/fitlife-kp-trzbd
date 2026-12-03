"""Аутентификация (bcrypt + JWT) и ролевая модель доступа (RBAC)."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings
from .errors import ApiError

bearer = HTTPBearer(auto_error=False)

# Матрица прав «Роль × Объект × Действие».
# r — чтение, c — создание, u — изменение, d — удаление, e — экспорт CSV, i — импорт CSV
ALL = "rcudei"
PERMISSIONS: dict[str, dict[str, str]] = {
    "director": {
        "clients": ALL, "trainers": ALL, "halls": ALL, "activity_types": ALL, "membership_types": ALL,
        "memberships": "rue", "payments": "re", "sessions": ALL, "bookings": "rude", "visits": "re",
        "personal_trainings": "rcude", "equipment": ALL, "users": "rcude", "audit": "re", "action_log": "re",
        "reports": "re", "backups": "rc", "ops": "rcu",
    },
    "club_admin": {
        "clients": "rcuei", "trainers": "r", "halls": "r", "activity_types": "r", "membership_types": "r",
        "memberships": "re", "payments": "re", "sessions": "rcue", "bookings": "rue", "visits": "re",
        "personal_trainings": "rcue", "equipment": "r", "reports": "re", "ops": "rcu",
    },
    "accountant": {
        "equipment": "rcuei", "halls": "r", "payments": "re", "memberships": "re",
        "clients": "re", "reports": "re", "ops": "r",
    },
    "trainer": {
        "clients": "r", "trainers": "r", "halls": "r", "activity_types": "r", "sessions": "rcu",
        "bookings": "r", "personal_trainings": "rcu", "equipment": "r",
    },
    "client": {
        "sessions": "r", "activity_types": "r", "halls": "r", "trainers": "r", "membership_types": "r",
        "memberships": "r", "payments": "r", "visits": "r", "bookings": "rcu",
        "personal_trainings": "r",
    },
}

# Бизнес-операции (ресурс "ops"): кто может выполнять
OPERATIONS = {
    "sell_membership": {"director", "club_admin"},
    "freeze_membership": {"director", "club_admin", "client"},
    "refund_payment": {"director"},
    "checkin": {"director", "club_admin"},
    "book_any": {"director", "club_admin"},
    "book_self": {"client"},
    "mark_attendance": {"director", "club_admin"},
    "complete_session": {"director", "club_admin", "trainer"},
    "refresh_statuses": {"director", "club_admin"},
    "pay_personal": {"director", "club_admin"},
    "decrypt_pii": {"director", "club_admin"},
    "trainer_activities": {"director"},
    "manage_equipment": {"accountant"},
    "manage_halls": {"director"},
}


@dataclass
class CurrentUser:
    id: int
    login: str
    role: str
    ip: str | None = None
    client_id: int | None = None
    trainer_id: int | None = None

    def can(self, resource: str, action: str) -> bool:
        return action in PERMISSIONS.get(self.role, {}).get(resource, "")

    def can_op(self, op: str) -> bool:
        return self.role in OPERATIONS.get(op, set())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def validate_password_policy(password: str):
    if (len(password) < 8 or not any(c.isdigit() for c in password)
            or not any(c.isalpha() for c in password)):
        raise ApiError(422, "WEAK_PASSWORD", "Пароль должен быть не короче 8 символов и содержать буквы и цифры")


def create_token(user: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user["id"]), "login": user["login"], "role": user["role_code"],
        "cid": user.get("client_id"), "tid": user.get("trainer_id"),
        "iat": now, "exp": now + timedelta(minutes=settings.jwt_ttl_min),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def client_ip(request: Request) -> str | None:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else None)


async def current_user(request: Request,
                       cred: HTTPAuthorizationCredentials | None = Depends(bearer)) -> CurrentUser:
    if cred is None:
        raise ApiError(401, "UNAUTHORIZED", "Требуется вход в систему")
    try:
        p = jwt.decode(cred.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "TOKEN_EXPIRED", "Сеанс истёк, войдите снова")
    except jwt.PyJWTError:
        raise ApiError(401, "BAD_TOKEN", "Недействительный токен")
    u = CurrentUser(id=int(p["sub"]), login=p["login"], role=p["role"], ip=client_ip(request),
                    client_id=p.get("cid"), trainer_id=p.get("tid"))
    request.state.user = u
    return u


def require(resource: str, action: str):
    async def dep(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if not user.can(resource, action):
            raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
        return user
    return dep


def require_op(op: str):
    async def dep(user: CurrentUser = Depends(current_user)) -> CurrentUser:
        if not user.can_op(op):
            raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
        return user
    return dep
