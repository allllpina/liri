from app.jobs.celery_app import celery_app


def test_celery_uses_the_configured_broker():
    assert celery_app.conf.broker_url == "redis://:test-password@localhost:6379/0"


def test_celery_keeps_results_out_of_redis():
    # The outcome of a job lives in the `jobs` collection, not in a result backend.
    assert celery_app.conf.task_ignore_result is True
    assert celery_app.conf.task_default_queue == "ai"


def test_the_hello_task_is_registered_under_its_shared_name():
    import app.jobs.tasks  # noqa: F401  (registers the tasks)
    from app.jobs.names import TASK_NAMES

    assert TASK_NAMES["hello"] in celery_app.tasks
