from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    Activity,
    Bay,
    ChecklistItem,
    Client,
    DamageMark,
    Employee,
    EstimateLine,
    Inspection,
    Photo,
    Vehicle,
    WorkOrder,
)
from .pricing import estimate_payload, order_total


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def add_activity(
    db: Session,
    *,
    order_id: int | None,
    action: str,
    description: str,
    user_name: str,
) -> Activity:
    activity = Activity(
        order_id=order_id,
        action=action,
        description=description[:500],
        user_name=user_name[:120],
        created_at=now_utc(),
    )
    db.add(activity)
    return activity


def accessible_order(db: Session, order_id: int, employee: Employee) -> WorkOrder:
    order = db.get(WorkOrder, order_id)
    if not order or (employee.role == "detailer" and order.employee_id != employee.id):
        raise HTTPException(status_code=404, detail="Заказ не найден.")
    return order


def _employee_name(db: Session, employee_id: int | None) -> str | None:
    employee = db.get(Employee, employee_id) if employee_id else None
    return employee.name if employee else None


def _bay_name(db: Session, bay_id: int | None) -> str | None:
    bay = db.get(Bay, bay_id) if bay_id else None
    return bay.name if bay else None


def checklist_payload(db: Session, order_id: int) -> list[dict]:
    rows = db.scalars(
        select(ChecklistItem)
        .where(ChecklistItem.order_id == order_id)
        .order_by(ChecklistItem.id)
    ).all()
    return [
        {
            "id": row.id,
            "label": row.label,
            "completed": row.completed,
            "completedBy": row.completed_by,
            "completedAt": row.completed_at,
        }
        for row in rows
    ]


def inspection_payload(db: Session, order_id: int) -> dict | None:
    inspection = db.scalar(select(Inspection).where(Inspection.order_id == order_id))
    if not inspection:
        return None
    marks = db.scalars(
        select(DamageMark).where(DamageMark.inspection_id == inspection.id).order_by(DamageMark.id)
    ).all()
    return {
        "odometer": inspection.odometer,
        "fuelPercent": inspection.fuel_percent,
        "conditionNotes": inspection.condition_notes,
        "documents": inspection.documents or [],
        "damage": [
            {
                "id": mark.id,
                "part": mark.part,
                "x": mark.x,
                "y": mark.y,
                "severity": mark.severity,
                "description": mark.description,
            }
            for mark in marks
        ],
        "updatedAt": inspection.updated_at,
    }


def photo_payload(photo: Photo, token: str | None = None) -> dict:
    if token:
        file_url = f"/api/autocraft55/public/track/{token}/photos/{photo.id}"
    else:
        file_url = f"/api/autocraft55/files/{photo.id}"
    return {
        "id": photo.id,
        "fileName": photo.file_name,
        "contentType": photo.content_type,
        "size": photo.size,
        "category": photo.category,
        "fileUrl": file_url,
        "createdAt": photo.created_at,
    }


def activity_payload(db: Session, order_id: int, limit: int = 20) -> list[dict]:
    rows = db.scalars(
        select(Activity)
        .where(Activity.order_id == order_id)
        .order_by(Activity.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": row.id,
            "action": row.action,
            "description": row.description,
            "userName": row.user_name,
            "createdAt": row.created_at,
        }
        for row in rows
    ]


def work_order_payload(db: Session, order: WorkOrder, *, detailer: bool = False) -> dict:
    client = db.get(Client, order.client_id)
    vehicle = db.get(Vehicle, order.vehicle_id)
    employee = db.get(Employee, order.employee_id) if order.employee_id else None
    items = checklist_payload(db, order.id)
    total = order_total(db, order)
    return {
        "id": order.id,
        "number": order.number,
        "status": order.status,
        "clientId": order.client_id,
        "clientName": client.name if client else "Клиент",
        "clientPhone": None if detailer or not client else client.phone,
        "vehicleId": order.vehicle_id,
        "vehicleMake": vehicle.make if vehicle else "",
        "vehicleModel": vehicle.model if vehicle else "",
        "plate": vehicle.plate if vehicle else "",
        "vehicleClass": vehicle.vehicle_class if vehicle else "sedan",
        "bayId": order.bay_id,
        "bayName": _bay_name(db, order.bay_id),
        "employeeId": order.employee_id,
        "employeeName": employee.name if employee else None,
        "checklistCompleted": sum(1 for item in items if item["completed"]),
        "checklistTotal": len(items),
        "total": 0 if detailer else total,
        "createdAt": order.created_at,
        "estimatedReadyAt": order.estimated_ready_at,
        "trackingEnabled": bool(order.tracking_token_hash),
    }


def work_order_detail_payload(db: Session, order: WorkOrder, *, detailer: bool = False) -> dict:
    photos = db.scalars(
        select(Photo).where(Photo.order_id == order.id).order_by(Photo.created_at.desc())
    ).all()
    estimate = estimate_payload(db, order)
    if detailer:
        estimate["subtotal"] = 0
        estimate["discountAmount"] = 0
        estimate["total"] = 0
        estimate["mechanicPay"] = 0
        for line in estimate["items"]:
            line["unitPrice"] = 0
            line["subtotal"] = 0
            line["employeeId"] = None
            line["employeeName"] = None
            line["commissionRate"] = 0
    return {
        **work_order_payload(db, order, detailer=detailer),
        "odometer": order.odometer,
        "fuelPercent": order.fuel_percent,
        "inspection": inspection_payload(db, order.id),
        "estimate": estimate,
        "checklist": checklist_payload(db, order.id),
        "photos": [photo_payload(photo) for photo in photos],
        "activity": activity_payload(db, order.id),
    }


def public_tracking_payload(db: Session, order: WorkOrder, token: str) -> dict:
    client = db.get(Client, order.client_id)
    vehicle = db.get(Vehicle, order.vehicle_id)
    photos = db.scalars(
        select(Photo).where(Photo.order_id == order.id).order_by(Photo.created_at.desc())
    ).all()
    status_labels = {
        "scheduled": "Запись подтверждена",
        "intake": "Приёмка и осмотр",
        "in_progress": "Автомобиль в работе",
        "quality_control": "Контроль качества",
        "ready": "Готов к выдаче",
        "completed": "Заказ завершён",
    }
    estimate = estimate_payload(db, order)
    public_items = [
        {
            **item,
            "employeeId": None,
            "employeeName": None,
            "commissionRate": 0,
        }
        for item in estimate["items"]
    ]
    return {
        "orderNumber": order.number,
        "status": order.status,
        "statusLabel": status_labels.get(order.status, "Заказ в работе"),
        "customerFirstName": client.name.split()[0] if client else "Добрый день",
        "vehicle": " ".join(filter(None, [vehicle.make, vehicle.model])) if vehicle else "",
        "estimatedReadyAt": order.estimated_ready_at,
        "total": estimate["total"],
        "items": public_items,
        "photos": [photo_payload(photo, token=token) for photo in photos],
        "updatedAt": order.updated_at,
    }
