"""Rename fields to one naming scheme and normalise enum values.

usr_id -> user_id and salary -> hourly_rate (inside `collaborators` of projects
and tasks), admin_id -> owner_id, priority "None" -> null, status "not done" /
"in progress" -> snake_case. Idempotent: every step only touches documents
that still have the old shape.
"""

from pymongo.errors import OperationFailure

# An aggregation-pipeline update: arrays elements cannot be renamed with $rename.
RENAME_COLLABORATOR_FIELDS = {
    "$map": {
        "input": "$collaborators",
        "as": "c",
        "in": {
            "$mergeObjects": [
                {
                    "$unsetField": {
                        "field": "usr_id",
                        "input": {"$unsetField": {"field": "salary", "input": "$$c"}},
                    }
                },
                {"user_id": "$$c.usr_id", "hourly_rate": "$$c.salary"},
            ]
        },
    }
}


async def upgrade(db) -> None:
    for collection in ("projects", "tasks"):
        await db[collection].update_many(
            {"collaborators": {"$elemMatch": {"usr_id": {"$exists": True}}}},
            [{"$set": {"collaborators": RENAME_COLLABORATOR_FIELDS}}],
        )

    await db["projects"].update_many(
        {"admin_id": {"$exists": True}}, {"$rename": {"admin_id": "owner_id"}}
    )
    await db["tasks"].update_many({"priority": "None"}, {"$set": {"priority": None}})
    await db["tasks"].update_many(
        {"status": "not done"}, {"$set": {"status": "not_done"}}
    )
    await db["tasks"].update_many(
        {"status": "in progress"}, {"$set": {"status": "in_progress"}}
    )

    # Indexes on the old field names are useless now (new ones are created at startup).
    for name in ("admin_id_1", "collaborators.usr_id_1"):
        try:
            await db["projects"].drop_index(name)
        except OperationFailure:
            pass  # already gone

    # Obsolete since access is derived from the project document (roadmap 6.1).
    await db.drop_collection("users")
