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


class UndoNotAllowedError(KhataError):
    """Undo refused (A4.2). Each subclass has its own code, so Person B can speak the reason."""

    code = "undo_not_allowed"
    http_status = 409


class NothingToUndoError(UndoNotAllowedError):
    code = "nothing_to_undo"


class UndoTooOldError(UndoNotAllowedError):
    code = "undo_too_old"


class AlreadyReversedError(UndoNotAllowedError):
    code = "already_reversed"


class NotEditableError(KhataError):
    """The entry cannot be edited as a draft (a stock adjustment: set the stock again instead)."""

    code = "not_editable"
    http_status = 409


class ProductExistsError(KhataError):
    """A new product with the name or a spoken name of a product the shop already has."""

    code = "product_exists"
    http_status = 409


class NoChangeError(KhataError):
    """A stock count set to the count it already has. Nothing is written."""

    code = "no_change"
    http_status = 400
