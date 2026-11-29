"""The browser speech provider runs in the browser (Web Speech API). The backend only says so."""

from __future__ import annotations

from app.contracts.models import TranscribeReason, TranscribeResponse


def use_browser(reason: TranscribeReason | None) -> TranscribeResponse:
    """HTTP 200 answer that tells the browser to use Web Speech, then the text box (work-orders 5.4)."""
    return TranscribeResponse(provider="browser", use_browser=True, reason=reason)
