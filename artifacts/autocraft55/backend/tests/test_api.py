from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.security import DEMO_PASSWORD
from app.routes.public import DEMO_TRACKER_TOKEN


def _login(client, role: str = "advisor") -> dict:
    response = client.post(
        "/api/autocraft55/auth/login",
        json={"role": role, "password": DEMO_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return response.json()["user"]


def test_public_landing_and_booking_are_persisted(api_client):
    client = api_client
    landing = client.get("/api/autocraft55/public/landing")
    assert landing.status_code == 200
    assert landing.json()["city"] == "Омск"
    assert len(landing.json()["services"]) >= 6

    service_id = landing.json()["services"][0]["id"]
    response = client.post(
        "/api/autocraft55/public/appointments",
        json={
            "name": "Демо-заявитель",
            "phone": "+7 000 000 90 01",
            "vehicleMake": "Demo",
            "vehicleModel": "Car",
            "vehicleClass": "sedan",
            "serviceId": service_id,
            "desiredAt": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            "comment": "Проверка записи",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "new"


def test_role_scope_and_staff_only_pages(api_client):
    client = api_client
    assert client.get("/api/autocraft55/work-orders").status_code == 401
    demo_roles = client.get("/api/autocraft55/auth/demo-info").json()["roles"]
    assert len({role["role"] for role in demo_roles}) == len(demo_roles)

    manager = _login(client, "advisor")
    orders = client.get("/api/autocraft55/work-orders").json()
    assert len(orders) == 10
    assert len(client.get("/api/autocraft55/clients").json()) == 12
    assert all(employee["commissionRate"] == 0 for employee in client.get("/api/autocraft55/team").json())

    client.post(
        "/api/autocraft55/auth/logout",
    )
    _login(client, "admin")
    assert any(employee["commissionRate"] > 0 for employee in client.get("/api/autocraft55/team").json())
    client.post("/api/autocraft55/auth/logout")

    detailer = _login(client, "detailer")
    visible = client.get("/api/autocraft55/work-orders")
    assert visible.status_code == 200
    assert visible.json()
    assert all(order["employeeId"] == detailer["id"] for order in visible.json())
    assert all(order["clientPhone"] is None for order in visible.json())
    assert all(order["total"] == 0 for order in visible.json())
    detail = client.get(f"/api/autocraft55/work-orders/{visible.json()[0]['id']}").json()
    assert detail["total"] == 0
    assert detail["estimate"]["total"] == 0
    assert all(line["unitPrice"] == 0 and line["commissionRate"] == 0 for line in detail["estimate"]["items"])
    assert client.get(f"/api/autocraft55/work-orders/{visible.json()[0]['id']}/intake.pdf").status_code == 403
    dashboard = client.get("/api/autocraft55/dashboard?period=month").json()
    assert dashboard["revenue"] == 0
    assert dashboard["revenuePoints"] == []
    assert dashboard["topServices"] == []
    assert client.get("/api/autocraft55/clients").status_code == 403


def test_order_lifecycle_bay_history_and_detailer_gate(api_client):
    client = api_client
    _login(client, "admin")
    orders = client.get("/api/autocraft55/work-orders").json()
    order = next(item for item in orders if item["number"].endswith("-0001"))
    free_bay = next(bay for bay in client.get("/api/autocraft55/bays").json() if bay["currentOrderId"] is None)

    assigned = client.patch(
        f"/api/autocraft55/work-orders/{order['id']}",
        json={"status": "intake", "bayId": free_bay["id"]},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["bayId"] == free_bay["id"]

    other_order = next(item for item in orders if item["id"] != order["id"])
    conflict = client.patch(
        f"/api/autocraft55/work-orders/{other_order['id']}",
        json={"bayId": free_bay["id"]},
    )
    assert conflict.status_code == 409

    progressing = client.patch(
        f"/api/autocraft55/work-orders/{order['id']}",
        json={"status": "in_progress"},
    )
    assert progressing.status_code == 200, progressing.text

    client.post("/api/autocraft55/auth/logout")
    _login(client, "detailer")
    blocked = client.patch(
        f"/api/autocraft55/work-orders/{order['id']}",
        json={"status": "quality_control"},
    )
    assert blocked.status_code == 409

    checklist = client.get(f"/api/autocraft55/work-orders/{order['id']}/checklist").json()
    for item in checklist:
        response = client.patch(
            f"/api/autocraft55/work-orders/{order['id']}/checklist/{item['id']}",
            json={"completed": True},
        )
        assert response.status_code == 200, response.text

    quality_control = client.patch(
        f"/api/autocraft55/work-orders/{order['id']}",
        json={"status": "quality_control"},
    )
    assert quality_control.status_code == 200, quality_control.text
    detail = client.get(f"/api/autocraft55/work-orders/{order['id']}").json()
    actions = {activity["action"] for activity in detail["activity"]}
    assert {"bay_changed", "status_changed"}.issubset(actions)


def test_private_tracker_approval_and_pdf(api_client):
    client = api_client
    _login(client, "advisor")
    orders = client.get("/api/autocraft55/work-orders").json()
    order = next(item for item in orders if item["number"].endswith("-0006"))

    link = client.post(f"/api/autocraft55/work-orders/{order['id']}/tracking-link")
    assert link.status_code == 200, link.text
    token = link.json()["token"]
    assert len(token) >= 32
    assert link.json()["qrImageUrl"].startswith("data:image/png;base64,")

    tracked = client.get(f"/api/autocraft55/public/track/{token}")
    assert tracked.status_code == 200, tracked.text
    assert "clientPhone" not in tracked.json()
    pending = next(item for item in tracked.json()["items"] if item["approvalStatus"] == "pending")
    previous_total = tracked.json()["total"]

    approved = client.post(
        f"/api/autocraft55/public/track/{token}/approvals/{pending['id']}",
        json={"approved": True},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["approvalStatus"] == "approved"
    assert approved.json()["total"] > previous_total

    pdf = client.get(f"/api/autocraft55/work-orders/{order['id']}/intake.pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert b"/FontFile2" in pdf.content
    assert b"/ToUnicode" in pdf.content

    saved_inspection = client.put(
        f"/api/autocraft55/work-orders/{order['id']}/inspection",
        json={
            "odometer": 60000,
            "fuelPercent": 64,
            "conditionNotes": "Осмотр выполнен при хорошем освещении.",
            "documents": [],
            "damage": [
                {
                    "part": "Капот",
                    "x": 50,
                    "y": 28,
                    "severity": "medium",
                    "description": "Царапина у переднего края.",
                }
            ],
        },
    )
    assert saved_inspection.status_code == 200, saved_inspection.text
    assert saved_inspection.json()["damage"] == [
        {
            "id": saved_inspection.json()["damage"][0]["id"],
            "part": "Капот",
            "x": 50,
            "y": 28,
            "severity": "medium",
            "description": "Царапина у переднего края.",
        }
    ]
    updated_pdf = client.get(
        f"/api/autocraft55/work-orders/{order['id']}/repair-order.pdf"
    )
    assert updated_pdf.status_code == 200
    assert b"/FontFile2" in updated_pdf.content
    assert b"/ToUnicode" in updated_pdf.content

    rotated = client.post(f"/api/autocraft55/work-orders/{order['id']}/tracking-link").json()
    assert client.get(f"/api/autocraft55/public/track/{token}").status_code == 404
    assert client.get(f"/api/autocraft55/public/track/{rotated['token']}").status_code == 200


def test_demo_tracker_opens_a_seeded_active_order_and_photo(api_client, monkeypatch):
    monkeypatch.setenv("AUTOCRAFT_DEMO_ENABLED", "true")
    response = api_client.get(
        f"/api/autocraft55/public/track/{DEMO_TRACKER_TOKEN}"
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["orderNumber"].endswith("-0005")
    assert payload["status"] == "in_progress"
    assert "clientPhone" not in payload
    assert payload["photos"]

    photo = payload["photos"][0]
    public_photo = api_client.get(photo["fileUrl"])
    assert public_photo.status_code == 200
    assert public_photo.content.startswith(b"RIFF") and public_photo.content[8:12] == b"WEBP"

    monkeypatch.setenv("AUTOCRAFT_DEMO_ENABLED", "false")
    disabled = api_client.get(
        f"/api/autocraft55/public/track/{DEMO_TRACKER_TOKEN}"
    )
    assert disabled.status_code == 404


def test_photo_upload_checks_size_mime_and_tracker_access(api_client):
    client = api_client
    _login(client, "advisor")
    order = client.get("/api/autocraft55/work-orders").json()[0]
    valid_jpeg = b"\xff\xd8\xff" + b"demo-photo"
    uploaded = client.post(
        f"/api/autocraft55/work-orders/{order['id']}/photos",
        data={"category": "before"},
        files={"file": ("capture.jpg", valid_jpeg, "image/jpeg")},
    )
    assert uploaded.status_code == 201, uploaded.text
    photo = uploaded.json()
    assert photo["contentType"] == "image/jpeg"

    internal = client.get(photo["fileUrl"])
    assert internal.status_code == 200
    assert internal.content == valid_jpeg

    invalid = client.post(
        f"/api/autocraft55/work-orders/{order['id']}/photos",
        data={"category": "before"},
        files={"file": ("capture.txt", b"not an image", "text/plain")},
    )
    assert invalid.status_code == 400

    oversized = client.post(
        f"/api/autocraft55/work-orders/{order['id']}/photos",
        data={"category": "before"},
        files={"file": ("large.jpg", valid_jpeg + b"x" * (10 * 1024 * 1024), "image/jpeg")},
    )
    assert oversized.status_code == 400

    tracker = client.post(f"/api/autocraft55/work-orders/{order['id']}/tracking-link").json()
    public_photo = client.get(
        f"/api/autocraft55/public/track/{tracker['token']}/photos/{photo['id']}"
    )
    assert public_photo.status_code == 200
    assert public_photo.content == valid_jpeg
