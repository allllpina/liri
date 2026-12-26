import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_exception_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.routers import (
    boards,
    documents,
    health,
    jobs,
    pages,
    projects,
    tasks,
    user_socket,
)
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.indexes import ensure_indexes
from app.db.migrations import run_migrations
from app.db.mongo import close_mongo_connection, connect_to_mongo, db_manager
from app.realtime.hub import WSHub
from app.realtime.subscriber import listen_for_events


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    await run_migrations(db_manager.db)
    await ensure_indexes(db_manager.db)

    app.state.SOCKETS = WSHub()
    # Live updates from the worker. Not awaited: it runs for the life of the app.
    listener = asyncio.create_task(
        listen_for_events(settings.redis_url.get_secret_value(), app.state.SOCKETS)
    )
    yield

    listener.cancel()
    await asyncio.gather(listener, return_exceptions=True)
    await close_mongo_connection()


settings = get_settings()

app = FastAPI(
    title="Tasks Service (Clean Architecture)",
    version="2.0.0",
    lifespan=lifespan,
    root_path="/api/v1",
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],  # Адреса твого фронтенду
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
setup_logging(settings.log_level)
app.add_middleware(RequestContextMiddleware)

app.include_router(projects.router)
app.include_router(pages.router)
app.include_router(boards.router)
app.include_router(tasks.router)
app.include_router(health.router)
app.include_router(jobs.router)
app.include_router(user_socket.router)
app.include_router(documents.router)


@app.get("/")
def read_root():
    return {"message": "Welcome to the Clean Architecture API"}
