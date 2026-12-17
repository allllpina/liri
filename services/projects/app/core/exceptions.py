class QueueUnavailableError(Exception):
    """The job queue (Redis) did not accept a task."""
