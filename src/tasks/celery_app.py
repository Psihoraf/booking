from celery import Celery
from celery.signals import setup_logging as celery_setup_logging_signal

from src.config import settings
from src.logging_config import setup_json_logging

celery_instance = Celery(
    "tasks",
    broker=settings.REDIS_URL,
    include=[
        "src.tasks.tasks",
    ]
)


@celery_setup_logging_signal.connect
def _configure_worker_logging(**kwargs):
    """
    Без этого сигнала Celery сам настроит логирование своим стандартным
    форматтером при старте воркера и перекроет наш JSON-формат.
    """
    setup_json_logging()