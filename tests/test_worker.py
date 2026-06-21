from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.schemas.booking import BookingStatus, BookingInDB
from src.tasks.tasks import _set_status, _mark_failed, ExternalServiceError
from src.utils.db_manager import DBManager


@pytest.fixture
async def session_maker(test_engine):
    return async_sessionmaker(bind=test_engine, expire_on_commit=False)


async def _create_pending_booking(session_maker, name="Тест воркера") -> int:
    async with DBManager(session_maker) as db:
        booking = await db.booking.add(
            BookingInDB(
                name=name,
                booking_date_time="2026-07-10",
                service_type=BookingStatus.PENDING,
            )
        )
        await db.commit()
        return booking.id


# ---------- успех / провал внешнего вызова (мок random.random) ----------

async def test_worker_confirms_booking_on_success(session_maker):
    booking_id = await _create_pending_booking(session_maker)

    # Имитация "внешнего сервиса": гарантированный успех (random.random() >= 0.15)
    with patch("src.tasks.tasks.random.random", return_value=0.99):
        await _set_status(booking_id, session_maker)

    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)

    assert booking.service_type == BookingStatus.CONFIRMED


async def test_worker_raises_for_retry_on_simulated_failure(session_maker):
    """
    При сбое внешнего сервиса задача должна бросить исключение (чтобы Celery
    сделал retry с backoff), а не сразу же помечать бронь как FAILED.
    """
    booking_id = await _create_pending_booking(session_maker)

    with patch("src.tasks.tasks.random.random", return_value=0.01):
        with pytest.raises(ExternalServiceError):
            await _set_status(booking_id, session_maker)

    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)

    # Статус ещё не тронут — ждём решения после исчерпания retry
    assert booking.service_type == BookingStatus.PENDING


async def test_on_failure_marks_booking_failed_after_retries_exhausted(session_maker):
    """on_failure вызывается Celery один раз, когда retry закончились — здесь это симулируется прямым вызовом."""
    booking_id = await _create_pending_booking(session_maker)

    await _mark_failed(booking_id, session_maker)

    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)

    assert booking.service_type == BookingStatus.FAILED


async def test_worker_logs_mock_notification_on_success(session_maker, caplog):
    booking_id = await _create_pending_booking(session_maker)

    with patch("src.tasks.tasks.random.random", return_value=0.99):
        with caplog.at_level("INFO"):
            await _set_status(booking_id, session_maker)

    assert any("Notification sent" in record.message for record in caplog.records)


# ---------- идемпотентность ----------

async def test_worker_is_idempotent_on_already_confirmed_booking(session_maker):
    """Повторный запуск с тем же booking_id не должен менять уже выставленный статус."""
    booking_id = await _create_pending_booking(session_maker)

    with patch("src.tasks.tasks.random.random", return_value=0.99):
        await _set_status(booking_id, session_maker)

    # Повторный запуск той же задачи — даже если "внешний сервис" вдруг бы провалился
    with patch("src.tasks.tasks.random.random", return_value=0.01):
        try:
            await _set_status(booking_id, session_maker)
        except ExternalServiceError:
            pass

    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)

    # Статус остался confirmed, а не был перезаписан повторным запуском
    assert booking.service_type == BookingStatus.CONFIRMED


async def test_worker_is_idempotent_on_already_failed_booking(session_maker):
    booking_id = await _create_pending_booking(session_maker)

    await _mark_failed(booking_id, session_maker)

    # Повторный успешный запуск не должен внезапно "подтвердить" уже провалившуюся бронь
    with patch("src.tasks.tasks.random.random", return_value=0.99):
        await _set_status(booking_id, session_maker)

    async with DBManager(session_maker) as db:
        booking = await db.booking.get_one_or_none(id=booking_id)

    assert booking.service_type == BookingStatus.FAILED
