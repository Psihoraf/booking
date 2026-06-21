from datetime import date

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base

class BookingORM(Base):
    __tablename__ = 'booking'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    booking_date_time: Mapped[date] = mapped_column()
    service_type: Mapped[str] = mapped_column()

