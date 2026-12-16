from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.middleware.sessions import SessionMiddleware

from app.api.middleware import RequestContextMiddleware
from app.api.routers.auth import auth_router
from app.api.routers.health import router as health_router
from app.api.routers.users import user_router
from app.core.config import get_settings
from app.core.limiter import limiter
from app.core.logging import setup_logging

settings = get_settings()

app = FastAPI(title="Auth service", version="1.0.0", root_path="/auth")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_middleware_secret.get_secret_value(),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],  # Адреса твого фронтенду
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
setup_logging(settings.log_level)
app.add_middleware(RequestContextMiddleware)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(health_router)
