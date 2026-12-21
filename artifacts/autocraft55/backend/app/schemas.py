from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Contract(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True, extra="forbid")


class Role(str, Enum):
    admin = "admin"
    advisor = "advisor"
    detailer = "detailer"


class VehicleClass(str, Enum):
    compact = "compact"
    sedan = "sedan"
    crossover = "crossover"
    suv = "suv"
    premium = "premium"


class WorkOrderStatus(str, Enum):
    scheduled = "scheduled"
    intake = "intake"
    in_progress = "in_progress"
    quality_control = "quality_control"
    ready = "ready"
    completed = "completed"


class Period(str, Enum):
    day = "day"
    week = "week"
    month = "month"


class ServiceCategory(str, Enum):
    detailing = "detailing"
    protection = "protection"
    maintenance = "maintenance"
    repair = "repair"
    materials = "materials"


class WorkLineCategory(str, Enum):
    service = "service"
    material = "material"
    part = "part"


class ApprovalStatus(str, Enum):
    not_required = "not_required"
    pending = "pending"
    approved = "approved"
    declined = "declined"


class AppointmentStatus(str, Enum):
    new = "new"
    contacted = "contacted"
    scheduled = "scheduled"
    declined = "declined"


class PhotoCategory(str, Enum):
    before = "before"
    process = "process"
    after = "after"
    damage = "damage"


class SessionUser(Contract):
    id: int
    name: str
    email: str
    role: Role


class SessionState(Contract):
    authenticated: bool
    user: SessionUser | None


class DemoRole(Contract):
    role: Role
    name: str
    email: str


class DemoInfo(Contract):
    enabled: bool
    roles: list[DemoRole]
    demo_password: str | None = Field(alias="demoPassword")


class DemoLoginInput(Contract):
    role: Role
    password: str = Field(min_length=1, max_length=120)


class ServiceRead(Contract):
    id: int
    name: str
    category: ServiceCategory
    description: str
    base_price: int = Field(alias="basePrice")
    class_adjustments: dict[str, float] = Field(alias="classAdjustments")
    duration_minutes: int = Field(alias="durationMinutes")
    active: bool


class ServiceInput(Contract):
    name: str = Field(min_length=2, max_length=140)
    category: ServiceCategory
    description: str = Field(default="", max_length=1200)
    base_price: int = Field(alias="basePrice", ge=0)
    class_adjustments: dict[str, float] = Field(alias="classAdjustments")
    duration_minutes: int = Field(alias="durationMinutes", ge=1, le=1440)
    active: bool = True


class ServiceUpdate(Contract):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    category: ServiceCategory | None = None
    description: str | None = Field(default=None, max_length=1200)
    base_price: int | None = Field(default=None, alias="basePrice", ge=0)
    class_adjustments: dict[str, float] | None = Field(default=None, alias="classAdjustments")
    duration_minutes: int | None = Field(default=None, alias="durationMinutes", ge=1, le=1440)
    active: bool | None = None


class AppointmentInput(Contract):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    vehicle_make: str = Field(alias="vehicleMake", min_length=1, max_length=80)
    vehicle_model: str = Field(alias="vehicleModel", min_length=1, max_length=80)
    vehicle_class: VehicleClass = Field(alias="vehicleClass")
    service_id: int | None = Field(default=None, alias="serviceId", ge=1)
    desired_at: datetime = Field(alias="desiredAt")
    comment: str = Field(default="", max_length=1200)


class AppointmentUpdate(Contract):
    status: AppointmentStatus


class AppointmentReceipt(Contract):
    id: int
    status: AppointmentStatus
    message: str


class AppointmentRead(Contract):
    id: int
    name: str
    phone: str
    vehicle_make: str = Field(alias="vehicleMake")
    vehicle_model: str = Field(alias="vehicleModel")
    vehicle_class: VehicleClass = Field(alias="vehicleClass")
    service_name: str | None = Field(alias="serviceName")
    desired_at: datetime = Field(alias="desiredAt")
    status: AppointmentStatus
    comment: str
    created_at: datetime = Field(alias="createdAt")


class WorkOrderInput(Contract):
    client_name: str = Field(alias="clientName", min_length=2, max_length=120)
    client_phone: str = Field(alias="clientPhone", min_length=7, max_length=30)
    vehicle_make: str = Field(alias="vehicleMake", min_length=1, max_length=80)
    vehicle_model: str = Field(alias="vehicleModel", min_length=1, max_length=80)
    plate: str = Field(default="", max_length=20)
    vehicle_class: VehicleClass = Field(alias="vehicleClass")
    bay_id: int | None = Field(default=None, alias="bayId", ge=1)
    employee_id: int | None = Field(default=None, alias="employeeId", ge=1)
    appointment_id: int | None = Field(default=None, alias="appointmentId", ge=1)
    estimated_ready_at: datetime | None = Field(default=None, alias="estimatedReadyAt")


class WorkOrderUpdate(Contract):
    status: WorkOrderStatus | None = None
    bay_id: int | None = Field(default=None, alias="bayId", ge=1)
    employee_id: int | None = Field(default=None, alias="employeeId", ge=1)
    estimated_ready_at: datetime | None = Field(default=None, alias="estimatedReadyAt")


class DamageMarkInput(Contract):
    part: str = Field(min_length=1, max_length=80)
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    severity: str
    description: str = Field(default="", max_length=500)


class InspectionInput(Contract):
    odometer: int = Field(ge=0, le=2_000_000)
    fuel_percent: int = Field(alias="fuelPercent", ge=0, le=100)
    condition_notes: str = Field(alias="conditionNotes", default="", max_length=3000)
    documents: list[str]
    damage: list[DamageMarkInput]


class EstimateLineInput(Contract):
    id: int | None = None
    service_id: int | None = Field(default=None, alias="serviceId")
    name: str = Field(min_length=1, max_length=180)
    category: WorkLineCategory
    quantity: float = Field(gt=0, le=999)
    unit_price: int = Field(alias="unitPrice", ge=0, le=100_000_000)
    approval_status: ApprovalStatus | None = Field(default=None, alias="approvalStatus")
    employee_id: int | None = Field(default=None, alias="employeeId")


class EstimateInput(Contract):
    items: list[EstimateLineInput] = Field(max_length=100)
    discount_percent: float = Field(alias="discountPercent", ge=0, le=100)


class ChecklistUpdate(Contract):
    completed: bool


class ApprovalInput(Contract):
    approved: bool


class ClientInput(Contract):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=7, max_length=30)
    email: str | None = Field(default=None, max_length=200)
    vehicle_make: str = Field(alias="vehicleMake", min_length=1, max_length=80)
    vehicle_model: str = Field(alias="vehicleModel", min_length=1, max_length=80)
    plate: str = Field(default="", max_length=20)
    vehicle_class: VehicleClass = Field(alias="vehicleClass")


class BayInput(Contract):
    name: str = Field(min_length=2, max_length=80)
    type: str = Field(min_length=2, max_length=80)
    status: str = "active"


class BayUpdate(Contract):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    type: str | None = Field(default=None, min_length=2, max_length=80)
    status: str | None = None


class EmployeeInput(Contract):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=200)
    role: Role
    phone: str = Field(default="", max_length=30)
    specialization: str = Field(default="", max_length=180)
    commission_rate: float = Field(alias="commissionRate", ge=0, le=100)
    active: bool = True


class EmployeeUpdate(Contract):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    email: str | None = Field(default=None, max_length=200)
    role: Role | None = None
    phone: str | None = Field(default=None, max_length=30)
    specialization: str | None = Field(default=None, max_length=180)
    commission_rate: float | None = Field(default=None, alias="commissionRate", ge=0, le=100)
    active: bool | None = None


class PublicVehicleClass(Contract):
    value: VehicleClass
    label: str


class PublicLanding(Contract):
    business_name: str = Field(alias="businessName")
    city: str
    phone: str
    address: str
    hours: str
    services: list[ServiceRead]
    vehicle_classes: list[PublicVehicleClass] = Field(alias="vehicleClasses")


class BayRead(Contract):
    id: int
    name: str
    type: str
    status: str
    current_order_id: int | None = Field(alias="currentOrderId")
    current_order_number: str | None = Field(alias="currentOrderNumber")


class EmployeeRead(Contract):
    id: int
    name: str
    email: str
    role: Role
    phone: str
    specialization: str
    commission_rate: float = Field(alias="commissionRate")
    active: bool


class EstimateLineRead(Contract):
    id: int
    service_id: int | None = Field(alias="serviceId")
    name: str
    category: WorkLineCategory
    quantity: float
    unit_price: int = Field(alias="unitPrice")
    subtotal: int
    approval_status: ApprovalStatus = Field(alias="approvalStatus")
    employee_id: int | None = Field(alias="employeeId")
    employee_name: str | None = Field(alias="employeeName")
    commission_rate: float = Field(alias="commissionRate")


class EstimateRead(Contract):
    items: list[EstimateLineRead]
    discount_percent: float = Field(alias="discountPercent")
    subtotal: int
    discount_amount: int = Field(alias="discountAmount")
    total: int
    mechanic_pay: int = Field(alias="mechanicPay")


class DamageMarkRead(Contract):
    id: int | None
    part: str
    x: float
    y: float
    severity: str
    description: str


class InspectionRead(Contract):
    odometer: int
    fuel_percent: int = Field(alias="fuelPercent")
    condition_notes: str = Field(alias="conditionNotes")
    documents: list[str]
    damage: list[DamageMarkRead]
    updated_at: datetime = Field(alias="updatedAt")


class PhotoRead(Contract):
    id: int
    file_name: str = Field(alias="fileName")
    content_type: str = Field(alias="contentType")
    size: int
    category: PhotoCategory
    file_url: str = Field(alias="fileUrl")
    created_at: datetime = Field(alias="createdAt")


class ChecklistItemRead(Contract):
    id: int
    label: str
    completed: bool
    completed_by: str | None = Field(alias="completedBy")
    completed_at: datetime | None = Field(alias="completedAt")


class ActivityRead(Contract):
    id: int
    action: str
    description: str
    user_name: str = Field(alias="userName")
    created_at: datetime = Field(alias="createdAt")


class WorkOrderRead(Contract):
    id: int
    number: str
    status: WorkOrderStatus
    client_id: int = Field(alias="clientId")
    client_name: str = Field(alias="clientName")
    client_phone: str | None = Field(alias="clientPhone")
    vehicle_id: int = Field(alias="vehicleId")
    vehicle_make: str = Field(alias="vehicleMake")
    vehicle_model: str = Field(alias="vehicleModel")
    plate: str
    vehicle_class: VehicleClass = Field(alias="vehicleClass")
    bay_id: int | None = Field(alias="bayId")
    bay_name: str | None = Field(alias="bayName")
    employee_id: int | None = Field(alias="employeeId")
    employee_name: str | None = Field(alias="employeeName")
    checklist_completed: int = Field(alias="checklistCompleted")
    checklist_total: int = Field(alias="checklistTotal")
    total: int
    created_at: datetime = Field(alias="createdAt")
    estimated_ready_at: datetime | None = Field(alias="estimatedReadyAt")
    tracking_enabled: bool = Field(alias="trackingEnabled")


class WorkOrderDetail(WorkOrderRead):
    odometer: int | None
    fuel_percent: int | None = Field(alias="fuelPercent")
    inspection: InspectionRead | None
    estimate: EstimateRead
    checklist: list[ChecklistItemRead]
    photos: list[PhotoRead]
    activity: list[ActivityRead]


class RevenuePoint(Contract):
    label: str
    revenue: int


class ServiceMetric(Contract):
    name: str
    revenue: int
    order_count: int = Field(alias="orderCount")


class MechanicMetric(Contract):
    employee_id: int = Field(alias="employeeId")
    name: str
    completed_orders: int = Field(alias="completedOrders")
    labor_revenue: int = Field(alias="laborRevenue")
    estimated_pay: int = Field(alias="estimatedPay")


class DashboardRead(Contract):
    period: Period
    revenue: int
    average_check: int = Field(alias="averageCheck")
    open_orders: int = Field(alias="openOrders")
    waiting_approval: int = Field(alias="waitingApproval")
    bay_utilization_percent: float = Field(alias="bayUtilizationPercent")
    revenue_points: list[RevenuePoint] = Field(alias="revenuePoints")
    top_services: list[ServiceMetric] = Field(alias="topServices")
    mechanic_workload: list[MechanicMetric] = Field(alias="mechanicWorkload")
    recent_activity: list[ActivityRead] = Field(alias="recentActivity")


class PublicTrackingRead(Contract):
    order_number: str = Field(alias="orderNumber")
    status: WorkOrderStatus
    status_label: str = Field(alias="statusLabel")
    customer_first_name: str = Field(alias="customerFirstName")
    vehicle: str
    estimated_ready_at: datetime | None = Field(alias="estimatedReadyAt")
    total: int
    items: list[EstimateLineRead]
    photos: list[PhotoRead]
    updated_at: datetime = Field(alias="updatedAt")


class ApprovalRead(Contract):
    approval_status: ApprovalStatus = Field(alias="approvalStatus")
    total: int


class ClientRead(Contract):
    id: int
    name: str
    phone: str
    email: str | None
    vehicle_count: int = Field(alias="vehicleCount")
    last_visit_at: datetime | None = Field(alias="lastVisitAt")


class VehicleRead(Contract):
    id: int
    make: str
    model: str
    plate: str
    vehicle_class: VehicleClass = Field(alias="vehicleClass")
    odometer: int | None
    last_visit_at: datetime | None = Field(alias="lastVisitAt")


class ServiceHistoryRead(Contract):
    id: int
    order_number: str = Field(alias="orderNumber")
    completed_at: datetime = Field(alias="completedAt")
    vehicle: str
    services: list[str]
    total: int


class ClientDetailRead(Contract):
    client: ClientRead
    vehicles: list[VehicleRead]
    service_history: list[ServiceHistoryRead] = Field(alias="serviceHistory")


class ReminderRead(Contract):
    id: int
    client_name: str = Field(alias="clientName")
    phone: str
    vehicle: str
    reason: str
    due_at: datetime = Field(alias="dueAt")
    message: str
