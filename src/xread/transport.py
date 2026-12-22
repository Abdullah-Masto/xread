"""Bounded HTTPS transport: host/route allowlist, pacing, cooldowns and budgets."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urlsplit

import httpx

from .models import now_iso
from .policy import Policy

USER_AGENT = "xread/0.1 (personal public-content reader; no credentials)"

_H = r"[A-Za-z0-9_]{1,15}"
_I = r"[1-9][0-9]{0,19}"
ALLOWED_ROUTES: dict[str, list[re.Pattern[str]]] = {
    "api.fxtwitter.com": [
        re.compile(rf"^/2/status/{_I}$"),
        re.compile(rf"^/2/thread/{_I}$"),
        re.compile(rf"^/2/profile/{_H}$"),
        re.compile(rf"^/2/profile/{_H}/(statuses|articles)$"),
    ],
    "api.vxtwitter.com": [
        re.compile(rf"^/status/{_I}$"),
        re.compile(rf"^/{_H}$"),
    ],
    "r.jina.ai": [
        re.compile(rf"^/https://x\.com/{_H}(/status/{_I}|/article/{_I})?$"),
    ],
    "defuddle.md": [
        re.compile(rf"^/https://x\.com/{_H}(/status/{_I}|/article/{_I})$"),
    ],
    "publish.x.com": [re.compile(r"^/oembed$")],
    "syndication.twitter.com": [re.compile(rf"^/srv/timeline-profile/user-id/{_I}$")],
}


def route_allowed(url: str) -> tuple[str, bool]:
    try:
        parts = urlsplit(url)
    except ValueError:
        return "", False
    host = (parts.hostname or "").lower()
    if (parts.scheme.lower() != "https" or parts.username is not None or parts.password is not None
            or parts.port is not None or host not in ALLOWED_ROUTES):
        return host, False
    if any(ord(ch) < 33 for ch in url):
        return host, False
    return host, any(p.match(parts.path) for p in ALLOWED_ROUTES[host])


class AccessStop(Exception):
    """Authoritative restriction or rate limit: stop the whole operation."""

    def __init__(self, code: str, message: str, *, retry_at: str | None = None, provider: str | None = None,
                 status: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_at = retry_at
        self.provider = provider
        self.status = status


class BudgetStop(Exception):
    def __init__(self, code: str, message: str, *, retry_at: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_at = retry_at


class TransportFailure(Exception):
    def __init__(self, outcome: str, message: str):
        super().__init__(message)
        self.outcome = outcome
        self.message = message


@dataclass
class HttpResponse:
    status: int
    content: bytes
    headers: dict[str, str]
    url: str

    def text(self) -> str:
        return self.content.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.content.decode("utf-8"))


@dataclass
class Ctx:
    deadline: float
    gets: int = 0


def _retry_after_seconds(value: str | None, now_epoch: float) -> float:
    if not value:
        return 60.0
    value = value.strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, dt.timestamp() - now_epoch)
    except (TypeError, ValueError, IndexError):
        return 60.0


class Transport:
    def __init__(self, policy: Policy, *, client: httpx.Client | None = None,
                 clock: Callable[[], float] = time.time,
                 monotonic: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep,
                 jitter: Callable[[], float] | None = None):
        self.policy = policy
        self._owns_client = client is None
        self.client = client or httpx.Client(follow_redirects=False, verify=True,
                                             timeout=httpx.Timeout(connect=policy.connect_s, read=policy.read_s,
                                                                   write=policy.read_s, pool=policy.connect_s))
        self.clock = clock
        self.monotonic = monotonic
        self.sleep = sleep
        self.jitter = jitter or (lambda: 0.0)
        self.state_dir = Path(policy.state_dir)
        self._state_path = self.state_dir / "state.json"
        self._state = self._load_state()

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    # ---- persisted pacing state -------------------------------------------------
    def _load_state(self) -> dict:
        state = {"last": {}, "until": {}}
        try:
            raw = json.loads(self._state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return state
        if isinstance(raw, dict):
            for key in ("last", "until"):
                if isinstance(raw.get(key), dict):
                    state[key] = {str(k): float(v) for k, v in raw[key].items()
                                  if isinstance(v, (int, float)) and not isinstance(v, bool)}
        return state

    def _save_state(self) -> None:
        try:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            tmp = self._state_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._state), encoding="utf-8")
            os.replace(tmp, self._state_path)
        except OSError:
            pass  # pacing state is advisory; never fail a read over it

    def _reserve(self, host: str, ctx: Ctx, min_delay: float = 0.0) -> None:
        now = self.clock()
        host_gap = 60.0 / self.policy.per_host_rpm
        global_gap = 60.0 / self.policy.global_rpm
        waits = [min_delay, 0.0]
        last_host = self._state["last"].get(host)
        last_global = self._state["last"].get("global")
        until = self._state["until"].get(host, 0.0)
        if last_host is not None:
            waits.append(host_gap - (now - last_host))
        if last_global is not None:
            waits.append(global_gap - (now - last_global))
        if until:
            waits.append(until - now)
        wait = max(waits)
        if wait > 0:
            if self.monotonic() + wait > ctx.deadline:
                raise BudgetStop("DEADLINE_EXCEEDED",
                                 "Waiting for the next allowed request would exceed the request deadline.",
                                 retry_at=now_iso(now + wait))
            self.sleep(wait)
            now = self.clock()
        self._state["last"][host] = now
        self._state["last"]["global"] = now
        self._state.setdefault("until", {})
        self._save_state()

    def cooldown(self, host: str) -> str | None:
        until = self._state.get("until", {}).get(host, 0.0)
        return now_iso(until) if until > self.clock() else None

    # ---- requests ---------------------------------------------------------------
    def get(self, url: str, *, accept: str, ctx: Ctx, provider: str | None = None) -> HttpResponse:
        host, allowed = route_allowed(url)
        if not allowed:
            raise AccessStop("POLICY_DENIED", "The request is not permitted by the route allowlist.", provider=provider)
        headers = {"User-Agent": USER_AGENT, "Accept": accept, "Accept-Language": "en-US,en;q=0.8"}
        min_delay = 0.0
        last_outcome = "network"
        for attempt_no in range(2):
            if ctx.gets >= self.policy.max_gets:
                raise BudgetStop("REQUEST_BUDGET", "The per-command request budget was exhausted.")
            if self.monotonic() >= ctx.deadline:
                raise BudgetStop("DEADLINE_EXCEEDED", "The request deadline was reached.")
            self._reserve(host, ctx, min_delay=min_delay)
            ctx.gets += 1
            min_delay = 0.0
            content: bytes | None = None
            status = None
            try:
                request = self.client.build_request("GET", url, headers=headers)
                response = self.client.send(request, stream=True, follow_redirects=False)
                try:
                    chunks: list[bytes] = []
                    size = 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > self.policy.max_bytes:
                            raise TransportFailure("too_large", f"The response from {host} exceeded the byte limit.")
                        chunks.append(chunk)
                    content = b"".join(chunks)
                    status = response.status_code
                    resp_headers = {k.lower(): v for k, v in response.headers.items()}
                finally:
                    response.close()
            except TransportFailure:
                raise
            except httpx.TimeoutException:
                last_outcome = "timeout"
            except httpx.HTTPError:
                last_outcome = "network"
            else:
                if status == 429:
                    now = self.clock()
                    cooldown = _retry_after_seconds(resp_headers.get("retry-after"), now)
                    self._state.setdefault("until", {})[host] = now + cooldown
                    self._save_state()
                    raise AccessStop("RATE_LIMITED", f"{host} rate-limited the request; honor the cooldown.",
                                     retry_at=now_iso(now + cooldown), provider=provider, status=429)
                if status in (401, 403, 451):
                    raise AccessStop("ACCESS_RESTRICTED", f"{host} refused anonymous access (HTTP {status}).",
                                     provider=provider, status=status)
                if status in (502, 503, 504):
                    last_outcome = "unstable"
                else:
                    return HttpResponse(status=status, content=content or b"", headers=resp_headers, url=url)
            # transient: retry once if budget and deadline allow
            if (attempt_no == 0 and ctx.gets < self.policy.max_gets
                    and self.monotonic() < ctx.deadline):
                min_delay = 1.0 + self.jitter()
                continue
            raise TransportFailure(last_outcome, f"{host} did not return a usable response ({last_outcome}).")
        raise TransportFailure(last_outcome, f"{host} did not return a usable response ({last_outcome}).")
