class ServiceError(Exception):
    """Domain error raised by services; mapped to an HTTP response in app.main."""

    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFoundError(ServiceError):
    status_code = 404


class ForbiddenError(ServiceError):
    status_code = 403


class ConflictError(ServiceError):
    status_code = 400


class UnauthorizedError(ServiceError):
    status_code = 401


class StateConflictError(ConflictError):
    """The action is invalid in the resource's current state (wrong status or turn)."""

    status_code = 409
