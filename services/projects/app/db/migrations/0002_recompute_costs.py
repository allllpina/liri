"""Recompute task costs and drop the stored aggregates.

Task cost is now kept up to date on every write; board, page and project totals
are computed on read and no longer stored. Migrations are frozen snapshots: the
formula is repeated here on purpose instead of importing application code that
may change later.
"""


async def upgrade(db) -> None:
    # cost = hours * (sum of the assignees' rates), but only for complete tasks that have a time
    await db["tasks"].update_many(
        {},
        [
            {
                "$set": {
                    "cost": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$status", "complete"]},
                                    {
                                        "$ne": [
                                            {"$ifNull": ["$time_to_complete", None]},
                                            None,
                                        ]
                                    },
                                ]
                            },
                            {
                                "$multiply": [
                                    "$time_to_complete",
                                    {"$sum": "$collaborators.hourly_rate"},
                                ]
                            },
                            0.0,
                        ]
                    }
                }
            }
        ],
    )

    for collection in ("boards", "pages", "projects"):
        await db[collection].update_many(
            {"cost": {"$exists": True}}, {"$unset": {"cost": ""}}
        )
