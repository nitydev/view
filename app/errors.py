"""Application errors, independent of the web framework.

Each class carries the HTTP status that app.main maps it to.
"""

from __future__ import annotations


class PictureViewError(Exception):
    """Base class for errors that are safe to report to the client."""

    status_code = 500

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class InvalidRequestError(PictureViewError):
    status_code = 400


class AccessDeniedError(PictureViewError):
    status_code = 403

    def __init__(self, detail: str = "Access denied.") -> None:
        super().__init__(detail)


class NotFoundError(PictureViewError):
    status_code = 404


class PayloadTooLargeError(PictureViewError):
    status_code = 413
