import logging

from pydantic import BaseModel
from sqlalchemy import insert, select, delete, update
from sqlalchemy.exc import IntegrityError

from src.exceptions import ObjectAlreadyExistsException, ObjectNotFoundException


def _is_unique_violation(ex: IntegrityError) -> bool:
    """
    Определяет, является ли IntegrityError нарушением UNIQUE-ограничения,
    независимо от драйвера БД (asyncpg/Postgres в проде, aiosqlite в тестах).
    """
    cause = getattr(ex.orig, "__cause__", None)
    if type(cause).__name__ == "UniqueViolationError":
        return True
    return "unique" in str(ex.orig).lower()


class BaseRepository:
    model = None
    schema = None

    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def add(self, data:BaseModel):
        try:
            query = insert(self.model).values(**data.model_dump()).returning(self.model)

            result = await self.session_factory.execute(query)
            result = result.scalars().one_or_none()

            return self.schema.model_validate(result)
        except IntegrityError as ex:
            if _is_unique_violation(ex):
                raise ObjectAlreadyExistsException from ex
            else:
                logging.exception(
                    f"Незнакомая ошибка: не удалось добавить данные в БД, входные данные={data}"
                )
                raise ex

    async def get_one_or_none(self, **filter_by):
        query = select(self.model).filter_by(**filter_by)
        result = await self.session_factory.execute(query)
        model = result.scalars().one_or_none()
        if model is None:
            return None
        return self.schema.model_validate(model)

    async def get_all(self):
        query = select(self.model)
        result = await self.session_factory.execute(query)
        model = [self.schema.model_validate(res) for res in result.scalars().all()]
        if not model:
            raise ObjectNotFoundException
        return model

    async def delete(self, *filter, **filter_by):
        query = delete(self.model).filter(*filter).filter_by(**filter_by)
        await self.session_factory.execute(query)

    async def edit(self, status:str, **filter_by):
        query = (update(self.model)
                 .filter_by(**filter_by)
                 .values({"service_type": status})
                 .returning(self.model))

        await self.session_factory.execute(query)
