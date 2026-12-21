from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class Employee(Base):
    __tablename__ = "ac_employees"
    __table_args__ = (UniqueConstraint("email", name="uq_ac_employees_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    specialization: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    commission_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Client(Base):
    __tablename__ = "ac_clients"
    __table_args__ = (Index("ix_ac_clients_phone", "phone"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Vehicle(Base):
    __tablename__ = "ac_vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("ac_clients.id", ondelete="CASCADE"), nullable=False, index=True)
    make: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    plate: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    vehicle_class: Mapped[str] = mapped_column(String(24), nullable=False)
    odometer: Mapped[int | None] = mapped_column(Integer)
    last_visit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Bay(Base):
    __tablename__ = "ac_bays"
    __table_args__ = (UniqueConstraint("name", name="uq_ac_bays_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    bay_type: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")


class Service(Base):
    __tablename__ = "ac_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    base_price: Mapped[int] = mapped_column(Integer, nullable=False)
    class_adjustments: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Appointment(Base):
    __tablename__ = "ac_appointments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    vehicle_make: Mapped[str] = mapped_column(String(80), nullable=False)
    vehicle_model: Mapped[str] = mapped_column(String(80), nullable=False)
    vehicle_class: Mapped[str] = mapped_column(String(24), nullable=False)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("ac_services.id", ondelete="SET NULL"))
    desired_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="new")
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class WorkOrder(Base):
    __tablename__ = "ac_work_orders"
    __table_args__ = (
        UniqueConstraint("number", name="uq_ac_work_orders_number"),
        Index("ix_ac_work_orders_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    number: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("ac_clients.id", ondelete="RESTRICT"), nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("ac_vehicles.id", ondelete="RESTRICT"), nullable=False, index=True)
    bay_id: Mapped[int | None] = mapped_column(ForeignKey("ac_bays.id", ondelete="SET NULL"))
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("ac_employees.id", ondelete="SET NULL"))
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("ac_appointments.id", ondelete="SET NULL"))
    odometer: Mapped[int | None] = mapped_column(Integer)
    fuel_percent: Mapped[int | None] = mapped_column(Integer)
    discount_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    estimated_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    tracking_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Inspection(Base):
    __tablename__ = "ac_inspections"
    __table_args__ = (UniqueConstraint("order_id", name="uq_ac_inspections_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("ac_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    odometer: Mapped[int] = mapped_column(Integer, nullable=False)
    fuel_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    condition_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    documents: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DamageMark(Base):
    __tablename__ = "ac_damage_marks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("ac_inspections.id", ondelete="CASCADE"), nullable=False, index=True)
    part: Mapped[str] = mapped_column(String(80), nullable=False)
    x: Mapped[float] = mapped_column(Float, nullable=False)
    y: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")


class EstimateLine(Base):
    __tablename__ = "ac_estimate_lines"
    __table_args__ = (Index("ix_ac_estimate_order", "order_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("ac_work_orders.id", ondelete="CASCADE"), nullable=False)
    service_id: Mapped[int | None] = mapped_column(ForeignKey("ac_services.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False, default=1)
    unit_price: Mapped[int] = mapped_column(Integer, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_required")
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("ac_employees.id", ondelete="SET NULL"))
    commission_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0)


class ChecklistItem(Base):
    __tablename__ = "ac_checklist_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("ac_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(180), nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_by: Mapped[str | None] = mapped_column(String(120))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Photo(Base):
    __tablename__ = "ac_photos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("ac_work_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(40), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    storage_type: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(600), nullable=False)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Activity(Base):
    __tablename__ = "ac_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("ac_work_orders.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    user_name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
