from datetime import date
from decimal import Decimal
from io import BytesIO
import logging

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from psycopg2 import Error as PostgresError

from app.core.storage import StorageError, delete_image, validate_image_path

logger = logging.getLogger(__name__)


class ReadingConflictError(ValueError):
    pass


class MachineNotFoundError(ValueError):
    pass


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
            f"This machine's last reading was {previous['real_hours']} on "
            f"{previous['reading_date'].isoformat()}; {payload.real_hours} would be a decrease."
        )
    row["machine_name"] = machine_name
    row["warning"] = warning
    row["was_created"] = not existed
    return row


def update_reading(cursor, reading_id: int, payload):
    cursor.execute(
        "SELECT r.id, r.machine_id, m.name AS machine_name, r.reading_date, "
        "r.real_hours, r.billed_hours, r.detected_hours, r.extraction_source, "
        "r.created_at, r.updated_at "
        "FROM retros.readings r JOIN retros.machines m ON m.id = r.machine_id "
        "WHERE r.id = %s FOR UPDATE OF r",
        (reading_id,),
    )
    current = cursor.fetchone()
    if current is None:
        return None

    machine_id = payload.machine_id if payload.machine_id is not None else current["machine_id"]
    reading_date = payload.reading_date if payload.reading_date is not None else current["reading_date"]
    real_hours = payload.real_hours if payload.real_hours is not None else int(current["real_hours"])

    if (
        machine_id == current["machine_id"]
        and reading_date == current["reading_date"]
        and real_hours == int(current["real_hours"])
    ):
        current["warning"] = None
        return current

    if machine_id != current["machine_id"]:
        if not machine_exists(cursor, machine_id):
            raise MachineNotFoundError("Machine not found")
        cursor.execute("SELECT name FROM retros.machines WHERE id = %s", (machine_id,))
        machine = cursor.fetchone()
        if machine is None:
            raise MachineNotFoundError("Machine not found")
        machine_name = machine["name"]
    else:
        machine_name = current["machine_name"]

    cursor.execute(
        "SELECT m.name FROM retros.readings r "
        "JOIN retros.machines m ON m.id = r.machine_id "
        "WHERE r.machine_id = %s AND r.reading_date = %s AND r.id <> %s LIMIT 1",
        (machine_id, reading_date, reading_id),
    )
    collision = cursor.fetchone()
    if collision is not None:
        raise ReadingConflictError(
            f"A reading already exists for {collision['name']} on {reading_date.isoformat()}"
        )

    cursor.execute(
        "SELECT reading_date, real_hours FROM retros.readings "
        "WHERE machine_id = %s AND reading_date < %s AND id <> %s "
        "ORDER BY reading_date DESC, id DESC LIMIT 1",
        (machine_id, reading_date, reading_id),
    )
    previous = cursor.fetchone()
    warning = None
    if previous and real_hours < int(previous["real_hours"]):
        warning = (
            f"This machine's last reading was {previous['real_hours']} on "
            f"{previous['reading_date'].isoformat()}; {real_hours} would be a decrease."
        )

    try:
        cursor.execute(
            "UPDATE retros.readings SET machine_id = %s, reading_date = %s, "
            "real_hours = %s, billed_hours = %s, updated_at = now() "
            "WHERE id = %s RETURNING id, machine_id, reading_date, real_hours, "
            "billed_hours, detected_hours, extraction_source, created_at, updated_at",
            (machine_id, reading_date, real_hours, real_hours, reading_id),
        )
    except PostgresError as exc:
        if getattr(exc, "pgcode", None) == "23505":
            raise ReadingConflictError(
                f"A reading already exists for {machine_name} on {reading_date.isoformat()}"
            ) from exc
        raise
    row = cursor.fetchone()
    if row is None:
        return None
    row["machine_name"] = machine_name
    row["warning"] = warning
    return row


def delete_reading(cursor, reading_id: int) -> bool:
    cursor.execute("SELECT image_path FROM retros.readings WHERE id = %s", (reading_id,))
    record = cursor.fetchone()
    if record is None:
        return False

    try:
        delete_image(record["image_path"])
    except StorageError:
        logger.exception("Could not delete Storage image for reading id=%s", reading_id)

    cursor.execute("DELETE FROM retros.readings WHERE id = %s RETURNING id", (reading_id,))
    return cursor.fetchone() is not None


def export_readings_workbook(cursor) -> bytes:
    cursor.execute(
        "SELECT m.name AS machine_name, r.reading_date, r.real_hours, r.billed_hours, "
        "r.detected_hours, r.extraction_source, r.created_at, r.updated_at "
        "FROM retros.readings r JOIN retros.machines m ON m.id = r.machine_id "
        "ORDER BY r.reading_date DESC, r.id DESC"
    )
    rows = cursor.fetchall()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Historial"
    headers = [
        "Máquina", "Fecha", "Horas reales", "Horas facturables",
        "Horas detectadas", "Origen", "Creado", "Actualizado",
    ]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(fill_type="solid", fgColor="174E47")
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:H{len(rows) + 1}"

    source_labels = {"vision_model": "Modelo de visión", "manual": "Manual"}
    for row in rows:
        created_at = row["created_at"]
        updated_at = row["updated_at"]
        sheet.append([
            row["machine_name"],
            row["reading_date"],
            int(row["real_hours"]),
            int(row["billed_hours"]),
            float(row["detected_hours"]) if row["detected_hours"] is not None else None,
            source_labels.get(row["extraction_source"], row["extraction_source"]),
            created_at.replace(tzinfo=None) if created_at and created_at.tzinfo else created_at,
            updated_at.replace(tzinfo=None) if updated_at and updated_at.tzinfo else updated_at,
        ])

    for row in sheet.iter_rows(min_row=2):
        row[1].number_format = "yyyy-mm-dd"
        row[2].number_format = "0"
        row[3].number_format = "0"
        row[4].number_format = "0.0"
        row[6].number_format = "yyyy-mm-dd hh:mm:ss"
        row[7].number_format = "yyyy-mm-dd hh:mm:ss"
    for column, width in {"A": 24, "B": 14, "C": 16, "D": 21, "E": 19, "F": 20, "G": 22, "H": 22}.items():
        sheet.column_dimensions[column].width = width

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()
