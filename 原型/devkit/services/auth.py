"""Authentication adapter.

The prototype cannot reach a real developer center.  This module still models
the documented flow (URL -> browser -> callback -> account) and makes the
sandbox explicit.  ``TRISMIND_AUTH_SIMULATE`` can force success, timeout or
failure so the UI and tests exercise real error paths instead of always
printing "successfully logged in".
"""

from __future__ import annotations

import os
import secrets
import time
import webbrowser
from dataclasses import dataclass, field
from typing import Optional

from ..core.result import CommandError, ErrorCode


@dataclass
class AuthChallenge:
    url: str
    state: str
    started_at: float = field(default_factory=time.time)
    opened: bool = False


@dataclass
class AuthSession:
    account: str
    token: str
    source: str = "prototype"


class PrototypeAuth:
    """Deterministic auth provider used by the terminal prototype."""

    def __init__(self, account: str | None = None, timeout: float = 3.0):
        self._account = account or os.environ.get("TRISMIND_ACCOUNT") or "developer@example.com"
        self.timeout = timeout
        self._token: Optional[str] = None
        self._account_name: str = ""

    @property
    def logged_in(self) -> bool:
        return self._token is not None

    @property
    def account(self) -> str:
        return self._account_name

    def begin(self, *, open_browser: bool = True) -> AuthChallenge:
        state = secrets.token_urlsafe(16)
        url = f"https://dev.trismind.local/auth?state={state}&prototype=1"
        challenge = AuthChallenge(url=url, state=state)
        if open_browser and os.environ.get("TRISMIND_AUTH_OPEN", "1") != "0":
            try:
                challenge.opened = webbrowser.open(url, new=2, autoraise=False)
            except Exception:
                challenge.opened = False
        return challenge

    def wait(self, challenge: AuthChallenge) -> AuthSession:
        """Wait for the callback.

        In prototype mode the callback is simulated.  The failure modes are
        selected with ``TRISMIND_AUTH_SIMULATE`` so tests and demos can cover
        timeout and rejection without a real server.
        """
        mode = os.environ.get("TRISMIND_AUTH_SIMULATE", "success").lower()
        if mode == "timeout":
            raise CommandError(
                ErrorCode.AUTH_REQUIRED,
                "browser callback timed out",
                details=[f"url: {challenge.url}"],
                remediation=["open the URL manually and retry `login`"],
            )
        if mode in ("fail", "reject", "denied"):
            raise CommandError(
                ErrorCode.AUTH_REQUIRED,
                "the developer center rejected the login request",
                remediation=["retry `login`"],
            )
        self._token = secrets.token_urlsafe(24)
        self._account_name = self._account
        return AuthSession(self._account_name, self._token)

    def restore(self, account: str, token: str = "restored") -> None:
        self._account_name = account
        self._token = token or "restored"

    def logout(self) -> str:
        account = self._account_name
        self._account_name = ""
        self._token = None
        return account


def open_url(url: str) -> bool:
    try:
        return webbrowser.open(url, new=2, autoraise=False)
    except Exception:
        return False


def mask_token(token: str) -> str:
    if len(token) <= 6:
        return "******"
    return token[:3] + "*" * (len(token) - 6) + token[-3:]
