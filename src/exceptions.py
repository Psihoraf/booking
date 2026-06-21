import re
from datetime import date

from fastapi import HTTPException


class BookingExceptions(Exception):

    detail = "Неожиданная ошибка"
    def __init__(self, *args, **kwargs):
        super().__init__(self.detail, *args, **kwargs)


class ObjectNotFoundException(BookingExceptions):
    detail = "Объект не найден"

class ObjectAlreadyExistsException(BookingExceptions):
    detail = "нет "



class BookingHTTPExceptions(HTTPException):
    status_code = 404
    detail = None
    def __init__(self, detail: str = None, *args, **kwargs):
        detail = detail or self.detail
        super().__init__(status_code=self.status_code, detail=detail)


class BookingsNotFoundHTTPException(BookingHTTPExceptions):
    status_code = 404
    detail = "Нет никаких броней"

class BookingNotFoundHTTPException(BookingHTTPExceptions):
    status_code = 404
    detail = "Нет такой брони"

class BookingAlreadyExistsHTTPExceptions(BookingHTTPExceptions):
    status_code = 404
    detail = "Бронь с таким названием уже существует"

class BookingCannotBeCancelledHTTPException(BookingHTTPExceptions):
    status_code = 409
    detail = "Отменить можно только бронь в статусе pending"
