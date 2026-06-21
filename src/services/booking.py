from src.exceptions import ObjectAlreadyExistsException, BookingAlreadyExistsHTTPExceptions, ObjectNotFoundException, \
    BookingsNotFoundHTTPException, BookingNotFoundHTTPException
from src.schemas.booking import BookingPOST, BookingStatus, BookingInDB
from src.services.base import BaseService
from src.tasks.tasks import set_status


class BookingService(BaseService):
    async def add_booking(self, booking_data: BookingPOST):
        try:
            booking_data_into_db = BookingInDB(
                name = booking_data.name,
                booking_date_time = booking_data.booking_date_time,
                service_type = BookingStatus.PENDING,
            )
            booking = await self.db.booking.add(booking_data_into_db)
            await self.db.commit()
            set_status.delay(booking.id)
            return booking
        except ObjectAlreadyExistsException:
            raise BookingAlreadyExistsHTTPExceptions

    async def get_all_bookings(self):
        try:
            bookings = await self.db.booking.get_all()
            return bookings
        except ObjectNotFoundException:
            raise BookingsNotFoundHTTPException

    async def get_booking_by_id(self, booking_id:int):
        try:
            booking = await self.db.booking.get_one_or_none(id=booking_id)
            if booking is None:
                raise BookingNotFoundHTTPException
            return booking
        except ObjectNotFoundException:
            raise BookingsNotFoundHTTPException

    async def edit(self, booking_id:int, booking_status:str):
        await self.db.booking.edit(id=booking_id, status=booking_status)

    async def delete_booking(self, booking_id: int):
        booking = await self.db.booking.get_one_or_none(id=booking_id)
        if booking is None:
            raise BookingNotFoundHTTPException

        if booking.service_type != BookingStatus.PENDING:
            raise BookingCannotBeCancelledHTTPException

        await self.db.booking.delete(id=booking_id)
        await self.db.commit()