"""Normalized records, dates and result envelopes (schema_version 1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

SCHEMA_VERSION = 1


def now_iso(epoch: float | None = None) -> str:
    dt = datetime.fromtimestamp(epoch, tz=timezone.utc) if epoch is not None else datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def epoch_to_iso(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return now_iso(float(value))
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def norm_date(value: Any) -> str | None:
    """Normalize ISO 8601 or Twitter-style dates to UTC ISO 8601 (seconds, Z)."""
    if not value:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return epoch_to_iso(value)
    s = str(value).strip()
    try:
        dt = datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, IndexError):
        pass
    return None


def as_str(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str) and value != "":
        return value
    return None


def as_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def sparse_author(handle: str | None, *, name: str | None = None, author_id: str | None = None,
                  avatar_url: str | None = None, url: str | None = None) -> dict:
    return {
        "id": author_id,
        "handle": handle,
        "name": name,
        "bio": None,
        "avatar_url": avatar_url,
        "location": None,
        "joined_at": None,
        "followers": None,
        "following": None,
        "post_count": None,
        "url": url or (f"https://x.com/{handle}" if handle else None),
    }


def media_item(*, id: str | None = None, kind: str = "photo", url: str | None = None,
               thumbnail_url: str | None = None, alt: str | None = None, width: int | None = None,
               height: int | None = None, duration_seconds: float | None = None,
               variants: list[dict] | None = None) -> dict:
    return {
        "id": str(id) if id not in (None, "") else None,
        "kind": kind,
        "url": url or None,
        "thumbnail_url": thumbnail_url or None,
        "alt": alt,
        "width": width,
        "height": height,
        "duration_seconds": duration_seconds,
        "variants": variants or [],
    }


def page_metrics(items: list[dict]) -> tuple[str | None, str | None]:
    dates = sorted(t["created_at"] for t in items if isinstance(t, dict) and t.get("created_at"))
    if not dates:
        return None, None
    return dates[0], dates[-1]


def make_page(items: list[dict], *, next_cursor: str | None = None, gaps: list | None = None,
              focal_id: str | None = None, excerpt: str | None = None) -> dict:
    oldest, newest = page_metrics(items)
    return {
        "items": items,
        "next_cursor": next_cursor,
        "returned_count": len(items),
        "oldest_at": oldest,
        "newest_at": newest,
        "gaps": gaps or [],
        "focal_id": focal_id,
        "excerpt": excerpt,
    }


@dataclass
class Attempt:
    provider: str
    outcome: str
    status: int | None = None
    warnings: list[str] = field(default_factory=list)
    data: Any = None
    coverage: str | None = None
    source_url: str | None = None
    canonical_url: str | None = None
    source_as_of: str | None = None
    code: str | None = None  # internal classification, not exposed

    def to_json(self) -> dict:
        return {"provider": self.provider, "outcome": self.outcome, "status": self.status, "warnings": list(self.warnings)}


def make_result(kind: str, *, state: str, fetched_at: str, data: Any = None, coverage: str | None = None,
                provider: str | None = None, source_url: str | None = None, canonical_url: str | None = None,
                source_as_of: str | None = None, warnings: list[str] | None = None,
                attempts: list[Attempt] | None = None, error: dict | None = None) -> dict:
    result = {
        "schema_version": SCHEMA_VERSION,
        "kind": kind,
        "state": state,
        "data": data,
        "coverage": coverage,
        "provider": provider,
        "source_url": source_url,
        "canonical_url": canonical_url,
        "fetched_at": fetched_at,
        "source_as_of": source_as_of,
        "cached": False,
        "warnings": list(dict.fromkeys(warnings or [])),
        "attempts": [a.to_json() if isinstance(a, Attempt) else a for a in (attempts or [])],
    }
    if error is not None:
        result["error"] = error
    return result


def assemble_thread(focal: dict, entries: list[dict], *, dropped: int = 0) -> tuple[list[dict], list[dict]]:
    """Order author-thread entries, dedupe by ID and record gaps from parent links."""
    author = focal.get("author") or {}
    author_id, author_handle = author.get("id"), (author.get("handle") or "").lower()

    def is_author(tweet: dict) -> bool:
        a = tweet.get("author") or {}
        if author_id and a.get("id"):
            return str(a["id"]) == str(author_id)
        return bool(author_handle) and (a.get("handle") or "").lower() == author_handle

    chain: list[dict] = []
    seen: set[str] = set()
    for tweet in [*entries, focal]:
        tid = tweet.get("id")
        if not tid or tid in seen or not is_author(tweet):
            continue
        seen.add(tid)
        chain.append(tweet)
    if focal.get("id") not in seen and is_author(focal):
        chain.append(focal)
    known = {t["id"] for t in chain}
    gaps: list[dict] = []
    if chain:
        parent = chain[0].get("parent_id")
        if parent and parent not in known:
            gaps.append({"after": None, "before": chain[0]["id"], "missing_parent": parent})
    for prev, cur in zip(chain, chain[1:]):
        parent = cur.get("parent_id")
        if parent and parent != prev["id"] and parent not in known:
            gaps.append({"after": prev["id"], "before": cur["id"], "missing_parent": parent})
    return chain, gaps
