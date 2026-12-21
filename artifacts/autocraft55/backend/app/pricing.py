from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Employee, EstimateLine, WorkOrder


def line_subtotal(line: EstimateLine) -> int:
    value = Decimal(str(line.quantity)) * Decimal(line.unit_price)
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def eligible_line(line: EstimateLine) -> bool:
    return line.approval_status in {"not_required", "approved"}


def estimate_payload(db: Session, order: WorkOrder) -> dict:
    lines = db.scalars(
        select(EstimateLine).where(EstimateLine.order_id == order.id).order_by(EstimateLine.id)
    ).all()
    employee_ids = {line.employee_id for line in lines if line.employee_id is not None}
    employees = {
        employee.id: employee
        for employee in db.scalars(select(Employee).where(Employee.id.in_(employee_ids))).all()
    } if employee_ids else {}

    serialized = []
    subtotal = 0
    mechanic_pay = 0
    for line in lines:
        amount = line_subtotal(line)
        employee = employees.get(line.employee_id)
        if eligible_line(line):
            subtotal += amount
            if line.category == "service":
                mechanic_pay += int(
                    (Decimal(amount) * Decimal(str(line.commission_rate)) / Decimal(100))
                    .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                )
        serialized.append(
            {
                "id": line.id,
                "serviceId": line.service_id,
                "name": line.name,
                "category": line.category,
                "quantity": line.quantity,
                "unitPrice": line.unit_price,
                "subtotal": amount,
                "approvalStatus": line.approval_status,
                "employeeId": line.employee_id,
                "employeeName": employee.name if employee else None,
                "commissionRate": line.commission_rate,
            }
        )

    discount = int(
        (Decimal(subtotal) * Decimal(str(order.discount_percent)) / Decimal(100))
        .quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )
    return {
        "items": serialized,
        "discountPercent": order.discount_percent,
        "subtotal": subtotal,
        "discountAmount": discount,
        "total": max(0, subtotal - discount),
        "mechanicPay": mechanic_pay,
    }


def order_total(db: Session, order: WorkOrder) -> int:
    return estimate_payload(db, order)["total"]
