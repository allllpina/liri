class QueueUnavailableError(Exception):
    """The job queue (Redis) did not accept a task."""


class StorageUnavailableError(Exception):
    """Object storage (S3) did not do what it was asked to."""


class JobError(Exception):
    """A job failure whose message is written for the user and safe to show.

    Any other exception ends a job too, but the user only sees a generic text.
    """
