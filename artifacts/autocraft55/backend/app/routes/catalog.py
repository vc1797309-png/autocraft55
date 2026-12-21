from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..helpers import now_utc
from ..models import Bay, Employee, WorkOrder, Service
from ..schemas import (
    BayInput,
    BayRead,
    BayUpdate,
    EmployeeInput,
    EmployeeRead,
    EmployeeUpdate,
    ServiceInput,
    ServiceRead,
    ServiceUpdate,
)
from ..security import current_employee, require_admin

router = APIRouter(prefix="/api/autocraft55")


def _service_payload(service: Service) -> dict:
    return {
        "id": service.id,
        "name": service.name,
        "category": service.category,
        "description": service.description,
        "basePrice": service.base_price,
        "classAdjustments": service.class_adjustments or {},
        "durationMinutes": service.duration_minutes,
        "active": service.active,
    }


def _validate_adjustments(values: dict[str, float]) -> None:
    allowed = {"compact", "sedan", "crossover", "suv", "premium"}
    if set(values) - allowed or any(value < 0.5 or value > 3 for value in values.values()):
        raise HTTPException(status_code=400, detail="Коэффициент класса автомобиля должен быть от 0,5 до 3.")


@router.get("/services", response_model=list[ServiceRead])
def get_services(
    employee=Depends(current_employee),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(Service).order_by(Service.category, Service.name)).all()
    return [_service_payload(row) for row in rows]


@router.post("/services", status_code=201, response_model=ServiceRead)
def create_service(
    payload: ServiceInput,
    employee=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    _validate_adjustments(payload.class_adjustments)
    service = Service(
        name=payload.name.strip(),
        category=payload.category.value,
        description=payload.description.strip(),
        base_price=payload.base_price,
        class_adjustments=payload.class_adjustments,
        duration_minutes=payload.duration_minutes,
        active=payload.active,
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return _service_payload(service)


@router.patch("/services/{service_id}", response_model=ServiceRead)
def update_service(
    service_id: int,
    payload: ServiceUpdate,
    employee=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    service = db.get(Service, service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена.")
    updates = payload.model_dump(exclude_unset=True)
    if "class_adjustments" in updates and updates["class_adjustments"] is not None:
        _validate_adjustments(updates["class_adjustments"])
    for key, value in updates.items():
        if value is not None:
            setattr(service, key, value.value if hasattr(value, "value") else value)
    db.commit()
    db.refresh(service)
    return _service_payload(service)


def _bay_payload(db: Session, bay: Bay) -> dict:
    order = db.scalar(
        select(WorkOrder)
        .where(WorkOrder.bay_id == bay.id, WorkOrder.status.in_(["scheduled", "intake", "in_progress", "quality_control", "ready"]))
        .order_by(desc(WorkOrder.updated_at))
    )
    return {
        "id": bay.id,
        "name": bay.name,
        "type": bay.bay_type,
        "status": bay.status,
        "currentOrderId": order.id if order else None,
        "currentOrderNumber": order.number if order else None,
    }


@router.get("/bays", response_model=list[BayRead])
def get_bays(
    employee=Depends(current_employee),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(Bay).order_by(Bay.name)).all()
    return [_bay_payload(db, row) for row in rows]


@router.post("/bays", status_code=201, response_model=BayRead)
def create_bay(
    payload: BayInput,
    employee=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if payload.status not in {"active", "maintenance"}:
        raise HTTPException(status_code=400, detail="Недопустимый статус поста.")
    if db.scalar(select(Bay).where(Bay.name == payload.name.strip())):
        raise HTTPException(status_code=409, detail="Пост с таким названием уже существует.")
    bay = Bay(name=payload.name.strip(), bay_type=payload.type.strip(), status=payload.status)
    db.add(bay)
    db.commit()
    db.refresh(bay)
    return _bay_payload(db, bay)


@router.patch("/bays/{bay_id}", response_model=BayRead)
def update_bay(
    bay_id: int,
    payload: BayUpdate,
    employee=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    bay = db.get(Bay, bay_id)
    if not bay:
        raise HTTPException(status_code=404, detail="Пост не найден.")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("status") not in {None, "active", "maintenance"}:
        raise HTTPException(status_code=400, detail="Недопустимый статус поста.")
    if "name" in updates and updates["name"]:
        conflict = db.scalar(select(Bay).where(Bay.name == updates["name"].strip(), Bay.id != bay.id))
        if conflict:
            raise HTTPException(status_code=409, detail="Пост с таким названием уже существует.")
        bay.name = updates["name"].strip()
    if updates.get("type") is not None:
        bay.bay_type = updates["type"].strip()
    if updates.get("status") is not None:
        bay.status = updates["status"]
    db.commit()
    db.refresh(bay)
    return _bay_payload(db, bay)


def _employee_payload(employee: Employee) -> dict:
    return {
        "id": employee.id,
        "name": employee.name,
        "email": employee.email,
        "role": employee.role,
        "phone": employee.phone,
        "specialization": employee.specialization,
        "commissionRate": employee.commission_rate,
        "active": employee.active,
    }


@router.get("/team", response_model=list[EmployeeRead])
def get_team(
    current=Depends(current_employee),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(Employee).order_by(Employee.name)).all()
    result = [_employee_payload(row) for row in rows]
    if current.role != "admin":
        for item in result:
            item["commissionRate"] = 0
    return result


@router.post("/team", status_code=201, response_model=EmployeeRead)
def create_employee(
    payload: EmployeeInput,
    current=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    email = payload.email.strip().lower()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        raise HTTPException(status_code=400, detail="Введите корректную почту сотрудника.")
    if db.scalar(select(Employee).where(Employee.email == email)):
        raise HTTPException(status_code=409, detail="Сотрудник с такой почтой уже существует.")
    member = Employee(
        name=payload.name.strip(),
        email=email,
        role=payload.role.value,
        phone=payload.phone.strip(),
        specialization=payload.specialization.strip(),
        commission_rate=payload.commission_rate,
        active=payload.active,
        created_at=now_utc(),
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    return _employee_payload(member)


@router.patch("/team/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    current=Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    member = db.get(Employee, employee_id)
    if not member:
        raise HTTPException(status_code=404, detail="Сотрудник не найден.")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("email"):
        email = updates["email"].strip().lower()
        if "@" not in email or email.startswith("@") or email.endswith("@"):
            raise HTTPException(status_code=400, detail="Введите корректную почту сотрудника.")
        conflict = db.scalar(select(Employee).where(Employee.email == email, Employee.id != member.id))
        if conflict:
            raise HTTPException(status_code=409, detail="Сотрудник с такой почтой уже существует.")
        updates["email"] = email
    if member.id == current.id and updates.get("active") is False:
        raise HTTPException(status_code=409, detail="Нельзя отключить собственную учётную запись.")
    for key, value in updates.items():
        if value is not None:
            setattr(member, key, value.value if hasattr(value, "value") else value)
    db.commit()
    db.refresh(member)
    return _employee_payload(member)
