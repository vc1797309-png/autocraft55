from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .helpers import now_utc
from .models import (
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
from .storage import store_bytes

SEED_ASSET_DIR = Path(
    os.environ.get(
        "AUTOCRAFT_SEED_ASSET_DIR",
        str(Path(__file__).resolve().parents[2] / "public" / "images"),
    )
).resolve()
CHECKLIST_LABELS = [
    "Зафиксировать состояние автомобиля",
    "Проверить комплектность салона",
    "Выполнить согласованные работы",
    "Провести контроль качества",
    "Подготовить автомобиль к выдаче",
]
ROLE_EMAILS = {
    "admin": "owner@autocraft55.demo",
    "advisor": "advisor@autocraft55.demo",
    "detailer": "detailer@autocraft55.demo",
    "detailer2": "detailer2@autocraft55.demo",
}


def seed_demo(db: Session) -> None:
    if db.scalar(select(Employee.id).where(Employee.email == ROLE_EMAILS["admin"])):
        return

    now = now_utc()
    employees = [
        Employee(
            name="Алексей · руководитель",
            email=ROLE_EMAILS["admin"],
            role="admin",
            phone="+7 000 000 00 01",
            specialization="Управление сервисом",
            commission_rate=0,
            active=True,
            created_at=now,
        ),
        Employee(
            name="Мария · приёмщик",
            email=ROLE_EMAILS["advisor"],
            role="advisor",
            phone="+7 000 000 00 02",
            specialization="Приёмка и работа с клиентами",
            commission_rate=0,
            active=True,
            created_at=now,
        ),
        Employee(
            name="Дмитрий · мастер",
            email=ROLE_EMAILS["detailer"],
            role="detailer",
            phone="+7 000 000 00 03",
            specialization="Детейлинг и защитные покрытия",
            commission_rate=28,
            active=True,
            created_at=now,
        ),
        Employee(
            name="Илья · мастер",
            email=ROLE_EMAILS["detailer2"],
            role="detailer",
            phone="+7 000 000 00 04",
            specialization="Полировка и подготовка кузова",
            commission_rate=25,
            active=True,
            created_at=now,
        ),
    ]
    db.add_all(employees)
    db.flush()
    admin, advisor, first_detailer, second_detailer = employees

    bays = [
        Bay(name="Пост 01 · Детейлинг", bay_type="Детейлинг", status="active"),
        Bay(name="Пост 02 · Полировка", bay_type="Полировка", status="active"),
        Bay(name="Пост 03 · Защитные покрытия", bay_type="Покрытия", status="active"),
        Bay(name="Пост 04 · Выдача", bay_type="Контроль и выдача", status="active"),
    ]
    db.add_all(bays)
    db.flush()

    services = [
        Service(name="Комплексная мойка", category="detailing", description="Деликатная мойка кузова и уход за салоном.", base_price=6500, class_adjustments={"compact": 0.85, "sedan": 1, "crossover": 1.15, "suv": 1.3, "premium": 1.45}, duration_minutes=180, active=True),
        Service(name="Полировка кузова", category="detailing", description="Восстановление блеска и удаление лёгких следов эксплуатации.", base_price=26000, class_adjustments={"compact": 0.85, "sedan": 1, "crossover": 1.15, "suv": 1.3, "premium": 1.5}, duration_minutes=600, active=True),
        Service(name="Керамическое покрытие", category="protection", description="Защитное покрытие с подготовкой поверхности.", base_price=39000, class_adjustments={"compact": 0.9, "sedan": 1, "crossover": 1.2, "suv": 1.4, "premium": 1.6}, duration_minutes=720, active=True),
        Service(name="Антигравийная плёнка · передняя часть", category="protection", description="Защита уязвимых деталей кузова прозрачной плёнкой.", base_price=58000, class_adjustments={"compact": 0.85, "sedan": 1, "crossover": 1.2, "suv": 1.35, "premium": 1.6}, duration_minutes=900, active=True),
        Service(name="Химчистка салона", category="detailing", description="Глубокая очистка текстиля и пластика.", base_price=18000, class_adjustments={"compact": 0.85, "sedan": 1, "crossover": 1.1, "suv": 1.25, "premium": 1.4}, duration_minutes=480, active=True),
        Service(name="Полировка фар", category="maintenance", description="Очистка и восстановление прозрачности оптики.", base_price=7500, class_adjustments={"compact": 1, "sedan": 1, "crossover": 1.1, "suv": 1.15, "premium": 1.2}, duration_minutes=150, active=True),
        Service(name="Защитная обработка стёкол", category="protection", description="Гидрофобный состав для улучшения обзора в непогоду.", base_price=5500, class_adjustments={"compact": 1, "sedan": 1, "crossover": 1.1, "suv": 1.2, "premium": 1.25}, duration_minutes=120, active=True),
        Service(name="Озонация салона", category="maintenance", description="Обработка салона для устранения стойких запахов.", base_price=4500, class_adjustments={"compact": 1, "sedan": 1, "crossover": 1.1, "suv": 1.2, "premium": 1.25}, duration_minutes=90, active=True),
    ]
    db.add_all(services)
    db.flush()

    clients = [
        Client(
            name=f"Демо-клиент {index:02d}",
            phone=f"+7 000 000 01 {index:02d}",
            email=f"client{index:02d}@example.invalid",
            created_at=now - timedelta(days=index * 11),
        )
        for index in range(1, 13)
    ]
    db.add_all(clients)
    db.flush()

    vehicle_specs = [
        ("Toyota", "Camry", "sedan"),
        ("Skoda", "Octavia", "sedan"),
        ("Kia", "Sportage", "crossover"),
        ("Hyundai", "Tucson", "crossover"),
        ("Volkswagen", "Tiguan", "crossover"),
        ("BMW", "3 Series", "premium"),
        ("Haval", "Jolion", "crossover"),
        ("Mazda", "CX-5", "suv"),
        ("Lada", "Vesta", "compact"),
        ("Audi", "A4", "premium"),
    ]
    vehicles = [
        Vehicle(
            client_id=clients[index].id,
            make=make,
            model=model,
            plate=f"DEMO-{index + 1:02d}",
            vehicle_class=vehicle_class,
            odometer=21_000 + index * 7_500,
        )
        for index, (make, model, vehicle_class) in enumerate(vehicle_specs)
    ]
    db.add_all(vehicles)
    db.flush()

    statuses = [
        "scheduled",
        "scheduled",
        "intake",
        "intake",
        "in_progress",
        "in_progress",
        "quality_control",
        "ready",
        "completed",
        "completed",
    ]
    orders: list[WorkOrder] = []
    for index, state in enumerate(statuses):
        if state == "completed":
            days_ago = 190 if index == 8 else 235
        else:
            days_ago = min(index + 1, 8)
        created_at = now - timedelta(days=days_ago)
        completed_at = created_at + timedelta(hours=8) if state == "completed" else None
        order = WorkOrder(
            number=f"AC-{now.year}-{index + 1:04d}",
            status=state,
            client_id=clients[index].id,
            vehicle_id=vehicles[index].id,
            bay_id=bays[index].id if index < len(bays) and state not in {"scheduled", "completed"} else None,
            employee_id=first_detailer.id if index % 2 == 0 else second_detailer.id,
            odometer=vehicles[index].odometer,
            fuel_percent=28 + (index * 7) % 58,
            discount_percent=5 if index == 4 else 0,
            estimated_ready_at=now + timedelta(hours=4 + index * 2) if state not in {"completed"} else None,
            created_at=created_at,
            updated_at=completed_at or created_at,
            completed_at=completed_at,
        )
        orders.append(order)
        db.add(order)
    db.flush()

    service_by_name = {service.name: service for service in services}
    employee_by_id = {employee.id: employee for employee in employees}
    service_cycle = [
        "Комплексная мойка",
        "Полировка кузова",
        "Керамическое покрытие",
        "Антигравийная плёнка · передняя часть",
        "Химчистка салона",
        "Полировка фар",
        "Защитная обработка стёкол",
        "Озонация салона",
    ]
    for index, order in enumerate(orders):
        completed_steps = {
            "scheduled": 0,
            "intake": 1,
            "in_progress": 2,
            "quality_control": 4,
            "ready": 5,
            "completed": 5,
        }[order.status]
        for checklist_index, label in enumerate(CHECKLIST_LABELS):
            completed = checklist_index < completed_steps
            db.add(
                ChecklistItem(
                    order_id=order.id,
                    label=label,
                    completed=completed,
                    completed_by=first_detailer.name if completed else None,
                    completed_at=order.updated_at if completed else None,
                )
            )
        inspection = Inspection(
            order_id=order.id,
            odometer=order.odometer or 0,
            fuel_percent=order.fuel_percent or 0,
            condition_notes=(
                "Кузов осмотрен при дневном свете. Комплектность и состояние салона зафиксированы."
                if index % 2 == 0
                else ""
            ),
            documents=["registration_certificate", "insurance"],
            updated_at=order.updated_at,
        )
        db.add(inspection)
        db.flush()
        if index in {2, 5, 8}:
            db.add(
                DamageMark(
                    inspection_id=inspection.id,
                    part="Передняя дверь",
                    x=60,
                    y=44,
                    severity="minor",
                    description="Небольшой след эксплуатации, зафиксирован при приёмке.",
                )
            )
        main_service = service_by_name[service_cycle[index % len(service_cycle)]]
        assigned = employee_by_id[order.employee_id] if order.employee_id else first_detailer
        db.add(
            EstimateLine(
                order_id=order.id,
                service_id=main_service.id,
                name=main_service.name,
                category="service",
                quantity=1,
                unit_price=main_service.base_price,
                approval_status="not_required",
                employee_id=assigned.id,
                commission_rate=assigned.commission_rate,
            )
        )
        db.add(
            EstimateLine(
                order_id=order.id,
                service_id=None,
                name="Расходные материалы",
                category="material",
                quantity=1,
                unit_price=1800 + (index % 4) * 450,
                approval_status="not_required",
                employee_id=None,
                commission_rate=0,
            )
        )
        if index == 5:
            extra = service_by_name["Защитная обработка стёкол"]
            db.add(
                EstimateLine(
                    order_id=order.id,
                    service_id=extra.id,
                    name=extra.name,
                    category="service",
                    quantity=1,
                    unit_price=extra.base_price,
                    approval_status="pending",
                    employee_id=assigned.id,
                    commission_rate=assigned.commission_rate,
                )
            )
        db.add(
            Activity(
                order_id=order.id,
                action="order_created",
                description=f"Демо-заказ {order.number} создан.",
                user_name=advisor.name,
                created_at=order.created_at,
            )
        )

    appointments = [
        Appointment(
            name=f"Заявка · клиент {index:02d}",
            phone=f"+7 000 000 02 {index:02d}",
            vehicle_make=vehicle_specs[index - 1][0],
            vehicle_model=vehicle_specs[index - 1][1],
            vehicle_class=vehicle_specs[index - 1][2],
            service_id=services[index - 1].id,
            desired_at=now + timedelta(days=index, hours=11),
            status="new" if index < 3 else "contacted",
            comment="Синтетическая демо-заявка",
            created_at=now - timedelta(hours=index * 5),
        )
        for index in range(1, 5)
    ]
    db.add_all(appointments)
    db.flush()

    # Generated workshop photos are persisted through the same S3/local adapter as user uploads.
    demo_photos = [
        (4, "detailing-process.webp", "process"),
        (6, "detailing-finish.webp", "after"),
        (8, "autocraft-hero.webp", "before"),
    ]
    for order_index, filename, category in demo_photos:
        path = SEED_ASSET_DIR / filename
        if not path.is_file():
            raise RuntimeError(f"Required demo image is missing: {path}")
        data = path.read_bytes()
        content_type = "image/webp"
        storage_type, storage_key, safe_name = store_bytes(filename, content_type, data)
        db.add(
            Photo(
                order_id=orders[order_index].id,
                file_name=safe_name,
                content_type=content_type,
                size=len(data),
                category=category,
                storage_type=storage_type,
                storage_key=storage_key,
                created_by=advisor.name,
                created_at=orders[order_index].updated_at,
            )
        )
    db.commit()
