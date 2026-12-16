LEVELS = [
    ("projects", "page_ids", "pages", "project_id"),
    ("pages", "board_ids", "boards", "page_id"),
    ("boards", "task_ids", "tasks", "board_id"),
]


def assert_consistent(db) -> None:
    """Parent id-arrays and child references must agree, with no orphans."""
    for parent_coll, array_field, child_coll, ref_field in LEVELS:
        parents = list(db[parent_coll].find())
        for parent in parents:
            listed = set(parent.get(array_field, []))
            actual = {c["_id"] for c in db[child_coll].find({ref_field: parent["_id"]})}
            assert listed == actual, (
                f"{parent_coll}/{parent['_id']}: {array_field}={listed} "
                f"but children by reference={actual}"
            )
        parent_ids = {p["_id"] for p in parents}
        for child in db[child_coll].find():
            assert child[ref_field] in parent_ids, f"orphan {child_coll}/{child['_id']}"
