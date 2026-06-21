import shutil

from fastapi import Depends, Query, Request, HTTPException, UploadFile
from pydantic import BaseModel
from typing import Annotated

from src.database import async_session_maker
from src.utils.db_manager import DBManager


class PaginationParams(BaseModel):
    page: Annotated[ int | None, Query(1, ge=1)]
    per_page: Annotated[ int | None , Query(3, ge=0, lt=30)]

PaginationDep = Annotated[ PaginationParams, Depends()]


def get_db_manager():
    return DBManager(session_factory= async_session_maker)

async def get_db():
    async with get_db_manager() as db:
        yield db

DBDep = Annotated[DBManager, Depends(get_db)]
