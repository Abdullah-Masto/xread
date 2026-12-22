"""Input validation, canonical targets and opaque continuation tokens."""

from __future__ import annotations

import base64
import binascii
import json
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
ID_RE = re.compile(r"^[1-9][0-9]{0,19}$")
_URL_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com"}


class InputError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Target:
    kind: str  # post | profile | timeline | thread | article | articles | search
    handle: str | None = None
    post_id: str | None = None
    article_id: str | None = None
    user_id: str | None = None
    url: str | None = None
    author_hint: str | None = None


def parse_handle(text: str) -> str:
    if not isinstance(text, str):
        raise InputError("INVALID_HANDLE", "A handle must be text like @NASA.")
    handle = text.strip()
    if handle.startswith("@"):
        handle = handle[1:]
    if not HANDLE_RE.match(handle):
        raise InputError("INVALID_HANDLE", "Handles are 1-15 characters: letters, digits or underscore.")
    return handle


def parse_id(text: str, what: str = "ID") -> str:
    value = str(text).strip() if text is not None else ""
    if not ID_RE.match(value):
        raise InputError(f"INVALID_{what}", f"{what} must be a positive decimal number of 1-20 digits.")
    return value


def _parse_url(text: str) -> list[str]:
    if "%" in text or "\\" in text or any(ord(ch) < 32 for ch in text):
        raise InputError("INVALID_TARGET", "The link contains characters that are not allowed.")
    parts = urlsplit(text)
    if parts.scheme.lower() != "https":
        raise InputError("INVALID_TARGET", "Only https links are accepted.")
    if parts.username is not None or parts.password is not None or parts.port is not None:
        raise InputError("INVALID_TARGET", "Links with credentials or ports are not accepted.")
    host = (parts.hostname or "").lower()
    if host not in _URL_HOSTS:
        raise InputError("INVALID_TARGET", "Only x.com and twitter.com links are accepted.")
    raw_segments = parts.path.split("/")[1:]
    if raw_segments and raw_segments[-1] == "":
        raw_segments = raw_segments[:-1]
    if not raw_segments or any(seg == "" or seg in (".", "..") for seg in raw_segments):
        raise InputError("INVALID_TARGET", "The link path is not a recognized X profile, post or Article link.")
    return raw_segments


def _looks_like_url(text: str) -> bool:
    return "://" in text or text.lower().startswith(("x.com/", "twitter.com/", "www.x.com/", "www.twitter.com/"))


def _prepend_scheme(text: str) -> str:
    return text if "://" in text else "https://" + text


def _profile_from_handle(handle: str) -> Target:
    return Target(kind="profile", handle=handle, url=profile_url(handle))


def _parse_post_like(text: str, kind: str) -> Target:
    text = text.strip()
    if ID_RE.match(text):
        return Target(kind=kind, post_id=text)
    if not _looks_like_url(text):
        raise InputError("INVALID_TARGET", "Provide a post ID or an x.com post link.")
    segs = _parse_url(_prepend_scheme(text))
    if len(segs) == 3 and segs[0] == "i" and segs[1] == "status" and ID_RE.match(segs[2]):
        return Target(kind=kind, post_id=segs[2])
    if len(segs) == 3 and HANDLE_RE.match(segs[0]) and segs[1] == "status" and ID_RE.match(segs[2]):
        return Target(kind=kind, handle=segs[0], post_id=segs[2], url=status_url(segs[0], segs[2]))
    raise InputError("INVALID_TARGET", "That is not a recognized X post link.")


def parse_post_ref(text: str) -> Target:
    return _parse_post_like(text, "post")


def parse_thread_ref(text: str) -> Target:
    target = _parse_post_like(text, "thread")
    if not target.post_id:
        raise InputError("INVALID_TARGET", "Provide a post ID or an x.com post link.")
    return target


def parse_profile_ref(text: str) -> Target:
    text = text.strip()
    if not _looks_like_url(text):
        handle = parse_handle(text)
        return _profile_from_handle(handle)
    segs = _parse_url(_prepend_scheme(text))
    if len(segs) == 1 and HANDLE_RE.match(segs[0]):
        return _profile_from_handle(segs[0])
    raise InputError("INVALID_TARGET", "That is not a recognized X profile link.")


def parse_timeline_ref(text: str, *, user_id: str | None = None) -> Target:
    target = parse_profile_ref(text)
    if user_id is not None:
        target.user_id = parse_id(user_id, "USER_ID")
    target.kind = "timeline"
    return target


def parse_articles_ref(text: str) -> Target:
    target = parse_profile_ref(text)
    target.kind = "articles"
    return target


def parse_article_ref(text: str, *, author: str | None = None) -> Target:
    text = text.strip()
    hint = parse_handle(author) if author else None
    if ID_RE.match(text):
        # Could be a publishing post ID or (with --author) an internal Article ID.
        return Target(kind="article", post_id=text, author_hint=hint)
    if not _looks_like_url(text):
        raise InputError("INVALID_TARGET", "Provide a post ID, x.com Article link, or use --author with an internal ID.")
    segs = _parse_url(_prepend_scheme(text))
    if len(segs) == 3 and segs[0] == "i" and segs[1] == "article" and ID_RE.match(segs[2]):
        return Target(kind="article", article_id=segs[2], author_hint=hint)
    if len(segs) == 3 and HANDLE_RE.match(segs[0]) and segs[1] == "article" and ID_RE.match(segs[2]):
        return Target(kind="article", handle=segs[0], post_id=segs[2], author_hint=hint or segs[0],
                      url=article_url(segs[0], segs[2]))
    if len(segs) == 3 and HANDLE_RE.match(segs[0]) and segs[1] == "status" and ID_RE.match(segs[2]):
        return Target(kind="article", handle=segs[0], post_id=segs[2], author_hint=hint or segs[0],
                      url=status_url(segs[0], segs[2]))
    raise InputError("INVALID_TARGET", "That is not a recognized X Article link.")


def status_url(handle: str, post_id: str) -> str:
    return f"https://x.com/{handle}/status/{post_id}"


def article_url(handle: str, post_id: str) -> str:
    return f"https://x.com/{handle}/article/{post_id}"


def profile_url(handle: str) -> str:
    return f"https://x.com/{handle}"


def encode_cursor(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def decode_cursor(token: str) -> dict:
    try:
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,2048}", token):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    except (ValueError, binascii.Error, UnicodeDecodeError):
        raise InputError("INVALID_CURSOR", "The cursor is not a valid xread continuation token.")
    if not isinstance(data, dict) or data.get("v") != 1:
        raise InputError("INVALID_CURSOR", "The cursor is not a valid xread continuation token.")
    return data


def check_cursor(token: str, *, kind: str, handle: str, count: int | None = None, provider: str = "fx") -> dict:
    data = decode_cursor(token)
    cur = data.get("c")
    offset = data.get("o", 0)
    boundary = data.get("b")
    if (data.get("k") != kind or data.get("p") != provider
            or (data.get("h") or "").lower() != handle.lower()
            or (count is not None and data.get("n") != count)
            or "c" not in data or not (cur is None or (isinstance(cur, str) and cur != ""))
            or isinstance(offset, bool) or not isinstance(offset, int) or offset < 0
            or not (boundary is None or isinstance(boundary, str))):
        raise InputError("INVALID_CURSOR", "The cursor belongs to a different command, account or page size.")
    return data
