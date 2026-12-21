from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import database_is_ready, get_db
from ..models import Employee
from ..schemas import DemoInfo, DemoLoginInput, SessionState
from ..security import APP_ENV, DEMO_PASSWORD, verify_demo_password

router = APIRouter(prefix="/api/autocraft55")


@router.get("/health")
def autocraft_health() -> dict[str, str]:
    if not database_is_ready():
        raise HTTPException(status_code=503, detail="DATABASE_URL is unavailable.")
    return {"status": "ok"}


def _session_state(employee: Employee | None) -> dict:
    if not employee:
        return {"authenticated": False, "user": None}
    return {
        "authenticated": True,
        "user": {
            "id": employee.id,
            "name": employee.name,
            "email": employee.email,
            "role": employee.role,
        },
    }


@router.get("/auth/session", response_model=SessionState)
def get_session(
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    employee_id = request.session.get("employee_id")
    if not isinstance(employee_id, int):
        return _session_state(None)
    employee = db.get(Employee, employee_id)
    if not employee or not employee.active:
        request.session.clear()
        return _session_state(None)
    return _session_state(employee)


@router.get("/auth/demo-info", response_model=DemoInfo)
def get_demo_info(db: Session = Depends(get_db)) -> dict:
    employees = db.scalars(
        select(Employee).where(Employee.active.is_(True)).order_by(Employee.id)
    ).all()
    role_order = {"admin": 0, "advisor": 1, "detailer": 2}
    roles = []
    seen_roles: set[str] = set()
    for employee in sorted(employees, key=lambda row: role_order.get(row.role, 3)):
        if employee.role in {"admin", "advisor", "detailer"} and employee.role not in seen_roles:
            seen_roles.add(employee.role)
            roles.append(
                {"role": employee.role, "name": employee.name, "email": employee.email}
            )
    show_password = APP_ENV != "production" or os.environ.get("AUTOCRAFT_SHOW_DEMO_PASSWORD") == "true"
    return {
        "enabled": os.environ.get("AUTOCRAFT_DEMO_ENABLED", "true").lower() != "false",
        "roles": roles,
        "demoPassword": DEMO_PASSWORD if show_password else None,
    }


@router.post("/auth/login", response_model=SessionState)
def login(
    payload: DemoLoginInput,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    if os.environ.get("AUTOCRAFT_DEMO_ENABLED", "true").lower() == "false":
        raise HTTPException(status_code=403, detail="Демо-вход отключён.")
    if not verify_demo_password(payload.password):
        raise HTTPException(status_code=401, detail="Неверный пароль.")
    employee = db.scalar(
        select(Employee)
        .where(Employee.role == payload.role.value, Employee.active.is_(True))
        .order_by(Employee.id)
    )
    if not employee:
        raise HTTPException(status_code=503, detail="Сначала подготовьте демо-данные.")
    request.session.clear()
    request.session["employee_id"] = employee.id
    return _session_state(employee)


@router.post("/auth/logout")
def logout(request: Request) -> dict[str, bool]:
    request.session.clear()
    return {"ok": True}
