class NotFoundError(Exception):
    """Використовується, коли об'єкт не знайдено в БД."""

    pass


class BusinessLogicError(Exception):
    """Для помилок бізнес-логіки (напр., переміщення таска)."""

    pass


class PermissionDeniedError(Exception):
    """Для помилок коли check_if_accessible повертає False"""

    pass


class InputTooLargeError(Exception):
    """The data for an AI job does not fit the model's budget."""

    pass


class RateLimitedError(Exception):
    """The user, or the whole service, has used up what it may do for now."""

    pass
