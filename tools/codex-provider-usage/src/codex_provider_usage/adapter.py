"""Bounded stdio client for Codex app-server account/rateLimits/read.

Only allowlisted usage fields leave this module. No credential, account, install,
or reset-credit identifier is read or stored by this client.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import math
import os
import re
import selectors
import shutil
import signal
import subprocess
import threading
import time
from typing import Any


MAX_BYTES = 1024 * 1024
MAX_LIMITS = 32
UTC = dt.timezone.utc


def _stamp(at: dt.datetime) -> str:
    return at.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _object(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _number(value: Any, *, maximum: float | None = None) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    if maximum is not None and value > maximum:
        return None
    return value


def _timestamp(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(value):
        try:
            return _stamp(dt.datetime.fromtimestamp(value, UTC))
        except (OverflowError, ValueError, OSError):
            return None
    if isinstance(value, str):
        try:
            return _stamp(dt.datetime.fromisoformat(value.replace("Z", "+00:00")))
        except ValueError:
            return None
    return None


def _credit_balance(value: Any) -> str | None:
    # The provider currently emits decimal text. Preserve precision without
    # accepting arbitrary text or returning any account-linked payload.
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,6})?", value):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= 1_000_000_000:
        return str(value)
    return None


def _window(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    row = _object(value)
    if not row:
        return None
    used = _number(row.get("usedPercent"), maximum=100)
    minutes = _number(row.get("windowDurationMins"), maximum=10_000_000)
    return {
        "usedPercent": used,
        "remainingPercent": round(100 - used, 6) if used is not None else None,
        "windowDurationMins": minutes,
        "resetsAt": _timestamp(row.get("resetsAt")),
    }


def sanitize_response(raw: Any, *, observed_at: dt.datetime | None = None) -> dict[str, Any]:
    """Return only documented usage fields; discard all other provider data."""
    response = _object(raw)
    if not response or not isinstance(response.get("ordinaryUsageAllowed"), bool):
        raise ValueError("MALFORMED_RESPONSE")
    limits = _object(response.get("rateLimits"))
    if not limits:
        raise ValueError("MALFORMED_RESPONSE")
    primary = _window(limits.get("primary"))
    if primary is None or primary["usedPercent"] is None:
        raise ValueError("MALFORMED_RESPONSE")
    secondary = _window(limits.get("secondary"))
    if limits.get("secondary") is not None and (secondary is None or secondary["usedPercent"] is None):
        raise ValueError("MALFORMED_RESPONSE")
    additional = []
    for limit_id, value in list(_object(response.get("rateLimitsByLimitId")).items())[:MAX_LIMITS]:
        # Limit names are returned transiently for multi-limit callers. Opaque
        # identifiers and all values outside this allowlist are discarded.
        if not isinstance(limit_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", limit_id):
            continue
        row = _object(value)
        if row:
            additional.append({"limitId": limit_id, "primary": _window(row.get("primary")), "secondary": _window(row.get("secondary")), "spendControlReached": row.get("spendControlReached") if isinstance(row.get("spendControlReached"), bool) else None})
    credit = _object(limits.get("credits"))
    resets = _object(response.get("rateLimitResetCredits"))
    observed = observed_at or dt.datetime.now(UTC)
    allowed = response["ordinaryUsageAllowed"]
    primary_remaining = primary["remainingPercent"]
    secondary_remaining = secondary["remainingPercent"] if secondary else None
    available = allowed and primary_remaining is not None and primary_remaining > 0 and (secondary is None or secondary_remaining > 0) and limits.get("spendControlReached") is not True and limits.get("rateLimitReachedType") is None
    return {
        "available": available,
        "ordinaryUsageAllowed": allowed,
        "primary": primary,
        "secondary": secondary,
        "limitsById": additional,
        "credits": {
            "hasCredits": credit.get("hasCredits") if isinstance(credit.get("hasCredits"), bool) else None,
            "unlimited": credit.get("unlimited") if isinstance(credit.get("unlimited"), bool) else None,
            "balance": _credit_balance(credit.get("balance")),
        },
        "spendControlReached": limits.get("spendControlReached") if isinstance(limits.get("spendControlReached"), bool) else None,
        "rateLimitReachedType": limits.get("rateLimitReachedType") if isinstance(limits.get("rateLimitReachedType"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", limits["rateLimitReachedType"]) else None,
        "freeResetAvailableCount": _number(resets.get("availableCount"), maximum=1000),
        "observation": {"observedAt": _stamp(observed), "ageSeconds": 0, "stale": False, "cacheHit": False, "source": "codex_app_server_account_rateLimits_read"},
    }


class ProbeError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _error_code(value: Any) -> str:
    error = _object(value)
    code = str(error.get("code", "")).lower()
    message = str(error.get("message", "")).lower()[:256]
    if any(term in code + " " + message for term in ("unauthoriz", "authenticat", "login", "token expired", "not logged in")):
        return "AUTHENTICATION_EXPIRED"
    return "PROVIDER_ERROR"


class ProviderUsageAdapter:
    """Reusable read-only client. A cache belongs to this instance only."""

    def __init__(self, codex_path: str | None = None, *, timeout_seconds: float = 8.0, cache_ttl_seconds: float = 60.0, max_attempts: int = 2):
        if not 0.2 <= timeout_seconds <= 30 or not 0 <= cache_ttl_seconds <= 3600 or not 1 <= max_attempts <= 3:
            raise ValueError("Invalid bounded probe settings")
        self.codex_path = codex_path or shutil.which("codex") or "codex"
        self.timeout_seconds = timeout_seconds
        self.cache_ttl_seconds = cache_ttl_seconds
        self.max_attempts = max_attempts
        self._cached: dict[str, Any] | None = None
        self._observed_monotonic: float | None = None
        self._lock = threading.Lock()

    def _decorate(self, value: dict[str, Any], *, stale: bool, cache_hit: bool, error: str | None = None) -> dict[str, Any]:
        result = copy.deepcopy(value)
        if stale:
            result["available"] = False
        observation = result["observation"]
        observation.update(ageSeconds=round(max(0, time.monotonic() - (self._observed_monotonic or time.monotonic())), 3), stale=stale, cacheHit=cache_hit)
        if error:
            observation["refreshError"] = error
        return result

    def read(self, *, force: bool = False) -> dict[str, Any]:
        with self._lock:
            return self._read_locked(force=force)

    def _read_locked(self, *, force: bool) -> dict[str, Any]:
        if self._cached and not force and self._observed_monotonic is not None and time.monotonic() - self._observed_monotonic <= self.cache_ttl_seconds:
            return self._decorate(self._cached, stale=False, cache_hit=True)
        error = "PROVIDER_UNAVAILABLE"
        for attempt in range(self.max_attempts):
            try:
                value = sanitize_response(self._probe())
                self._cached = value
                self._observed_monotonic = time.monotonic()
                return self._decorate(value, stale=False, cache_hit=False)
            except ProbeError as failure:
                error = failure.code
            except ValueError:
                error = "MALFORMED_RESPONSE"
            if error in {"AUTHENTICATION_EXPIRED", "PROVIDER_ERROR"}:
                break
            if attempt + 1 < self.max_attempts:
                time.sleep(min(0.2 * (attempt + 1), 0.4))
        if self._cached:
            return self._decorate(self._cached, stale=True, cache_hit=True, error=error)
        return {"available": False, "ordinaryUsageAllowed": None, "primary": None, "secondary": None, "limitsById": [], "credits": {"hasCredits": None, "unlimited": None, "balance": None}, "spendControlReached": None, "rateLimitReachedType": None, "freeResetAvailableCount": None, "observation": {"observedAt": None, "ageSeconds": None, "stale": True, "cacheHit": False, "source": "codex_app_server_account_rateLimits_read", "refreshError": error}}

    def _probe(self) -> Any:
        env = {key: os.environ[key] for key in ("PATH", "HOME", "CODEX_HOME", "USER", "LANG", "TMPDIR") if key in os.environ}
        try:
            process = subprocess.Popen([self.codex_path, "app-server", "--listen", "stdio://"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, start_new_session=True)
        except OSError as error:
            raise ProbeError("PROVIDER_UNAVAILABLE") from error
        selector = selectors.DefaultSelector()
        deadline = time.monotonic() + self.timeout_seconds
        buffer = b""
        total = 0
        try:
            assert process.stdin is not None and process.stdout is not None
            selector.register(process.stdout, selectors.EVENT_READ)
            process.stdin.write(b'{"method":"initialize","id":1,"params":{"clientInfo":{"name":"usage_monitor","title":"Usage Monitor","version":"1.0.0"}}}\n')
            process.stdin.flush()
            phase = 1
            while time.monotonic() < deadline:
                events = selector.select(max(0, deadline - time.monotonic()))
                if not events:
                    break
                chunk = os.read(process.stdout.fileno(), 4096)
                if not chunk:
                    raise ProbeError("PROVIDER_UNAVAILABLE")
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ProbeError("RESPONSE_TOO_LARGE")
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    if not line.strip():
                        continue
                    try:
                        message = json.loads(line)
                    except (UnicodeError, json.JSONDecodeError) as error:
                        raise ProbeError("MALFORMED_RESPONSE") from error
                    if not isinstance(message, dict) or message.get("id") != phase:
                        continue
                    if "error" in message:
                        raise ProbeError(_error_code(message["error"]))
                    if "result" not in message:
                        raise ProbeError("MALFORMED_RESPONSE")
                    if phase == 1:
                        process.stdin.write(b'{"method":"initialized"}\n{"method":"account/rateLimits/read","id":2}\n')
                        process.stdin.flush()
                        phase = 2
                    else:
                        return message["result"]
            raise ProbeError("PROBE_TIMEOUT")
        except (BrokenPipeError, OSError) as error:
            raise ProbeError("TRANSPORT_ERROR") from error
        finally:
            selector.close()
            if process.stdin:
                try:
                    process.stdin.close()
                except OSError:
                    pass
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    process.wait(timeout=0.3)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=1)
            else:
                process.wait(timeout=1)
            if process.stdout:
                process.stdout.close()
