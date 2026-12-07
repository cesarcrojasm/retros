from psycopg2 import Error as PostgresError


def list_machines(cursor):
    cursor.execute("SELECT id, name, created_at FROM retros.machines ORDER BY name")
    return cursor.fetchall()


def create_machine(cursor, name: str):
    try:
        cursor.execute(
            "INSERT INTO retros.machines (name) VALUES (%s) RETURNING id, name, created_at",
            (name,),
        )
    except PostgresError as exc:
        if getattr(exc, "pgcode", None) == "23505":
            raise ValueError("A machine with this name already exists") from exc
        raise
    return cursor.fetchone()


def rename_machine(cursor, machine_id: int, name: str):
    try:
        cursor.execute(
            "UPDATE retros.machines SET name = %s WHERE id = %s RETURNING id, name, created_at",
            (name, machine_id),
        )
    except PostgresError as exc:
        if getattr(exc, "pgcode", None) == "23505":
            raise ValueError("A machine with this name already exists") from exc
        raise
    return cursor.fetchone()


def delete_machine(cursor, machine_id: int) -> bool:
    cursor.execute("DELETE FROM retros.machines WHERE id = %s RETURNING id", (machine_id,))
    return cursor.fetchone() is not None
