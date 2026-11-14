"""Structured command results and the canonical error taxonomy."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional


# Stable codes used by the CLI and the validator.  Keeping them in one place
# means a handler, a validator and a test can all refer to the same token.
class ErrorCode:
    INVALID_INPUT = "invalid_input"
    UNKNOWN_TARGET = "unknown_target"
    NOT_FOUND = "not_found"
    ALREADY_EXISTS = "already_exists"
    PRECONDITION = "precondition_failed"
    CONFLICT = "conflict"
    CONFIRM_REQUIRED = "confirm_required"
    CANCELLED = "cancelled"
    DUPLICATE_NAME = "duplicate_name"
    IO_ERROR = "io_error"
    PARSE_ERROR = "parse_error"
    INVALID_VALUE = "invalid_value"
    INVALID_PATH = "invalid_path"
    FORBIDDEN_PATH = "forbidden_path"
    AUTH_REQUIRED = "auth_required"
    OFFLINE = "offline"
    REMOTE_ERROR = "remote_error"
    NOT_IMPLEMENTED = "not_implemented"
    UNSUPPORTED = "unsupported"
    VALIDATION_FAILED = "validation_failed"
    RUNNING = "still_running"
    DIRTY = "dirty"


@dataclass
class OperationResult:
    """A single command outcome.

    Handlers never print UI text directly.  They return this object and the
    front end decides how to render it.  That keeps output stable across the
    TUI, tests and future CLI modes.
    """

    ok: bool = True
    code: str = ""
    message: str = ""
    details: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)
    severity: str = "info"  # info | success | warning | error
    remediation: list[str] = field(default_factory=list)

    @classmethod
    def success(
        cls,
        message: str = "",
        details: Optional[Iterable[str]] = None,
        data: Optional[dict[str, Any]] = None,
        severity: str = "success",
    ) -> "OperationResult":
        return cls(
            ok=True,
            message=message,
            details=list(details or []),
            data=dict(data or {}),
            severity=severity,
        )

    @classmethod
    def info(
        cls,
        message: str = "",
        details: Optional[Iterable[str]] = None,
        data: Optional[dict[str, Any]] = None,
    ) -> "OperationResult":
        return cls(
            ok=True,
            message=message,
            details=list(details or []),
            data=dict(data or {}),
            severity="info",
        )

    @classmethod
    def failure(
        cls,
        code: str,
        message: str,
        details: Optional[Iterable[str]] = None,
        remediation: Optional[Iterable[str]] = None,
        data: Optional[dict[str, Any]] = None,
    ) -> "OperationResult":
        return cls(
            ok=False,
            code=code,
            message=message,
            details=list(details or []),
            data=dict(data or {}),
            severity="error",
            remediation=list(remediation or []),
        )

    @classmethod
    def warning(
        cls,
        message: str,
        details: Optional[Iterable[str]] = None,
        data: Optional[dict[str, Any]] = None,
    ) -> "OperationResult":
        return cls(
            ok=True,
            message=message,
            details=list(details or []),
            data=dict(data or {}),
            severity="warning",
        )

    @classmethod
    def cancelled(cls, message: str = "cancelled") -> "OperationResult":
        return cls(ok=False, code=ErrorCode.CANCELLED, message=message, severity="info")

    def with_data(self, **kwargs: Any) -> "OperationResult":
        self.data.update(kwargs)
        return self


class CommandError(Exception):
    """Raised inside services; converted to OperationResult at the command edge."""

    def __init__(self, code: str, message: str, details: Optional[Iterable[str]] = None,
                 remediation: Optional[Iterable[str]] = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = list(details or [])
        self.remediation = list(remediation or [])

    def as_result(self) -> OperationResult:
        return OperationResult.failure(
            self.code, self.message, self.details, self.remediation
        )
