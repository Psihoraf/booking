from fastapi import APIRouter, Request

from src.api.dependencies import DBDep
from src.rate_limit import limiter
from src.schemas.booking import BookingPOST
from src.services.booking import BookingService

router = APIRouter(prefix="/bookings", tags=["booking"])

@router.get("/{id}")
async def get_booking(db:DBDep, id:int):
    booking = await BookingService(db).get_booking_by_id(id)
    return booking

@router.get("/")
async def get_bookings(db:DBDep):
    bookings = await BookingService(db).get_all_bookings()
    return bookings

@router.post("/")
@limiter.limit("5/minute")
async def add_booking(request: Request, db:DBDep, booking_data: BookingPOST):
    booking = await BookingService(db).add_booking(booking_data)
    return f"{booking.name} успешно зарегистрирован на {booking.booking_date_time}"

@router.delete("/{id}")
async def remove_booking(db: DBDep, id: int):
    await BookingService(db).delete_booking(id)
    return {"message": f"Бронь {id} отменена"}