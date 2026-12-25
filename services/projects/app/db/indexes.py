"""MongoDB indexes. create_index is idempotent, so this is safe on every start."""

# collection -> fields that are queried by (see the repositories)
INDEXES: dict[str, list[str]] = {
    "projects": ["owner_id", "collaborators.user_id"],
    "pages": ["project_id"],
    "boards": ["page_id", "project_id"],
    "tasks": ["board_id", "project_id"],
    "jobs": ["user_id", "project_id", "status", "created_at"],
}


async def ensure_indexes(db) -> None:
    for collection, fields in INDEXES.items():
        for field in fields:
            await db[collection].create_index(field)
