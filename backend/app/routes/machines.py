from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from fastapi.security import HTTPBearer

from app.core.machines import create_machine, delete_machine, list_machines, rename_machine
from app.core.security import require_auth
from app.db.database import get_db
from app.schemas.models import MachineCreate, MachineResponse

router = APIRouter(prefix="/api/machines", tags=["machines"])
bearer = HTTPBearer(auto_error=False)


def authenticated(authorization=Depends(bearer)):
    require_auth(authorization)


@router.get("", response_model=list[MachineResponse], dependencies=[Depends(authenticated)])
def get_machines():
    with get_db() as cursor:
        return list_machines(cursor)


@router.post("", response_model=MachineResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(authenticated)])
def post_machine(payload: MachineCreate):
    try:
        with get_db() as cursor:
            return create_machine(cursor, payload.name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{machine_id}", response_model=MachineResponse, dependencies=[Depends(authenticated)])
def patch_machine(machine_id: int, payload: MachineCreate):
    try:
        with get_db() as cursor:
            machine = rename_machine(cursor, machine_id, payload.name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if machine is None:
        raise HTTPException(status_code=404, detail="Machine not found")
    return machine


@router.delete("/{machine_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(authenticated)])
def remove_machine(machine_id: int):
    with get_db() as cursor:
        deleted = delete_machine(cursor, machine_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Machine not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
