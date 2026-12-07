from datetime import date, datetime, timezone
from decimal import Decimal

import app.routes.readings as reading_routes
import app.core.vision_extractor as vision_extractor_module
from app.core.config import Settings
from app.schemas.models import ReadingSaveRequest
from app.core.readings import list_readings, save_reading
from app.core.vision_extractor import extract_hours
from tests.fakedb import FakeCursor, fake_db


def test_readings_are_paginated_and_filtered(client, monkeypatch):
    cursor = FakeCursor(responses=[
        {"total": 1},
        [{"id": 5, "machine_id": 2, "machine_name": "Excavadora", "reading_date": date(2026, 12, 5),
          "real_hours": Decimal("18089.0"), "billed_hours": Decimal("18089.0"), "detected_hours": Decimal("18089.0"),
          "extraction_source": "vision_model", "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)}],
    ])
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    response = client.get("/api/readings?machine_id=2&from=2026-12-05&to=2026-12-05&page=1&page_size=10")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["machine_name"] == "Excavadora"
    assert "FROM retros.readings r" in cursor.queries[0][0]
    assert "r.machine_id = %s" in cursor.queries[0][0]


def test_date_range_must_be_ordered(client):
    response = client.get("/api/readings?from=2026-12-06&to=2026-12-05")
    assert response.status_code == 422


def test_upload_rejects_non_image_content_type(client, monkeypatch):
    cursor = FakeCursor(responses=[{"id": 1}])
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    response = client.post("/api/readings/upload-url", json={"machine_id": 1, "content_type": "application/pdf"})
    assert response.status_code == 415


def test_extract_rejects_path_outside_machine(client):
    response = client.post("/api/readings/extract", json={"machine_id": 1, "image_path": "2/00000000-0000-0000-0000-000000000000.jpg"})
    assert response.status_code == 422


def test_vision_extraction_falls_back_without_provider_key(monkeypatch):
    monkeypatch.setattr(vision_extractor_module, "get_settings", lambda: Settings(gemini_api_key=""))
    detected, note = extract_hours(b"sample photo", "image/jpeg")
    assert detected is None
    assert "GEMINI_API_KEY is not configured" in note


def test_save_uses_real_value_for_billed_hours_and_warns_on_decrease():
    cursor = FakeCursor(responses=[
        {"reading_date": date(2026, 12, 5), "real_hours": Decimal("18128.0")},
        None,
        {"id": 10, "machine_id": 1, "reading_date": date(2026, 12, 6), "real_hours": Decimal("18049.0"),
         "billed_hours": Decimal("18049.0"), "detected_hours": Decimal("18068.0"), "extraction_source": "vision_model",
         "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)},
    ])
    payload = ReadingSaveRequest(machine_id=1, reading_date=date(2026, 12, 6), real_hours=Decimal("18049.0"),
                                 image_path="1/00000000-0000-0000-0000-000000000001.jpg", detected_hours=Decimal("18068.0"))
    result = save_reading(cursor, payload, "Komatsu")
    assert result["billed_hours"] == Decimal("18049.0")
    assert result["machine_name"] == "Komatsu"
    assert "would be a decrease" in result["warning"]
    assert cursor.queries[2][1][3] == Decimal("18049.0")


def test_save_rejects_image_path_for_other_machine():
    cursor = FakeCursor()
    payload = ReadingSaveRequest(machine_id=1, reading_date=date(2026, 12, 6), real_hours=Decimal("10.0"),
                                 image_path="2/00000000-0000-0000-0000-000000000001.jpg")
    try:
        save_reading(cursor, payload, "Komatsu")
    except ValueError as error:
        assert "Invalid image path" in str(error)
    else:
        raise AssertionError("an image belonging to another machine must be rejected")
    assert cursor.queries == []


def test_reading_upsert_returns_200_for_existing_date(client, monkeypatch):
    cursor = FakeCursor(responses=[
        {"name": "Komatsu"},
        None,
        {"id": 10},
        {"id": 10, "machine_id": 1, "reading_date": date(2026, 12, 6), "real_hours": Decimal("40.0"),
         "billed_hours": Decimal("40.0"), "detected_hours": None, "extraction_source": "manual",
         "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc)},
    ])
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    response = client.post("/api/readings", json={
        "machine_id": 1,
        "reading_date": "2026-12-06",
        "real_hours": 40,
        "image_path": "1/00000000-0000-0000-0000-000000000001.jpg",
        "detected_hours": None,
    })
    assert response.status_code == 200
    assert response.json()["billed_hours"] == "40.0"
    assert response.json()["extraction_source"] == "manual"
    assert cursor.queries[3][1][-1] == "manual"
