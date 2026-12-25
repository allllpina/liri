from app.db.indexes import INDEXES


def test_indexes_are_created_on_startup(client, mongo_db):
    for collection, fields in INDEXES.items():
        info = mongo_db[collection].index_information().values()
        indexed = {spec["key"][0][0] for spec in info if len(spec["key"]) == 1}
        for field in fields:
            assert field in indexed, f"{collection}.{field} is not indexed"
