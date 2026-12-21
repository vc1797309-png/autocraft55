from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..helpers import now_utc
from ..models import Appointment, Client, EstimateLine, Service, Vehicle, WorkOrder
from ..pricing import order_total
from ..schemas import (
    AppointmentRead,
    AppointmentStatus,
    AppointmentUpdate,
    ClientDetailRead,
    ClientInput,
    ClientRead,
    ReminderRead,
)
from ..security import require_manager

router = APIRouter(prefix="/api/autocraft55")


def _client_read(db: Session, client: Client) -> dict:
    vehicle_count = db.scalar(
        select(func.count(Vehicle.id)).where(Vehicle.client_id == client.id)
    ) or 0
    last_visit = db.scalar(
        select(func.max(WorkOrder.completed_at)).where(
            WorkOrder.client_id == client.id,
            WorkOrder.status == "completed",
        )
    )
    return {
        "id": client.id,
        "name": client.name,
        "phone": client.phone,
        "email": client.email,
        "vehicleCount": vehicle_count,
        "lastVisitAt": last_visit,
    }


def _appointment_read(db: Session, appointment: Appointment) -> dict:
    service = db.get(Service, appointment.service_id) if appointment.service_id else None
    return {
        "id": appointment.id,
        "name": appointment.name,
        "phone": appointment.phone,
        "vehicleMake": appointment.vehicle_make,
        "vehicleModel": appointment.vehicle_model,
        "vehicleClass": appointment.vehicle_class,
        "serviceName": service.name if service else None,
        "desiredAt": appointment.desired_at,
        "status": appointment.status,
        "comment": appointment.comment,
        "createdAt": appointment.created_at,
    }


@router.get("/appointments", response_model=list[AppointmentRead])
def get_appointments(
    employee=Depends(require_manager),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(
        select(Appointment).order_by(desc(Appointment.created_at)).limit(250)
    ).all()
    return [_appointment_read(db, row) for row in rows]


@router.patch("/appointments", response_model=AppointmentRead)
def update_appointment(
    appointment_id: int = Query(alias="appointmentId", ge=1),
    payload: AppointmentUpdate = ...,
    employee=Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    appointment = db.get(Appointment, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Заявка не найдена.")
    appointment.status = payload.status.value
    db.commit()
    db.refresh(appointment)
    return _appointment_read(db, appointment)


@router.get("/clients", response_model=list[ClientRead])
def get_clients(
    search: str | None = Query(default=None, alias="query", max_length=120),
    employee=Depends(require_manager),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(Client)
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(Client.name.ilike(pattern) | Client.phone.ilike(pattern))
    rows = db.scalars(statement.order_by(Client.name).limit(250)).all()
    return [_client_read(db, client) for client in rows]


@router.post("/clients", status_code=201, response_model=ClientRead)
def create_client(
    payload: ClientInput,
    employee=Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    client = db.scalar(select(Client).where(Client.phone == payload.phone.strip()).order_by(Client.id))
    if client:
        raise HTTPException(status_code=409, detail="Клиент с таким телефоном уже есть.")
    client = Client(
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        email=payload.email.strip() if payload.email else None,
        created_at=now_utc(),
    )
    db.add(client)
    db.flush()
    vehicle = Vehicle(
        client_id=client.id,
        make=payload.vehicle_make.strip(),
        model=payload.vehicle_model.strip(),
        plate=payload.plate.strip() or "не указан",
        vehicle_class=payload.vehicle_class.value,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(client)
    return _client_read(db, client)


@router.get("/clients/{client_id}", response_model=ClientDetailRead)
def get_client(
    client_id: int,
    employee=Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    client = db.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден.")
    vehicles = db.scalars(
        select(Vehicle).where(Vehicle.client_id == client.id).order_by(Vehicle.id)
    ).all()
    orders = db.scalars(
        select(WorkOrder)
        .where(WorkOrder.client_id == client.id, WorkOrder.status == "completed")
        .order_by(desc(WorkOrder.completed_at))
        .limit(100)
    ).all()
    history = []
    for order in orders:
        vehicle = db.get(Vehicle, order.vehicle_id)
        lines = db.scalars(
            select(EstimateLine).where(EstimateLine.order_id == order.id)
        ).all()
        history.append(
            {
                "id": order.id,
                "orderNumber": order.number,
                "completedAt": order.completed_at or order.updated_at,
                "vehicle": " ".join(filter(None, [vehicle.make, vehicle.model])) if vehicle else "",
                "services": [
                    line.name for line in lines
                    if line.category == "service" and line.approval_status in {"approved", "not_required"}
                ],
                "total": order_total(db, order),
            }
        )
    return {
        "client": _client_read(db, client),
        "vehicles": [
            {
                "id": vehicle.id,
                "make": vehicle.make,
                "model": vehicle.model,
                "plate": vehicle.plate,
                "vehicleClass": vehicle.vehicle_class,
                "odometer": vehicle.odometer,
                "lastVisitAt": vehicle.last_visit_at,
            }
            for vehicle in vehicles
        ],
        "serviceHistory": history,
    }


@router.get("/reminders", response_model=list[ReminderRead])
def get_reminders(
    employee=Depends(require_manager),
    db: Session = Depends(get_db),
) -> list[dict]:
    orders = db.scalars(
        select(WorkOrder)
        .where(WorkOrder.status == "completed", WorkOrder.completed_at.is_not(None))
        .order_by(desc(WorkOrder.completed_at))
    ).all()
    latest_by_vehicle: dict[int, WorkOrder] = {}
    for order in orders:
        latest_by_vehicle.setdefault(order.vehicle_id, order)
    now = now_utc()
    reminders = []
    for vehicle_id, order in latest_by_vehicle.items():
        due_at = order.completed_at + timedelta(days=180)
        if due_at > now + timedelta(days=45):
            continue
        client = db.get(Client, order.client_id)
        vehicle = db.get(Vehicle, vehicle_id)
        if not client or not vehicle:
            continue
        vehicle_name = " ".join(filter(None, [vehicle.make, vehicle.model]))
        reason = "Плановый осмотр после последнего обслуживания"
        message = (
            f"Здравствуйте, {client.name.split()[0]}! В AutoCraft 55 подошёл срок "
            f"планового осмотра автомобиля {vehicle_name}. Подскажите, когда вам удобно приехать?"
        )
        reminders.append(
            {
                "id": order.id,
                "clientName": client.name,
                "phone": client.phone,
                "vehicle": vehicle_name,
                "reason": reason,
                "dueAt": due_at,
                "message": message,
            }
        )
    return sorted(reminders, key=lambda item: item["dueAt"])[:100]
