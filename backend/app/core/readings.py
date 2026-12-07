from datetime import date
from decimal import Decimal

from app.core.storage import validate_image_path


def machine_exists(cursor, machine_id: int) -> bool:
    cursor.execute("SELECT id FROM retros.machines WHERE id = %s", (machine_id,))
    return cursor.fetchone() is not None


def list_readings(cursor, machine_id, from_date, to_date, page, page_size):
    filters = []
    values = []
    if machine_id is not None:
        filters.append("r.machine_id = %s")
        values.append(machine_id)
    if from_date is not None:
        filters.append("r.reading_date >= %s")
        values.append(from_date)
    if to_date is not None:
        filters.append("r.reading_date <= %s")
        values.append(to_date)
    where = " WHERE " + " AND ".join(filters) if filters else ""

    cursor.execute(f"SELECT COUNT(*) AS total FROM retros.readings r{where}", tuple(values))
    total = cursor.fetchone()["total"]
    cursor.execute(
        "SELECT r.id, r.machine_id, m.name AS machine_name, r.reading_date, "
        "r.real_hours, r.billed_hours, r.detected_hours, r.extraction_source, "
        "r.created_at, r.updated_at "
        f"FROM retros.readings r JOIN retros.machines m ON m.id = r.machine_id{where} "
        "ORDER BY r.reading_date DESC, r.id DESC LIMIT %s OFFSET %s",
        tuple(values + [page_size, (page - 1) * page_size]),
    )
    return cursor.fetchall(), total


def find_reading_image(cursor, reading_id: int):
    cursor.execute("SELECT image_path FROM retros.readings WHERE id = %s", (reading_id,))
    return cursor.fetchone()


def save_reading(cursor, payload, machine_name: str):
    machine_id = payload.machine_id
    validate_image_path(machine_id, payload.image_path)

    cursor.execute(
        "SELECT reading_date, real_hours FROM retros.readings "
        "WHERE machine_id = %s AND reading_date < %s "
        "ORDER BY reading_date DESC LIMIT 1",
        (machine_id, payload.reading_date),
    )
    previous = cursor.fetchone()
    cursor.execute(
        "SELECT id FROM retros.readings WHERE machine_id = %s AND reading_date = %s",
        (machine_id, payload.reading_date),
    )
    existed = cursor.fetchone() is not None

    billed_hours = payload.real_hours
    source = "vision_model" if payload.detected_hours is not None else "manual"
    cursor.execute(
        "INSERT INTO retros.readings (machine_id, reading_date, real_hours, billed_hours, image_path, detected_hours, extraction_source) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (machine_id, reading_date) DO UPDATE SET "
        "real_hours = EXCLUDED.real_hours, billed_hours = EXCLUDED.billed_hours, "
        "image_path = EXCLUDED.image_path, detected_hours = EXCLUDED.detected_hours, "
        "extraction_source = EXCLUDED.extraction_source, updated_at = now() "
        "RETURNING id, machine_id, reading_date, real_hours, billed_hours, detected_hours, "
        "extraction_source, created_at, updated_at",
        (machine_id, payload.reading_date, payload.real_hours, billed_hours,
         payload.image_path, payload.detected_hours, source),
    )
    row = cursor.fetchone()

    warning = None
    if previous and payload.real_hours < Decimal(str(previous["real_hours"])):
        warning = (
            f"This machine's last reading was {previous['real_hours']}h on "
            f"{previous['reading_date'].isoformat()}; {payload.real_hours}h would be a decrease."
        )
    row["machine_name"] = machine_name
    row["warning"] = warning
    row["was_created"] = not existed
    return row
