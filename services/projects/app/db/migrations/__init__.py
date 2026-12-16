"""Versioned data migrations for MongoDB (there is no Alembic for Mongo).

Each migration is a module `NNNN_name.py` with `async def upgrade(db)`.
They run in file-name order at startup, once each; the applied ones are recorded
in the `schema_migrations` collection. A migration must be idempotent: if the
service crashes between `upgrade` and the record, it simply runs again.
"""

import importlib
import pkgutil
from datetime import UTC, datetime


async def run_migrations(db) -> list[str]:
    """Apply the pending migrations; returns the names of the ones that ran."""
    applied = {doc["_id"] async for doc in db["schema_migrations"].find({}, {"_id": 1})}
    ran = []
    modules = sorted(pkgutil.iter_modules(__path__), key=lambda module: module.name)
    for module_info in modules:
        name = module_info.name
        if name.startswith("_") or name in applied:
            continue
        module = importlib.import_module(f"{__name__}.{name}")
        await module.upgrade(db)
        await db["schema_migrations"].insert_one(
            {"_id": name, "applied_at": datetime.now(UTC)}
        )
        ran.append(name)
    return ran
