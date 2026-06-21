from src.models.booking import BookingORM
from src.repositories.base import BaseRepository
from src.schemas.booking import BookingResponse


class BookingRepository(BaseRepository):
    model = BookingORM
    schema = BookingResponse