import logging

import motor.motor_asyncio
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


class DBMManager:
    """
    Менеджер-сінглтон, який тримає ОДИН клієнт
    для всього життєвого циклу додатку.
    """

    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None


db_manager = DBMManager()


async def connect_to_mongo():
    """Called ONCE when FastAPI starts."""
    logger.info("Connecting to MongoDB...")
    db_name = settings.database_name.get_secret_value()

    auth = {}
    if settings.database_user and settings.database_password:
        auth = {
            "username": settings.database_user.get_secret_value(),
            "password": settings.database_password.get_secret_value(),
            "authSource": db_name,  # the app user lives in the application database
        }

    db_manager.client = motor.motor_asyncio.AsyncIOMotorClient(
        settings.database_host, settings.database_port, **auth
    )
    db_manager.db = db_manager.client.get_database(db_name)
    logger.info("Connected to MongoDB!")


async def close_mongo_connection():
    logger.info("Closing MongoDB connection...")
    if db_manager.client is not None:
        db_manager.client.close()
        db_manager.client = None
        db_manager.db = None
    logger.info("Connection closed.")


def get_database() -> AsyncIOMotorDatabase:
    """
    Це залежність, яка просто повертає
    вже існуючий об'єкт 'db' з менеджера.
    """
    return db_manager.db
