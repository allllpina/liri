"""Guards the rule that AI never writes to a project on its own."""

import pytest


@pytest.mark.parametrize("method", ["post", "put", "patch"])
def test_there_is_no_route_where_the_ai_changes_tasks_directly(client, alice, method):
    """The old "ai-evaluation" route set priorities by itself, bypassing the user's
    review. AI now only proposes (a job's result); applying is the user's act."""
    response = getattr(client, method)(
        "/projects/any-project/ai-evaluation", headers=alice
    )

    assert response.status_code == 404
