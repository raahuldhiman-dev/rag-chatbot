from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..core import memory as memory_core
from ..db import User
from ..dependencies import get_current_user, get_db

router = APIRouter(prefix="/memory", tags=["memory"])


class MemoryAdd(BaseModel):
    memory: str = Field(min_length=1, max_length=2000)


class MemoryOut(BaseModel):
    id: int
    memory: str
    created_at: str | None = None


@router.get("", response_model=list[MemoryOut])
def list_my_memories(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return memory_core.list_memories(db, user.id)


@router.post("", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def add_my_memory(
    payload: MemoryAdd,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    memory_id = memory_core.add_memory(db, user.id, payload.memory)
    if memory_id is None:
        raise HTTPException(status_code=400, detail="Memory text is empty")
    row = [
        m
        for m in memory_core.list_memories(db, user.id)
        if m["id"] == memory_id
    ]
    return row[0] if row else MemoryOut(id=memory_id, memory=payload.memory.strip())


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_memory(
    memory_id: int,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    if not memory_core.delete_memory(db, user.id, memory_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear_my_memories(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    memory_core.clear_memories(db, user.id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)