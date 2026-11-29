"""Domain errors. The error handler in main.py turns each one into {"error": {...}}."""


class KhataError(Exception):
    code = "error"
    http_status = 400

    def __init__(self, message: str | None = None):
        super().__init__(message or self.code)
        self.message = message or self.code


class NotFoundError(KhataError):
    code = "not_found"
    http_status = 404


class MissingFieldsError(KhataError):
    code = "missing_fields"
    http_status = 409


class NotConfirmedError(KhataError):
    code = "not_confirmed"
    http_status = 409


class DuplicateError(KhataError):
    code = "duplicate"
    http_status = 409


class ConflictError(KhataError):
    code = "conflict"
    http_status = 409


class StorageUnavailableError(KhataError):
    code = "storage_unavailable"
    http_status = 503
