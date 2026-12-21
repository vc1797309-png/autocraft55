from __future__ import annotations

import base64
import hashlib
import io
import logging
import os
import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

import qrcode
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..documents import work_order_pdf
from ..helpers import (
    accessible_order,
    add_activity,
    checklist_payload,
    inspection_payload,
    now_utc,
    photo_payload,
    work_order_detail_payload,
    work_order_payload,
)
from ..models import (
    Activity,
    Appointment,
    Bay,
    ChecklistItem,
    Client,
    DamageMark,
    Employee,
    EstimateLine,
    Inspection,
    Photo,
    Service,
    Vehicle,
    WorkOrder,
)
from ..pricing import estimate_payload, line_subtotal, order_total
from ..schemas import (
    ActivityRead,
    ApprovalStatus,
    BayRead,
    ChecklistItemRead,
    ChecklistUpdate,
    DashboardRead,
    EstimateInput,
    EstimateRead,
    InspectionInput,
    InspectionRead,
    Period,
    PhotoCategory,
    PhotoRead,
    WorkOrderDetail,
    WorkOrderInput,
    WorkOrderRead,
    WorkOrderStatus,
    WorkOrderUpdate,
)
from ..security import current_employee, require_admin, require_manager
from ..storage import MAX_UPLOAD_BYTES, read_bytes, store_bytes

logger = logging.getLogger("autocraft55.operations")
router = APIRouter(prefix="/api/autocraft55")
ACTIVE_STATUSES = {"scheduled", "intake", "in_progress", "quality_control", "ready"}
TRANSITIONS = {
    "scheduled": {"intake"},
    "intake": {"in_progress"},
    "in_progress": {"quality_control"},
    "quality_control": {"in_progress", "ready"},
    "ready": {"quality_control", "completed"},
    "completed": set(),
}
CHECKLIST_LABELS = [
    "Зафиксировать состояние автомобиля",
    "Проверить комплектность салона",
    "Выполнить согласованные работы",
    "Провести контроль качества",
    "Подготовить автомобиль к выдаче",
]


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _public_base_url(request: Request) -> str:
    configured = os.environ.get("PUBLIC_APP_URL", "").strip().rstrip("/")
    if configured:
        return configured
    dev_domain = os.environ.get("REPLIT_DEV_DOMAIN", "").strip()
    if dev_domain:
        return f"https://{dev_domain}/autocraft55"
    forwarded_host = request.headers.get("x-forwarded-host")
    host = forwarded_host or request.headers.get("host", "localhost:8080")
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    return f"{scheme}://{host}"


def _checklist(db: Session, order_id: int) -> list[ChecklistItem]:
    return db.scalars(
        select(ChecklistItem).where(ChecklistItem.order_id == order_id).order_by(ChecklistItem.id)
    ).all()


def _date_window(period: Period) -> tuple[datetime, int]:
    now = datetime.now(timezone.utc)
    if period == Period.day:
        return now - timedelta(hours=8), 8
    if period == Period.week:
        return now - timedelta(days=6), 7
    return now - timedelta(days=29), 30


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _build_dashboard(db: Session, employee: Employee, period: Period) -> dict:
    since, span = _date_window(period)
    order_query = select(WorkOrder)
    if employee.role == "detailer":
        order_query = order_query.where(WorkOrder.employee_id == employee.id)
    orders = db.scalars(order_query).all()
    completed = [
        order for order in orders
        if order.status == "completed" and order.completed_at and _as_utc(order.completed_at) >= since
    ]
    revenue = sum(order_total(db, order) for order in completed)
    average = int(round(revenue / len(completed))) if completed else 0
    open_orders = sum(1 for order in orders if order.status in ACTIVE_STATUSES)

    order_ids = [order.id for order in orders]
    lines = (
        db.scalars(select(EstimateLine).where(EstimateLine.order_id.in_(order_ids))).all()
        if order_ids else []
    )
    pending_order_ids = {
        line.order_id for line in lines if line.approval_status == "pending"
    }
    active_bays = db.scalars(select(Bay).where(Bay.status == "active")).all()
    occupied_bay_ids = {
        order.bay_id for order in orders
        if order.bay_id and order.status in ACTIVE_STATUSES
    }
    utilization = round(100 * len(occupied_bay_ids) / len(active_bays), 1) if active_bays else 0

    points = []
    day_count = 7 if period == Period.week else 30 if period == Period.month else 8
    for index in range(day_count):
        if period == Period.day:
            start = datetime.now(timezone.utc) - timedelta(hours=7 - index)
            end = start + timedelta(hours=1)
            label = start.strftime("%H:%M")
        else:
            start = (datetime.now(timezone.utc) - timedelta(days=day_count - index - 1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            end = start + timedelta(days=1)
            label = start.strftime("%d.%m")
        value = sum(
            order_total(db, order)
            for order in completed
            if order.completed_at and start <= _as_utc(order.completed_at) < end
        )
        points.append({"label": label, "revenue": value})

    service_revenue: dict[str, int] = defaultdict(int)
    service_orders: dict[str, set[int]] = defaultdict(set)
    completed_ids = {order.id for order in completed}
    for line in lines:
        if line.order_id in completed_ids and line.category == "service" and line.approval_status in {"approved", "not_required"}:
            service_revenue[line.name] += line_subtotal(line)
            service_orders[line.name].add(line.order_id)
    top_services = [
        {"name": name, "revenue": amount, "orderCount": len(service_orders[name])}
        for name, amount in sorted(service_revenue.items(), key=lambda item: item[1], reverse=True)[:5]
    ]

    staff_query = select(Employee).where(Employee.active.is_(True), Employee.role == "detailer")
    if employee.role == "detailer":
        staff_query = staff_query.where(Employee.id == employee.id)
    staff = db.scalars(staff_query.order_by(Employee.name)).all()
    workload = []
    for mechanic in staff:
        mechanic_orders = [order for order in completed if order.employee_id == mechanic.id]
        labor_lines = [
            line for line in lines
            if line.order_id in {order.id for order in mechanic_orders}
            and line.employee_id == mechanic.id
            and line.category == "service"
            and line.approval_status in {"approved", "not_required"}
        ]
        labor = sum(line_subtotal(line) for line in labor_lines)
        pay = sum(
            int(
                (Decimal(line_subtotal(line)) * Decimal(str(line.commission_rate)) / Decimal(100))
                .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            )
            for line in labor_lines
        )
        workload.append(
            {
                "employeeId": mechanic.id,
                "name": mechanic.name,
                "completedOrders": len(mechanic_orders),
                "laborRevenue": labor,
                "estimatedPay": pay,
            }
        )

    recent_query = select(Activity).order_by(desc(Activity.created_at)).limit(8)
    if employee.role == "detailer":
        recent_query = recent_query.where(Activity.order_id.in_(order_ids)) if order_ids else recent_query.where(Activity.id == -1)
    recent = db.scalars(recent_query).all()
    recent_payload = [
        {
            "id": item.id,
            "action": item.action,
            "description": item.description,
            "userName": item.user_name,
            "createdAt": item.created_at,
        }
        for item in recent
    ]
    restricted_financials = employee.role == "detailer"
    return {
        "period": period.value,
        "revenue": 0 if restricted_financials else revenue,
        "averageCheck": 0 if restricted_financials else average,
        "openOrders": open_orders,
        "waitingApproval": len(pending_order_ids),
        "bayUtilizationPercent": 0 if restricted_financials else utilization,
        "revenuePoints": [] if restricted_financials else points,
        "topServices": [] if restricted_financials else top_services,
        "mechanicWorkload": workload,
        "recentActivity": recent_payload,
    }


@router.get("/dashboard", response_model=DashboardRead)
def get_dashboard(
    period: Period = Query(default=Period.month),
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> dict:
    return _build_dashboard(db, employee, period)


@router.get("/work-orders", response_model=list[WorkOrderRead])
def get_work_orders(
    status: WorkOrderStatus | None = None,
    search: str | None = Query(default=None, alias="query", max_length=120),
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = select(WorkOrder)
    if status:
        statement = statement.where(WorkOrder.status == status.value)
    if employee.role == "detailer":
        statement = statement.where(WorkOrder.employee_id == employee.id)
    if search:
        pattern = f"%{search.strip()}%"
        matching_clients = select(Client.id).where(Client.name.ilike(pattern) | Client.phone.ilike(pattern))
        matching_vehicles = select(Vehicle.id).where(
            Vehicle.make.ilike(pattern) | Vehicle.model.ilike(pattern) | Vehicle.plate.ilike(pattern)
        )
        statement = statement.where(
            or_(
                WorkOrder.number.ilike(pattern),
                WorkOrder.client_id.in_(matching_clients),
                WorkOrder.vehicle_id.in_(matching_vehicles),
            )
        )
    rows = db.scalars(statement.order_by(desc(WorkOrder.updated_at))).all()
    return [
        work_order_payload(db, row, detailer=employee.role == "detailer")
        for row in rows
    ]


@router.post("/work-orders", status_code=201, response_model=WorkOrderRead)
def create_work_order(
    payload: WorkOrderInput,
    employee: Employee = Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    appointment = None
    if payload.appointment_id:
        appointment = db.get(Appointment, payload.appointment_id)
        if not appointment:
            raise HTTPException(status_code=404, detail="Заявка не найдена.")

    client = db.scalar(select(Client).where(Client.phone == payload.client_phone.strip()).order_by(Client.id))
    if not client:
        client = Client(
            name=payload.client_name.strip(),
            phone=payload.client_phone.strip(),
            email=None,
            created_at=now_utc(),
        )
        db.add(client)
        db.flush()
    else:
        client.name = payload.client_name.strip()

    vehicle = db.scalar(
        select(Vehicle).where(
            Vehicle.client_id == client.id,
            Vehicle.make == payload.vehicle_make.strip(),
            Vehicle.model == payload.vehicle_model.strip(),
            Vehicle.plate == payload.plate.strip(),
        )
    )
    if not vehicle:
        vehicle = Vehicle(
            client_id=client.id,
            make=payload.vehicle_make.strip(),
            model=payload.vehicle_model.strip(),
            plate=payload.plate.strip() or "не указан",
            vehicle_class=payload.vehicle_class.value,
        )
        db.add(vehicle)
        db.flush()

    bay = db.get(Bay, payload.bay_id) if payload.bay_id else None
    if payload.bay_id and (not bay or bay.status != "active"):
        raise HTTPException(status_code=400, detail="Пост не найден или недоступен.")
    if bay:
        occupied = db.scalar(
            select(WorkOrder).where(
                WorkOrder.bay_id == bay.id,
                WorkOrder.status.in_(ACTIVE_STATUSES),
            )
        )
        if occupied:
            raise HTTPException(status_code=409, detail="Этот пост занят другим автомобилем.")
    assigned = db.get(Employee, payload.employee_id) if payload.employee_id else None
    if payload.employee_id and (not assigned or not assigned.active or assigned.role != "detailer"):
        raise HTTPException(status_code=400, detail="Выбранный мастер недоступен.")

    order = WorkOrder(
        number=f"AC-{datetime.now(timezone.utc).year}-pending-{secrets.token_hex(3)}",
        status="scheduled",
        client_id=client.id,
        vehicle_id=vehicle.id,
        bay_id=bay.id if bay else None,
        employee_id=assigned.id if assigned else None,
        appointment_id=appointment.id if appointment else None,
        estimated_ready_at=payload.estimated_ready_at,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    db.add(order)
    db.flush()
    order.number = f"AC-{datetime.now(timezone.utc).year}-{order.id:04d}"
    for label in CHECKLIST_LABELS:
        db.add(ChecklistItem(order_id=order.id, label=label, completed=False))
    if appointment:
        appointment.status = "scheduled"
    add_activity(
        db,
        order_id=order.id,
        action="order_created",
        description=f"Создан заказ {order.number}.",
        user_name=employee.name,
    )
    db.commit()
    db.refresh(order)
    return work_order_payload(db, order)


@router.get("/work-orders/{order_id}", response_model=WorkOrderDetail)
def get_work_order(
    order_id: int,
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    return work_order_detail_payload(db, order, detailer=employee.role == "detailer")


@router.patch("/work-orders/{order_id}", response_model=WorkOrderRead)
def update_work_order(
    order_id: int,
    payload: WorkOrderUpdate,
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    updates = payload.model_dump(exclude_unset=True)
    if employee.role == "detailer":
        if set(updates) != {"status"} or updates.get("status") != WorkOrderStatus.quality_control:
            raise HTTPException(status_code=403, detail="Мастер может передать только свой заказ на контроль качества.")
        checklist = _checklist(db, order.id)
        if not checklist or any(not item.completed for item in checklist):
            raise HTTPException(status_code=409, detail="Сначала отметьте все пункты чек-листа.")
    elif employee.role not in {"admin", "advisor"}:
        raise HTTPException(status_code=403, detail="Недостаточно прав.")

    old_status = order.status
    if "status" in updates and updates["status"] is not None:
        next_status = updates["status"].value
        if next_status != old_status and next_status not in TRANSITIONS.get(old_status, set()) and employee.role != "admin":
            raise HTTPException(status_code=409, detail="Сначала завершите текущий этап заказа.")
        if next_status != old_status:
            order.status = next_status
            if next_status == "completed":
                order.completed_at = now_utc()
                vehicle = db.get(Vehicle, order.vehicle_id)
                if vehicle:
                    vehicle.last_visit_at = order.completed_at
            add_activity(
                db,
                order_id=order.id,
                action="status_changed",
                description=f"Этап изменён: {old_status} → {next_status}.",
                user_name=employee.name,
            )

    if "bay_id" in updates:
        bay_id = updates["bay_id"]
        bay = db.get(Bay, bay_id) if bay_id else None
        if bay_id and (not bay or bay.status != "active"):
            raise HTTPException(status_code=400, detail="Пост не найден или недоступен.")
        if bay_id:
            occupied = db.scalar(
                select(WorkOrder).where(
                    WorkOrder.bay_id == bay_id,
                    WorkOrder.id != order.id,
                    WorkOrder.status.in_(ACTIVE_STATUSES),
                )
            )
            if occupied:
                raise HTTPException(status_code=409, detail="Этот пост занят другим автомобилем.")
        if order.bay_id != bay_id:
            order.bay_id = bay_id
            add_activity(
                db,
                order_id=order.id,
                action="bay_changed",
                description=f"Пост: {bay.name if bay else 'не назначен'}.",
                user_name=employee.name,
            )

    if "employee_id" in updates:
        employee_id = updates["employee_id"]
        assigned = db.get(Employee, employee_id) if employee_id else None
        if employee_id and (not assigned or not assigned.active or assigned.role != "detailer"):
            raise HTTPException(status_code=400, detail="Выбранный мастер недоступен.")
        if order.employee_id != employee_id:
            order.employee_id = employee_id
            add_activity(
                db,
                order_id=order.id,
                action="employee_changed",
                description=f"Мастер: {assigned.name if assigned else 'не назначен'}.",
                user_name=employee.name,
            )

    if "estimated_ready_at" in updates:
        order.estimated_ready_at = updates["estimated_ready_at"]
    order.updated_at = now_utc()
    db.commit()
    db.refresh(order)
    return work_order_payload(db, order, detailer=employee.role == "detailer")


@router.put("/work-orders/{order_id}/inspection", response_model=InspectionRead)
def save_inspection(
    order_id: int,
    payload: InspectionInput,
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    if employee.role not in {"admin", "advisor", "detailer"}:
        raise HTTPException(status_code=403, detail="Недостаточно прав.")
    inspection = db.scalar(select(Inspection).where(Inspection.order_id == order.id))
    if not inspection:
        inspection = Inspection(
            order_id=order.id,
            odometer=payload.odometer,
            fuel_percent=payload.fuel_percent,
            condition_notes=payload.condition_notes.strip(),
            documents=payload.documents,
            updated_at=now_utc(),
        )
        db.add(inspection)
        db.flush()
    else:
        inspection.odometer = payload.odometer
        inspection.fuel_percent = payload.fuel_percent
        inspection.condition_notes = payload.condition_notes.strip()
        inspection.documents = payload.documents
        inspection.updated_at = now_utc()
        db.query(DamageMark).filter(DamageMark.inspection_id == inspection.id).delete()
    db.flush()
    for mark in payload.damage:
        if mark.severity not in {"minor", "medium", "major"}:
            raise HTTPException(status_code=400, detail="Неизвестный уровень повреждения.")
        db.add(
            DamageMark(
                inspection_id=inspection.id,
                part=mark.part.strip(),
                x=mark.x,
                y=mark.y,
                severity=mark.severity,
                description=mark.description.strip(),
            )
        )
    order.odometer = payload.odometer
    order.fuel_percent = payload.fuel_percent
    order.updated_at = now_utc()
    vehicle = db.get(Vehicle, order.vehicle_id)
    if vehicle:
        vehicle.odometer = payload.odometer
    add_activity(
        db,
        order_id=order.id,
        action="inspection_saved",
        description=f"Сохранён осмотр автомобиля; отмечено повреждений: {len(payload.damage)}.",
        user_name=employee.name,
    )
    db.commit()
    db.refresh(inspection)
    return inspection_payload(db, order.id) or {}


@router.put("/work-orders/{order_id}/estimate", response_model=EstimateRead)
def save_estimate(
    order_id: int,
    payload: EstimateInput,
    employee: Employee = Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    existing = {
        line.id: line
        for line in db.scalars(select(EstimateLine).where(EstimateLine.order_id == order.id)).all()
    }
    kept: set[int] = set()
    for item in payload.items:
        if item.service_id and not db.get(Service, item.service_id):
            raise HTTPException(status_code=400, detail="Услуга не найдена.")
        if item.id and item.id not in existing:
            raise HTTPException(status_code=400, detail="Строка сметы не относится к этому заказу.")
        assigned_id = item.employee_id if item.employee_id is not None else order.employee_id
        assigned = db.get(Employee, assigned_id) if assigned_id else None
        if assigned_id and (not assigned or assigned.role != "detailer" or not assigned.active):
            raise HTTPException(status_code=400, detail="Мастер для строки сметы недоступен.")
        approval = item.approval_status.value if item.approval_status else "not_required"
        if item.id:
            line = existing[item.id]
            kept.add(item.id)
        else:
            line = EstimateLine(order_id=order.id, name=item.name, category=item.category.value, quantity=1, unit_price=0)
            db.add(line)
        line.service_id = item.service_id
        line.name = item.name.strip()
        line.category = item.category.value
        line.quantity = item.quantity
        line.unit_price = item.unit_price
        line.approval_status = approval
        line.employee_id = assigned.id if assigned else None
        line.commission_rate = assigned.commission_rate if assigned and item.category.value == "service" else 0
    for item_id, line in existing.items():
        if item_id not in kept:
            db.delete(line)
    order.discount_percent = payload.discount_percent
    order.updated_at = now_utc()
    add_activity(
        db,
        order_id=order.id,
        action="estimate_updated",
        description=f"Смета обновлена: {len(payload.items)} строк.",
        user_name=employee.name,
    )
    db.commit()
    db.refresh(order)
    return estimate_payload(db, order)


@router.get("/work-orders/{order_id}/checklist", response_model=list[ChecklistItemRead])
def get_checklist(
    order_id: int,
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> list[dict]:
    accessible_order(db, order_id, employee)
    return checklist_payload(db, order_id)


@router.patch(
    "/work-orders/{order_id}/checklist/{item_id}",
    response_model=ChecklistItemRead,
)
def update_checklist_item(
    order_id: int,
    item_id: int,
    payload: ChecklistUpdate,
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    item = db.get(ChecklistItem, item_id)
    if not item or item.order_id != order.id:
        raise HTTPException(status_code=404, detail="Пункт чек-листа не найден.")
    item.completed = payload.completed
    item.completed_by = employee.name if payload.completed else None
    item.completed_at = now_utc() if payload.completed else None
    order.updated_at = now_utc()
    add_activity(
        db,
        order_id=order.id,
        action="checklist_updated",
        description=f"{'Выполнено' if payload.completed else 'Снят статус'}: {item.label}.",
        user_name=employee.name,
    )
    db.commit()
    return {
        "id": item.id,
        "label": item.label,
        "completed": item.completed,
        "completedBy": item.completed_by,
        "completedAt": item.completed_at,
    }


@router.post(
    "/work-orders/{order_id}/photos",
    status_code=201,
    response_model=PhotoRead,
)
async def upload_photo(
    order_id: int,
    file: UploadFile = File(...),
    category: PhotoCategory = Form(...),
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Файл превышает лимит 10 МБ.")
    if not data:
        raise HTTPException(status_code=400, detail="Файл пуст.")
    declared = (file.content_type or "").lower()
    try:
        storage_type, storage_key, file_name = store_bytes(file.filename or "photo", declared, data)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    photo = Photo(
        order_id=order.id,
        file_name=file_name,
        content_type=declared,
        size=len(data),
        category=category.value,
        storage_type=storage_type,
        storage_key=storage_key,
        created_by=employee.name,
        created_at=now_utc(),
    )
    db.add(photo)
    order.updated_at = now_utc()
    add_activity(
        db,
        order_id=order.id,
        action="photo_added",
        description=f"Добавлено фото: {category.value}.",
        user_name=employee.name,
    )
    db.commit()
    db.refresh(photo)
    return photo_payload(photo)


@router.post("/work-orders/{order_id}/tracking-link")
def create_tracking_link(
    order_id: int,
    request: Request,
    employee: Employee = Depends(require_manager),
    db: Session = Depends(get_db),
) -> dict:
    order = accessible_order(db, order_id, employee)
    token = secrets.token_urlsafe(32)
    order.tracking_token_hash = _token_hash(token)
    order.updated_at = now_utc()
    add_activity(
        db,
        order_id=order.id,
        action="tracking_link_created",
        description="Создана новая ссылка клиента; прежняя ссылка отозвана.",
        user_name=employee.name,
    )
    db.commit()
    url = f"{_public_base_url(request)}/track/{token}"
    qr = qrcode.QRCode(box_size=6, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#242b2f", back_color="#ffffff")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    qr_data = base64.b64encode(buffer.getvalue()).decode("ascii")
    return {
        "url": url,
        "token": token,
        "qrImageUrl": f"data:image/png;base64,{qr_data}",
    }


@router.get("/work-orders/{order_id}/intake.pdf")
def get_intake_pdf(
    order_id: int,
    employee: Employee = Depends(require_manager),
    db: Session = Depends(get_db),
) -> Response:
    order = accessible_order(db, order_id, employee)
    payload = work_order_detail_payload(db, order, detailer=employee.role == "detailer")
    data = work_order_pdf(
        order={**payload, "statusLabel": "Приёмка автомобиля"},
        estimate=payload["estimate"],
        inspection=payload["inspection"],
        document_title="Акт приёмки автомобиля",
    )
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{order.number}-intake.pdf"'},
    )


@router.get("/work-orders/{order_id}/repair-order.pdf")
def get_repair_order_pdf(
    order_id: int,
    employee: Employee = Depends(require_manager),
    db: Session = Depends(get_db),
) -> Response:
    order = accessible_order(db, order_id, employee)
    payload = work_order_detail_payload(db, order, detailer=employee.role == "detailer")
    data = work_order_pdf(
        order={**payload, "statusLabel": order.status},
        estimate=payload["estimate"],
        inspection=payload["inspection"],
        document_title="Заказ-наряд",
    )
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{order.number}-repair-order.pdf"'},
    )


@router.get("/files/{photo_id}")
def get_photo(
    photo_id: int,
    employee: Employee = Depends(current_employee),
    db: Session = Depends(get_db),
) -> Response:
    photo = db.get(Photo, photo_id)
    if not photo:
        raise HTTPException(status_code=404, detail="Фото не найдено.")
    accessible_order(db, photo.order_id, employee)
    try:
        data = read_bytes(photo)
    except (OSError, ValueError, RuntimeError):
        logger.exception("Unable to read photo id=%s", photo.id)
        raise HTTPException(status_code=404, detail="Фото временно недоступно.")
    return Response(
        content=data,
        media_type=photo.content_type,
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
