import asyncio
import logging
import random

from celery import Task

from src.database import async_session_maker_null_pull
from src.schemas.booking import BookingStatus
from src.tasks.celery_app import celery_instance
from src.utils.db_manager import DBManager

logger = logging.getLogger(__name__)


class ExternalServiceError(Exception):
    """Имитация сбоя внешнего сервиса подтверждения брони."""


class SetStatusTask(Task):
    """
    on_failure вызывается Celery один раз — когда задача провалилась
    окончательно, то есть все retry (с экспоненциальным backoff) исчерпаны.
    Именно тогда, и только тогда, мы фиксируем статус FAILED в БД.
    """

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        booking_id = args[0] if args else kwargs.get("booking_id")
        logger.error(f"Booking {booking_id}: все попытки провалены, выставляю FAILED")
        asyncio.run(_mark_failed(booking_id, async_session_maker_null_pull))


async def _mark_failed(booking_id: int, session_maker):
    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)
        if booking is None or booking.service_type != BookingStatus.PENDING:
            return
        await db.booking.edit(status=BookingStatus.FAILED, id=booking_id)
        await db.commit()


@celery_instance.task(
    base=SetStatusTask,
    bind=True,
    max_retries=5,
    autoretry_for=(ExternalServiceError,),
    retry_backoff=True,       # экспоненциальная задержка: 1с, 2с, 4с, 8с, 16с...
    retry_backoff_max=600,    # верхний потолок задержки между попытками
    retry_jitter=True,        # случайный разброс, чтобы избежать "стада" одновременных retry
)
def set_status(self, booking_id: int):
    logger.info(f"Booking {booking_id}: попытка {self.request.retries + 1}/{self.max_retries + 1}")
    asyncio.run(_set_status(booking_id, async_session_maker_null_pull))


async def _set_status(booking_id: int, session_maker=async_session_maker_null_pull):
    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)

        if booking.service_type != BookingStatus.PENDING:
            logger.info(f"Booking {booking_id} already processed, skipping")
            return

        if random.random() < 0.15:
            # Статус не трогаем — пусть Celery сделает retry. FAILED будет
            # выставлен в on_failure только после исчерпания всех попыток.
            raise ExternalServiceError(f"Simulated external service failure for booking {booking_id}")

        await db.booking.edit(status=BookingStatus.CONFIRMED, id=booking_id)
        await db.commit()
        logger.info(f"[mock] Notification sent for booking {booking_id}")
