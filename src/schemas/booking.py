from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from enum import Enum

class BookingStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"

class BookingBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class BookingPOST(BookingBase):
    name: str = Field(min_length=1, max_length=100)
    booking_date_time: date

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Имя не может быть пустым")
        return v

class BookingInDB(BookingPOST):
    service_type: str

class BookingResponse(BookingInDB):
    id:int


