from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.security import HTTPBearer
from fastapi.responses import StreamingResponse
from io import BytesIO

from app.core.readings import (
    MachineNotFoundError,
    ReadingConflictError,
    delete_reading,
    export_readings_workbook,
    find_reading_image,
    list_readings,
    machine_exists,
    save_reading,
    update_reading,
)
from app.core.security import require_auth
from app.core.storage import StorageError, create_read_url, create_upload_url, download_image, validate_image_path
from app.core.vision_extractor import extract_hours
from app.db.database import get_db
from app.schemas.models import (
    ExtractRequest,
    ExtractResponse,
    ImageUrlResponse,
    ReadingPage,
    ReadingSaveRequest,
    ReadingSaveResponse,
    ReadingUpdateRequest,
    UploadUrlRequest,
    UploadUrlResponse,
)

router = APIRouter(prefix="/api/readings", tags=["readings"])
bearer = HTTPBearer(auto_error=False)


def authenticated(credentials=Depends(bearer)):
    require_auth(credentials)


@router.get("", response_model=ReadingPage, dependencies=[Depends(authenticated)])
def get_readings(
    machine_id: int | None = Query(default=None, gt=0),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="'from' must be on or before 'to'")
    with get_db() as cursor:
        items, total = list_readings(cursor, machine_id, from_date, to_date, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/upload-url", response_model=UploadUrlResponse, dependencies=[Depends(authenticated)])
def get_upload_url(payload: UploadUrlRequest):
    with get_db() as cursor:
        if not machine_exists(cursor, payload.machine_id):
            raise HTTPException(status_code=404, detail="Machine not found")
    try:
        return create_upload_url(payload.machine_id, payload.content_type)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/extract", response_model=ExtractResponse, dependencies=[Depends(authenticated)])
def post_extract(payload: ExtractRequest):
    try:
        validate_image_path(payload.machine_id, payload.image_path)
        image_bytes, media_type = download_image(payload.machine_id, payload.image_path)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid image path") from exc
    except StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    detected_hours, note = extract_hours(image_bytes, media_type)
    return {"image_path": payload.image_path, "detected_hours": detected_hours, "confidence_note": note}


@router.post("", response_model=ReadingSaveResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(authenticated)])
def post_reading(payload: ReadingSaveRequest, response: Response):
    with get_db() as cursor:
        cursor.execute("SELECT name FROM retros.machines WHERE id = %s", (payload.machine_id,))
        machine = cursor.fetchone()
        if not machine:
            raise HTTPException(status_code=404, detail="Machine not found")
        try:
            row = save_reading(cursor, payload, machine["name"])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not row.pop("was_created"):
        response.status_code = status.HTTP_200_OK
    return row


@router.patch("/{reading_id}", response_model=ReadingSaveResponse, dependencies=[Depends(authenticated)])
def patch_reading(reading_id: int, payload: ReadingUpdateRequest):
    with get_db() as cursor:
        try:
            reading = update_reading(cursor, reading_id, payload)
        except MachineNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ReadingConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    if reading is None:
        raise HTTPException(status_code=404, detail="Reading not found")
    return reading


@router.delete("/{reading_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(authenticated)])
def remove_reading(reading_id: int):
    with get_db() as cursor:
        deleted = delete_reading(cursor, reading_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Reading not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/export", dependencies=[Depends(authenticated)])
def export_history():
    with get_db() as cursor:
        workbook = export_readings_workbook(cursor)
    return StreamingResponse(
        BytesIO(workbook),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="retros-historial.xlsx"'},
    )


@router.get("/{reading_id}/image-url", response_model=ImageUrlResponse, dependencies=[Depends(authenticated)])
def get_reading_image_url(reading_id: int):
    with get_db() as cursor:
        record = find_reading_image(cursor, reading_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Reading not found")
    try:
        return create_read_url(record["image_path"])
    except StorageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
