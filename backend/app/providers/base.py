"""The one error every provider raises. The router catches it and moves to the next provider."""

from __future__ import annotations

from typing import Literal

Reason = Literal["key_not_set", "timeout", "provider_error"]


class ProviderError(Exception):
    """A provider could not answer. `reason` is a fixed code; it never carries user text or a key."""

    def __init__(self, reason: Reason = "provider_error", detail: str = ""):
        self.reason = reason
        # `detail` is a short code such as an exception class name, never a message from the API.
        self.detail = detail
        super().__init__(f"{reason}{': ' + detail if detail else ''}")
