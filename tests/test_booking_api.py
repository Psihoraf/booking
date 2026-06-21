from datetime import date
from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def mock_celery_delay():
    """
    Подмена вызова Celery-таски во всех API-тестах: при создании брони
    реальный брокер (Redis) не нужен и не должен быть поднят.
    """
    with patch("src.services.booking.set_status.delay") as mocked:
        yield mocked


# ---------- POST /bookings/ ----------

async def test_create_booking_happy_path(client, mock_celery_delay):
    response = await client.post(
        "/bookings/",
        json={"name": "Иван Иванов", "booking_date_time": "2026-07-01"},
    )
    assert response.status_code == 200
    assert "Иван Иванов" in response.text
    assert "2026-07-01" in response.text

    # Задача постановки статуса должна быть поставлена в очередь с id созданной брони
    mock_celery_delay.assert_called_once()
    booking_id_arg = mock_celery_delay.call_args.args[0]
    assert isinstance(booking_id_arg, int)


async def test_create_booking_empty_name_rejected(client):
    response = await client.post(
        "/bookings/",
        json={"name": "", "booking_date_time": "2026-07-01"},
    )
    assert response.status_code == 422


async def test_create_booking_blank_name_rejected(client):
    """Имя из одних пробелов не должно проходить (кастомный валидатор)."""
    response = await client.post(
        "/bookings/",
        json={"name": "   ", "booking_date_time": "2026-07-01"},
    )
    assert response.status_code == 422


async def test_create_booking_name_too_long_rejected(client):
    response = await client.post(
        "/bookings/",
        json={"name": "a" * 101, "booking_date_time": "2026-07-01"},
    )
    assert response.status_code == 422


async def test_create_booking_missing_date_rejected(client):
    response = await client.post(
        "/bookings/",
        json={"name": "Без даты"},
    )
    assert response.status_code == 422


async def test_create_booking_invalid_date_format_rejected(client):
    response = await client.post(
        "/bookings/",
        json={"name": "Кривая дата", "booking_date_time": "not-a-date"},
    )
    assert response.status_code == 422


async def test_create_booking_duplicate_name_rejected(client):
    payload = {"name": "Уникальное имя", "booking_date_time": "2026-07-01"}
    first = await client.post("/bookings/", json=payload)
    assert first.status_code == 200

    second = await client.post(
        "/bookings/",
        json={"name": "Уникальное имя", "booking_date_time": "2026-07-02"},
    )
    assert second.status_code == 404
    assert "уже существует" in second.text


# ---------- GET /bookings/ ----------

async def test_get_all_bookings_empty_returns_404(client):
    """Репозиторий бросает ObjectNotFoundException, если броней нет вовсе."""
    response = await client.get("/bookings/")
    assert response.status_code == 404


async def test_get_all_bookings_happy_path(client):
    await client.post(
        "/bookings/",
        json={"name": "Первая бронь", "booking_date_time": "2026-07-01"},
    )
    await client.post(
        "/bookings/",
        json={"name": "Вторая бронь", "booking_date_time": "2026-07-02"},
    )

    response = await client.get("/bookings/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    names = {b["name"] for b in data}
    assert names == {"Первая бронь", "Вторая бронь"}


# ---------- GET /bookings/{id} ----------

async def test_get_booking_by_id_happy_path(client):
    create_resp = await client.post(
        "/bookings/",
        json={"name": "Найди меня", "booking_date_time": "2026-07-03"},
    )
    assert create_resp.status_code == 200

    list_resp = await client.get("/bookings/")
    booking_id = list_resp.json()[0]["id"]

    response = await client.get(f"/bookings/{booking_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Найди меня"


async def test_get_booking_by_nonexistent_id_returns_404(client):
    response = await client.get("/bookings/999999")
    assert response.status_code == 404


async def test_get_booking_by_invalid_id_type_rejected(client):
    response = await client.get("/bookings/not-a-number")
    assert response.status_code == 422


# ---------- rate limiting ----------

async def test_post_bookings_rate_limit_exceeded(client):
    """Лимит — 5 запросов в минуту с одного IP на POST /bookings/."""
    for i in range(5):
        response = await client.post(
            "/bookings/",
            json={"name": f"Лимит {i}", "booking_date_time": "2026-07-01"},
        )
        assert response.status_code == 200

    # 6-й запрос подряд должен быть отклонён лимитером
    response = await client.post(
        "/bookings/",
        json={"name": "Превышение лимита", "booking_date_time": "2026-07-01"},
    )
    assert response.status_code == 429
