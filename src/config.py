from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    MODE: Literal["LOCAL", "DEV", "TEST", "PROD"]

    DB_HOST:str
    DB_PORT:int
    DB_USER:str
    DB_PASS:str
    DB_NAME:str

    REDIS_HOST: str
    REDIS_PORT: int

    class Config:
        env_file = Path(__file__).parent.parent / ".env"

    @property
    def DB_URL(self):
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASS}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @property
    def REDIS_URL(self):
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}"



settings = Settings()