from datetime import date, datetime, timezone
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook
from app.core.storage import StorageError

import app.routes.readings as reading_routes
import app.core.vision_extractor as vision_extractor_module
from app.core.config import Settings
from app.schemas.models import ReadingSaveRequest, ReadingUpdateRequest
from app.core.readings import delete_reading, export_readings_workbook, list_readings, save_reading, update_reading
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
    payload = ReadingSaveRequest(machine_id=1, reading_date=date(2026, 12, 6), real_hours=18049,
                                 image_path="1/00000000-0000-0000-0000-000000000001.jpg", detected_hours=Decimal("18068.0"))
    result = save_reading(cursor, payload, "Komatsu")
    assert result["billed_hours"] == Decimal("18049.0")
    assert result["machine_name"] == "Komatsu"
    assert "would be a decrease" in result["warning"]
    assert cursor.queries[2][1][3] == 18049


def test_save_rejects_image_path_for_other_machine():
    cursor = FakeCursor()
    payload = ReadingSaveRequest(machine_id=1, reading_date=date(2026, 12, 6), real_hours=10,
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
    assert response.json()["billed_hours"] == 40
    assert response.json()["extraction_source"] == "manual"
    assert cursor.queries[3][1][-1] == "manual"


def test_update_preserves_audit_fields_and_sets_billed_equal_to_real():
    cursor = FakeCursor(responses=[
        {"id": 5, "machine_id": 1, "machine_name": "Komatsu", "reading_date": date(2026, 12, 5),
         "real_hours": Decimal("100.0"), "billed_hours": Decimal("100.0"), "detected_hours": Decimal("99.0"),
         "extraction_source": "vision_model"},
        None,
        {"reading_date": date(2026, 12, 4), "real_hours": Decimal("95.0")},
        {"id": 5, "machine_id": 1, "reading_date": date(2026, 12, 5), "real_hours": Decimal("90.0"),
         "billed_hours": Decimal("90.0"), "detected_hours": Decimal("99.0"), "extraction_source": "vision_model"},
    ])
    payload = ReadingUpdateRequest(real_hours=90)
    result = update_reading(cursor, 5, payload)
    assert result["billed_hours"] == Decimal("90.0")
    assert result["detected_hours"] == Decimal("99.0")
    assert result["extraction_source"] == "vision_model"
    assert "would be a decrease" in result["warning"]
    update_sql = cursor.queries[-1][0]
    set_clause = update_sql.split("SET", 1)[1].split("RETURNING", 1)[0]
    assert "image_path" not in set_clause
    assert "detected_hours" not in set_clause
    assert "extraction_source" not in set_clause


def test_update_rejects_collision_without_updating_row():
    cursor = FakeCursor(responses=[
        {"id": 5, "machine_id": 1, "machine_name": "Komatsu", "reading_date": date(2026, 12, 5),
         "real_hours": Decimal("100.0"), "billed_hours": Decimal("100.0"), "detected_hours": None,
         "extraction_source": "manual"},
        {"name": "Komatsu"},
    ])
    payload = ReadingUpdateRequest(machine_id=1, reading_date=date(2026, 12, 5), real_hours=90)
    try:
        update_reading(cursor, 5, payload)
    except ValueError as error:
        assert "already exists" in str(error)
    else:
        raise AssertionError("conflicting readings must not be merged")
    assert len(cursor.queries) == 2


def test_empty_update_is_a_no_op():
    cursor = FakeCursor(responses=[
        {"id": 5, "machine_id": 1, "machine_name": "Komatsu", "reading_date": date(2026, 12, 5),
         "real_hours": Decimal("100.0"), "billed_hours": Decimal("100.0"), "detected_hours": None,
         "extraction_source": "manual"},
    ])
    result = update_reading(cursor, 5, ReadingUpdateRequest())
    assert result["warning"] is None
    assert len(cursor.queries) == 1


def test_machine_change_keeps_original_image_path_unvalidated():
    cursor = FakeCursor(responses=[
        {"id": 5, "machine_id": 1, "machine_name": "Komatsu", "reading_date": date(2026, 12, 5),
         "real_hours": Decimal("100.0"), "billed_hours": Decimal("100.0"), "detected_hours": None,
         "extraction_source": "manual"},
        {"id": 2},
        {"name": "Tractor"},
        None,
        None,
        {"id": 5, "machine_id": 2, "reading_date": date(2026, 12, 5), "real_hours": Decimal("100.0"),
         "billed_hours": Decimal("100.0"), "detected_hours": None, "extraction_source": "manual"},
    ])
    result = update_reading(cursor, 5, ReadingUpdateRequest(machine_id=2))
    assert result["machine_name"] == "Tractor"
    assert "image_path" not in cursor.queries[-1][0]


def test_update_route_returns_404_when_reading_does_not_exist(client, monkeypatch):
    cursor = FakeCursor(responses=[None])
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    response = client.patch("/api/readings/999", json={"real_hours": 10})
    assert response.status_code == 404


def test_create_rejects_fractional_real_hours(client):
    response = client.post("/api/readings", json={
        "machine_id": 1,
        "reading_date": "2026-12-06",
        "real_hours": 18089.5,
        "image_path": "1/00000000-0000-0000-0000-000000000001.jpg",
    })
    assert response.status_code == 422


def test_update_rejects_fractional_real_hours(client):
    response = client.patch("/api/readings/5", json={"real_hours": 18089.5})
    assert response.status_code == 422


def test_update_route_returns_409_for_date_machine_collision(client, monkeypatch):
    cursor = FakeCursor(responses=[
        {"id": 5, "machine_id": 1, "machine_name": "Komatsu", "reading_date": date(2026, 12, 5),
         "real_hours": Decimal("100.0"), "billed_hours": Decimal("100.0"), "detected_hours": None,
         "extraction_source": "manual", "created_at": datetime.now(timezone.utc),
         "updated_at": datetime.now(timezone.utc)},
        {"name": "Komatsu"},
    ])
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    response = client.patch("/api/readings/5", json={"reading_date": "2026-12-06"})
    assert response.status_code == 409


def test_delete_reading_continues_when_storage_delete_fails(monkeypatch):
    import app.core.readings as readings_core
    monkeypatch.setattr(readings_core, "delete_image", lambda _: (_ for _ in ()).throw(StorageError("storage unavailable")))
    cursor = FakeCursor(responses=[{"image_path": "1/00000000-0000-0000-0000-000000000001.jpg"}, {"id": 1}])
    assert delete_reading(cursor, 1) is True
    assert "DELETE FROM retros.readings" in cursor.queries[-1][0]


def test_delete_route_removes_storage_photo_and_returns_204(client, monkeypatch):
    import app.core.readings as readings_core
    cursor = FakeCursor(responses=[{"image_path": "1/00000000-0000-0000-0000-000000000001.jpg"}, {"id": 1}])
    deleted_paths = []
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    monkeypatch.setattr(readings_core, "delete_image", lambda path: deleted_paths.append(path))
    response = client.delete("/api/readings/1")
    assert response.status_code == 204
    assert deleted_paths == ["1/00000000-0000-0000-0000-000000000001.jpg"]


def test_storage_delete_uses_supabase_remove_endpoint(monkeypatch):
    import app.core.storage as storage_module
    from app.core.config import Settings

    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(storage_module, "get_settings", lambda: Settings(
        supabase_url="https://project.supabase.co",
        supabase_service_role_key="server-secret",
        supabase_storage_bucket="horometer-photos",
    ))
    monkeypatch.setattr(storage_module.httpx, "request", fake_request)
    storage_module.delete_image("3/00000000-0000-0000-0000-000000000001.jpg")
    method, url, kwargs = calls[0]
    assert method == "DELETE"
    assert url == "https://project.supabase.co/storage/v1/object/horometer-photos"
    assert kwargs["json"] == {"prefixes": ["3/00000000-0000-0000-0000-000000000001.jpg"]}
    assert kwargs["headers"]["Authorization"] == "Bearer server-secret"


def test_export_workbook_includes_all_fields_in_spanish_order():
    created = datetime(2026, 12, 5, 14, 30, tzinfo=timezone.utc)
    cursor = FakeCursor(responses=[[
        {"machine_name": "Komatsu", "reading_date": date(2026, 12, 5), "real_hours": Decimal("100.0"),
         "billed_hours": Decimal("100.0"), "detected_hours": Decimal("99.0"), "extraction_source": "vision_model",
         "created_at": created, "updated_at": created},
    ]])
    workbook_bytes = export_readings_workbook(cursor)
    sheet = load_workbook(BytesIO(workbook_bytes), data_only=True).active
    assert [cell.value for cell in sheet[1]] == [
        "Máquina", "Fecha", "Horas reales", "Horas facturables", "Horas detectadas", "Origen", "Creado", "Actualizado",
    ]
    assert sheet[2][0].value == "Komatsu"
    assert sheet[2][1].value.date() == date(2026, 12, 5)
    assert sheet[2][5].value == "Modelo de visión"
    assert sheet[2][6].value == datetime(2026, 12, 5, 14, 30)
    assert "WHERE" not in cursor.queries[0][0]


def test_export_route_returns_authenticated_xlsx_attachment(client, monkeypatch):
    cursor = FakeCursor(responses=[[]])
    monkeypatch.setattr(reading_routes, "get_db", fake_db(cursor))
    response = client.get("/api/readings/export")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert 'filename="retros-historial.xlsx"' in response.headers["content-disposition"]
    assert response.content[:2] == b"PK"


def test_export_requires_bearer_authentication(client, monkeypatch):
    import app.core.security as security_module
    monkeypatch.setattr(security_module, "get_settings", lambda: Settings(disable_auth=False, session_secret="test-secret"))
    response = client.get("/api/readings/export")
    assert response.status_code == 401
