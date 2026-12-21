from __future__ import annotations

import hashlib
import logging
import os

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..helpers import add_activity, now_utc, public_tracking_payload
from ..models import Appointment, Client, EstimateLine, Photo, Service, WorkOrder
from ..pricing import order_total
from ..schemas import ApprovalInput, ApprovalRead, AppointmentInput, AppointmentReceipt, PublicLanding, PublicTrackingRead
from ..storage import read_bytes

logger = logging.getLogger("autocraft55.public")
router = APIRouter(prefix="/api/autocraft55/public")
DEMO_TRACKER_TOKEN = "autocraft55-public-demo-tracker-token-2026"
DEMO_TRACKER_ORDER_SUFFIX = "-0005"


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _tracking_order(db: Session, token: str) -> WorkOrder | None:
    if token == DEMO_TRACKER_TOKEN:
        if os.environ.get("AUTOCRAFT_DEMO_ENABLED", "true").lower() == "false":
            return None
        return db.scalar(
            select(WorkOrder)
            .join(Client, Client.id == WorkOrder.client_id)
            .where(WorkOrder.number.like(f"AC-%{DEMO_TRACKER_ORDER_SUFFIX}"))
            .where(Client.email == "client05@example.invalid")
            .order_by(WorkOrder.id.desc())
        )
    if len(token) < 32 or len(token) > 128:
        return None
    return db.scalar(
        select(WorkOrder).where(WorkOrder.tracking_token_hash == _token_hash(token))
    )


def _public_base_url() -> str:
    configured = os.environ.get("PUBLIC_APP_URL", "").strip().rstrip("/")
    if configured:
        return configured
    dev_domain = os.environ.get("REPLIT_DEV_DOMAIN", "").strip()
    if dev_domain:
        return f"https://{dev_domain}/autocraft55"
    return ""


def _appointment_payload(db: Session, appointment: Appointment) -> dict:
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


@router.get("/landing", response_model=PublicLanding)
def public_landing(db: Session = Depends(get_db)) -> dict:
    services = db.scalars(
        select(Service).where(Service.active.is_(True)).order_by(Service.category, Service.name)
    ).all()
    return {
        "businessName": os.environ.get("AUTOCRAFT_BUSINESS_NAME", "AutoCraft 55"),
        "city": os.environ.get("AUTOCRAFT_CITY", "Омск"),
        "phone": os.environ.get("AUTOCRAFT_PHONE", "Запись через форму на сайте"),
        "address": os.environ.get("AUTOCRAFT_ADDRESS", "Точный адрес сообщим при подтверждении записи"),
        "hours": os.environ.get("AUTOCRAFT_HOURS", "По предварительной записи"),
        "services": [
            {
                "id": service.id,
                "name": service.name,
                "category": service.category,
                "description": service.description,
                "basePrice": service.base_price,
                "classAdjustments": service.class_adjustments,
                "durationMinutes": service.duration_minutes,
                "active": service.active,
            }
            for service in services
        ],
        "vehicleClasses": [
            {"value": "compact", "label": "Компакт"},
            {"value": "sedan", "label": "Седан"},
            {"value": "crossover", "label": "Кроссовер"},
            {"value": "suv", "label": "Внедорожник"},
            {"value": "premium", "label": "Премиум"},
        ],
    }


@router.post("/appointments", status_code=201, response_model=AppointmentReceipt)
def create_appointment(
    payload: AppointmentInput,
    db: Session = Depends(get_db),
) -> dict:
    service = None
    if payload.service_id:
        service = db.get(Service, payload.service_id)
        if not service or not service.active:
            raise HTTPException(status_code=400, detail="Услуга больше недоступна.")
    appointment = Appointment(
        name=payload.name.strip(),
        phone=payload.phone.strip(),
        vehicle_make=payload.vehicle_make.strip(),
        vehicle_model=payload.vehicle_model.strip(),
        vehicle_class=payload.vehicle_class.value,
        service_id=service.id if service else None,
        desired_at=payload.desired_at,
        status="new",
        comment=payload.comment.strip(),
        created_at=now_utc(),
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)

    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if bot_token and chat_id:
        text = (
            "Новая заявка AutoCraft 55\n"
            f"Клиент: {appointment.name}\n"
            f"Телефон: {appointment.phone}\n"
            f"Автомобиль: {appointment.vehicle_make} {appointment.vehicle_model}\n"
            f"Запрошено: {appointment.desired_at.isoformat()}"
        )
        try:
            httpx.post(
                f"https://api.telegram.org/bot{bot_token}/sendMessage",
                json={"chat_id": chat_id, "text": text},
                timeout=5,
            ).raise_for_status()
        except httpx.HTTPError:
            logger.warning("Telegram notification failed for appointment id=%s", appointment.id)

    return {
        "id": appointment.id,
        "status": appointment.status,
        "message": "Заявка принята. Мастер-приёмщик свяжется с вами для подтверждения времени.",
    }


@router.get("/track/{token}", response_model=PublicTrackingRead)
def public_tracking(token: str, db: Session = Depends(get_db)) -> dict:
    order = _tracking_order(db, token)
    if not order:
        raise HTTPException(status_code=404, detail="Ссылка не найдена или уже заменена.")
    return public_tracking_payload(db, order, token)


@router.post("/track/{token}/approvals/{item_id}", response_model=ApprovalRead)
def approve_extra_work(
    token: str,
    item_id: int,
    payload: ApprovalInput,
    db: Session = Depends(get_db),
) -> dict:
    order = _tracking_order(db, token)
    line = db.get(EstimateLine, item_id)
    if not order or not line or line.order_id != order.id or line.approval_status != "pending":
        raise HTTPException(status_code=404, detail="Ожидающая согласования работа не найдена.")
    line.approval_status = "approved" if payload.approved else "declined"
    order.updated_at = now_utc()
    add_activity(
        db,
        order_id=order.id,
        action="extra_work_approved" if payload.approved else "extra_work_declined",
        description=f"Клиент {'согласовал' if payload.approved else 'отклонил'} дополнительную работу «{line.name}».",
        user_name="Клиент",
    )
    db.commit()
    return {
        "approvalStatus": line.approval_status,
        "total": order_total(db, order),
    }


@router.get("/track/{token}/photos/{photo_id}")
def public_photo(
    token: str,
    photo_id: int,
    db: Session = Depends(get_db),
) -> Response:
    order = _tracking_order(db, token)
    photo = db.get(Photo, photo_id)
    if not order or not photo or photo.order_id != order.id:
        raise HTTPException(status_code=404, detail="Файл не найден.")
    try:
        data = read_bytes(photo)
    except (OSError, ValueError, RuntimeError):
        logger.exception("Unable to read public photo id=%s", photo.id)
        raise HTTPException(status_code=404, detail="Файл временно недоступен.")
    return Response(
        content=data,
        media_type=photo.content_type,
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
