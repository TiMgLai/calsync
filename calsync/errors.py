"""Shared exception types."""

from __future__ import annotations


class CalSyncError(RuntimeError):
    """Base class for expected, user-facing errors."""


class OperationBusy(CalSyncError):
    """A sync or backup operation is already running."""


class OperationError(CalSyncError):
    """Precondition failed, e.g. no enabled calendars."""


class AccountTestError(CalSyncError):
    """CalDAV connection test failed."""
