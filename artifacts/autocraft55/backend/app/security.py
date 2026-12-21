from __future__ import annotations

import hmac
import os
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .database import get_db
from .models import Employee
from .schemas import Role


APP_ENV = os.environ.get("APP_ENV", "development").lower()
configured_demo_password = os.environ.get("AUTOCRAFT_DEMO_PASSWORD") or os.environ.get("DEMO_PASSWORD")
demo_enabled = os.environ.get("AUTOCRAFT_DEMO_ENABLED", "true").lower() != "false"
if APP_ENV == "production" and demo_enabled and not configured_demo_password:
    raise RuntimeError(
        "Set AUTOCRAFT_DEMO_PASSWORD or disable AUTOCRAFT_DEMO_ENABLED in production."
    )
DEMO_PASSWORD = configured_demo_password or (
    "AutoCraft-Demo-Only-2026" if APP_ENV != "production" else ""
)


def session_secret() -> str:
    configured = os.environ.get("AUTOCRAFT_SESSION_SECRET") or os.environ.get("SESSION_SECRET")
    if configured:
        return configured
    if APP_ENV == "production":
        raise RuntimeError("Set AUTOCRAFT_SESSION_SECRET or SESSION_SECRET in production.")
    return "autocraft55-local-development-session-secret"


def verify_demo_password(candidate: str) -> bool:
    return hmac.compare_digest(candidate.encode("utf-8"), DEMO_PASSWORD.encode("utf-8"))


def current_employee(
    request: Request,
    db: Session = Depends(get_db),
) -> Employee:
    raw_id = request.session.get("employee_id")
    if not isinstance(raw_id, int):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Войдите в систему.")
    employee = db.get(Employee, raw_id)
    if not employee or not employee.active:
        request.session.clear()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Сессия завершена.")
    return employee


def require_roles(*allowed: Role) -> Callable[..., Employee]:
    allowed_values = {role.value for role in allowed}

    def dependency(employee: Employee = Depends(current_employee)) -> Employee:
        if employee.role not in allowed_values:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Недостаточно прав.")
        return employee

    return dependency


def require_manager(employee: Employee = Depends(current_employee)) -> Employee:
    if employee.role not in {"admin", "advisor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Доступно руководителю или приёмщику.")
    return employee


def require_admin(employee: Employee = Depends(current_employee)) -> Employee:
    if employee.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Требуются права руководителя.")
    return employee


def role_label(role: str) -> str:
    return {
        "admin": "Руководитель",
        "advisor": "Мастер-приёмщик",
        "detailer": "Мастер",
    }.get(role, "Сотрудник")
