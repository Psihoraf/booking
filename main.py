from contextlib import asynccontextmanager

from fastapi import FastAPI
import uvicorn
from fastapi_cache import FastAPICache
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from src.api.booking import router as booking_router
from src.init import redis_manager
from src.logging_config import setup_json_logging
from src.rate_limit import limiter
from fastapi_cache.backends.redis import RedisBackend

setup_json_logging()

@asynccontextmanager
async def lifespan(app: FastAPI):
    await redis_manager.connect()
    FastAPICache.init(RedisBackend(redis_manager.redis), prefix="fastapi-cache")
    yield
    await redis_manager.close()

app = FastAPI(lifespan = lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.include_router(booking_router)

if __name__ =="__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)