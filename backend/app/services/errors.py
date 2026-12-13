class ServiceError(Exception):
    """Domain error raised by services; mapped to an HTTP response in app.main."""

    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFoundError(ServiceError):
    """The resource does not exist."""

    status_code = 404


class ForbiddenError(ServiceError):
    """The caller is not allowed to do this."""

    status_code = 403


class ConflictError(ServiceError):
    """The request clashes with existing data or is not possible as asked."""

    status_code = 400


class UnauthorizedError(ServiceError):
    """Credentials are missing, invalid or expired."""

    status_code = 401


class StateConflictError(ConflictError):
    """The action is invalid in the resource's current state (wrong status or turn)."""

    status_code = 409


def responses_for(*errors: type[ServiceError]) -> dict[int | str, dict[str, str]]:
    """OpenAPI `responses=` entries for the errors a route can return, whether a service or a
    dependency in `security.py` raises them, so Swagger and the tests' status-code check read
    one list."""
    return {e.status_code: {"description": e.__doc__ or e.__name__} for e in errors}
