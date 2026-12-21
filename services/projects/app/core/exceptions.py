class QueueUnavailableError(Exception):
    """The job queue (Redis) did not accept a task."""


class JobError(Exception):
    """A job failure whose message is written for the user and safe to show.

    Any other exception ends a job too, but the user only sees a generic text.
    """
