from datetime import datetime, timezone

import app.routes.machines as machine_routes
from app.core.machines import create_machine
from psycopg2 import Error as PostgresError
from tests.fakedb import FakeCursor, fake_db


class FakeUniqueViolation(PostgresError):
    @property
    def pgcode(self):
        return "23505"


def test_get_machines_returns_name_ordered_rows(client, monkeypatch):
    cursor = FakeCursor(responses=[[
        {"id": 1, "name": "Máquina 1", "created_at": datetime.now(timezone.utc)},
    ]])
    monkeypatch.setattr(machine_routes, "get_db", fake_db(cursor))
    response = client.get("/api/machines")
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Máquina 1"
    assert "FROM retros.machines ORDER BY name" in cursor.queries[0][0]


def test_create_machine_returns_201(client, monkeypatch):
    cursor = FakeCursor(responses=[{"id": 2, "name": "Equipo 2", "created_at": datetime.now(timezone.utc)}])
    monkeypatch.setattr(machine_routes, "get_db", fake_db(cursor))
    response = client.post("/api/machines", json={"name": " Equipo 2 "})
    assert response.status_code == 201
    assert response.json()["name"] == "Equipo 2"


def test_create_machine_maps_case_insensitive_unique_conflict():
    duplicate = FakeUniqueViolation("duplicate")
    cursor = FakeCursor(execute_error=duplicate)
    try:
        create_machine(cursor, "máquina 1")
    except ValueError as error:
        assert "already exists" in str(error)
    else:
        raise AssertionError("duplicate names must be rejected")


def test_blank_machine_name_is_rejected(client):
    response = client.post("/api/machines", json={"name": "   "})
    assert response.status_code == 422
