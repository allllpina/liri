from app.jobs.celery_app import celery_app
from tests.conftest import REDIS_URL


def test_celery_uses_the_configured_broker():
    assert celery_app.conf.broker_url == REDIS_URL


def test_celery_keeps_results_out_of_redis():
    # The outcome of a job lives in the `jobs` collection, not in a result backend.
    assert celery_app.conf.task_ignore_result is True
    assert celery_app.conf.task_default_queue == "ai"


def test_the_hello_task_is_registered_under_its_shared_name():
    import app.jobs.tasks  # noqa: F401  (registers the tasks)
    from app.jobs.names import TASK_NAMES

    assert TASK_NAMES["hello"] in celery_app.tasks


def test_a_task_is_acknowledged_late_and_never_prefetched():
    conf = celery_app.conf
    assert conf.task_acks_late is True
    assert conf.worker_prefetch_multiplier == 1
    assert conf.worker_concurrency == 2


def test_time_limits_are_ordered_and_the_queue_waits_longer_than_a_task_can_run():
    conf = celery_app.conf
    # run_job stops the job first (job_timeout), then the soft limit, then the hard one.
    assert 0 < conf.task_soft_time_limit < conf.task_time_limit
    visibility = conf.broker_transport_options["visibility_timeout"]
    assert (
        visibility > conf.task_time_limit
    )  # or a running job would be handed out twice


def test_the_reaper_is_scheduled():
    from app.jobs.names import REAP_TASK_NAME

    schedule = celery_app.conf.beat_schedule
    assert [entry["task"] for entry in schedule.values()] == [REAP_TASK_NAME]
