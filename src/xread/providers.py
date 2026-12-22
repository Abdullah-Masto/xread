"""Provider adapters: endpoint construction, response parsing and normalization."""

from __future__ import annotations

import html
import json
import re
from typing import Any, Callable
from urllib.parse import quote, urlsplit

from .article_md import render_article_markdown, safe_url
from .models import Attempt, as_int, as_str, epoch_to_iso, make_page, media_item, norm_date, sparse_author
from .targets import HANDLE_RE, article_url, profile_url, status_url
from .transport import Ctx, Transport, TransportFailure

FX = "https://api.fxtwitter.com/2"
VX = "https://api.vxtwitter.com"
JINA = "https://r.jina.ai/"
DEFUDDLE = "https://defuddle.md/"
PUBLISH = "https://publish.x.com/oembed"
SYNDICATION = "https://syndication.twitter.com/srv/timeline-profile/user-id"

JSON_ACCEPT = "application/json"
TEXT_ACCEPT = "text/plain"
MD_ACCEPT = "text/markdown, text/plain;q=0.8"
HTML_ACCEPT = "text/html"


class _Reject(Exception):
    def __init__(self, outcome: str = "malformed", warning: str | None = None):
        super().__init__(outcome)
        self.outcome = outcome
        self.warning = warning


def _run(provider: str, transport: Transport, ctx: Ctx, url: str, *, accept: str,
         parse: Callable[[Any], Attempt]) -> Attempt:
    try:
        resp = transport.get(url, accept=accept, ctx=ctx, provider=provider)
    except TransportFailure as exc:
        return Attempt(provider, exc.outcome)
    if resp.status != 200:
        if resp.status in (400, 404, 410, 422):
            outcome = "miss"
        elif resp.status in (500, 502, 503, 504):
            outcome = "unstable"
        elif 300 <= resp.status < 400:
            outcome = "redirect"
        else:
            outcome = "failed"
        return Attempt(provider, outcome, resp.status)
    try:
        return parse(resp)
    except _Reject as exc:
        return Attempt(provider, exc.outcome, resp.status, warnings=[exc.warning] if exc.warning else [])
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        return Attempt(provider, "malformed", resp.status)


def _substantive(tweet: dict | None) -> bool:
    return bool(tweet and (tweet.get("text", "").strip() or tweet.get("media") or tweet.get("article")))


# ---------------------------------------------------------------------------
# FxTwitter v2 mapping
# ---------------------------------------------------------------------------

def map_fx_user(u: Any) -> dict | None:
    if not isinstance(u, dict):
        return None
    handle = u.get("screen_name")
    if not isinstance(handle, str) or not HANDLE_RE.match(handle):
        return None
    return {
        "id": as_str(u.get("id")),
        "handle": handle,
        "name": as_str(u.get("name")),
        "bio": u.get("description") if isinstance(u.get("description"), str) else None,
        "avatar_url": safe_url(u.get("avatar_url")),
        "location": as_str(u.get("location")),
        "joined_at": norm_date(u.get("joined")),
        "followers": as_int(u.get("followers")),
        "following": as_int(u.get("following")),
        "post_count": as_int(u.get("statuses")),
        "url": profile_url(handle),
    }


def map_fx_media_list(media: Any) -> list[dict]:
    out: list[dict] = []
    if not isinstance(media, dict):
        return out
    items = media.get("all")
    if not isinstance(items, list):
        items = [*(media.get("photos") or []), *(media.get("videos") or [])]
    for m in items:
        if not isinstance(m, dict):
            continue
        typ = m.get("type")
        if typ in ("photo", "gif"):
            url = safe_url(m.get("url"))
            if not url:
                continue
            out.append(media_item(id=as_str(m.get("id")), kind="photo" if typ == "photo" else "gif", url=url,
                                  thumbnail_url=url, alt=m.get("altText") if isinstance(m.get("altText"), str) else None,
                                  width=as_int(m.get("width")), height=as_int(m.get("height"))))
        else:
            url = safe_url(m.get("url"))
            if not url:
                continue
            variants = []
            for f in m.get("formats") or []:
                if not isinstance(f, dict):
                    continue
                vurl = safe_url(f.get("url"))
                if not vurl:
                    continue
                container = f.get("container")
                mime = {"mp4": "video/mp4", "webm": "video/webm", "m3u8": "application/vnd.apple.mpegurl"}.get(container)
                variants.append({"url": vurl, "mime_type": mime, "bitrate": as_int(f.get("bitrate"))})
            duration = m.get("duration")
            out.append(media_item(id=as_str(m.get("id")), kind="gif" if typ == "gif" else "video", url=url,
                                  thumbnail_url=safe_url(m.get("thumbnail_url")), width=as_int(m.get("width")),
                                  height=as_int(m.get("height")),
                                  duration_seconds=float(duration) if isinstance(duration, (int, float)) and not isinstance(duration, bool) else None,
                                  variants=variants))
    ext = media.get("external")
    if isinstance(ext, dict) and safe_url(ext.get("url")):
        out.append(media_item(kind="external", url=safe_url(ext.get("url")),
                              thumbnail_url=safe_url(ext.get("thumbnail_url")),
                              width=as_int(ext.get("width")), height=as_int(ext.get("height"))))
    return out


def map_fx_article_media_entity(m: Any) -> dict | None:
    if not isinstance(m, dict):
        return None
    info = m.get("media_info")
    if not isinstance(info, dict):
        return None
    mid = as_str(m.get("media_id")) or as_str(m.get("id"))
    typename = str(info.get("__typename") or "")
    alt = info.get("ext_alt_text") if isinstance(info.get("ext_alt_text"), str) else None
    if typename == "ApiImage":
        url = safe_url(info.get("original_img_url"))
        if not url:
            return None
        return media_item(id=mid, kind="photo", url=url, thumbnail_url=url, alt=alt,
                          width=as_int(info.get("original_img_width")),
                          height=as_int(info.get("original_img_height")))
    url = (safe_url(info.get("media_url_https")) or safe_url(info.get("media_url"))
           or safe_url(info.get("url")))
    if not url:
        return None
    variants = []
    vinfo = info.get("video_info") if isinstance(info.get("video_info"), dict) else {}
    for v in vinfo.get("variants") or []:
        if isinstance(v, dict) and safe_url(v.get("url")):
            variants.append({"url": safe_url(v.get("url")),
                             "mime_type": v.get("content_type") if isinstance(v.get("content_type"), str) else None,
                             "bitrate": as_int(v.get("bitrate"))})
    dur = vinfo.get("duration_millis")
    oi = info.get("original_info") if isinstance(info.get("original_info"), dict) else {}
    kind = "gif" if ("Gif" in typename or info.get("type") == "animated_gif") else "video"
    return media_item(id=mid, kind=kind, url=url, thumbnail_url=url if kind == "gif" else None, alt=alt,
                      width=as_int(oi.get("width")), height=as_int(oi.get("height")),
                      duration_seconds=(float(dur) / 1000.0) if isinstance(dur, (int, float)) and not isinstance(dur, bool) else None,
                      variants=variants)


def map_fx_article(art: Any, post_id: str, author: dict) -> dict | None:
    if not isinstance(art, dict):
        return None
    content = art.get("content") if isinstance(art.get("content"), dict) else {}
    blocks = []
    for b in content.get("blocks") or []:
        if not isinstance(b, dict):
            continue
        data = b.get("data") if isinstance(b.get("data"), dict) else {}
        blocks.append({
            "type": as_str(b.get("type")) or "unstyled",
            "text": b.get("text") if isinstance(b.get("text"), str) else "",
            "depth": as_int(data.get("depth")) or 0,
            "inline_styles": [{"offset": int(r.get("offset", 0)), "length": int(r.get("length", 0)),
                               "style": str(r.get("style", ""))}
                              for r in (b.get("inlineStyleRanges") or []) if isinstance(r, dict)],
            "entity_ranges": [{"key": r.get("key"), "offset": int(r.get("offset", 0)),
                               "length": int(r.get("length", 0))}
                              for r in (b.get("entityRanges") or []) if isinstance(r, dict)],
        })
    entities = []
    for e in content.get("entityMap") or []:
        if not isinstance(e, dict):
            continue
        value = e.get("value") if isinstance(e.get("value"), dict) else {}
        entities.append({"key": str(e.get("key")), "type": as_str(value.get("type")) or "UNKNOWN",
                         "data": value.get("data") if isinstance(value.get("data"), dict) else {}})
    media = [m for m in (map_fx_article_media_entity(x) for x in (art.get("media_entities") or [])) if m]
    cover = map_fx_article_media_entity(art.get("cover_media")) if isinstance(art.get("cover_media"), dict) else None
    handle = author.get("handle") if isinstance(author, dict) else None
    article = {
        "post_id": post_id,
        "article_id": as_str(art.get("id")),
        "author": author if isinstance(author, dict) else sparse_author(None),
        "url": article_url(handle, post_id) if handle else None,
        "title": as_str(art.get("title")),
        "preview": art.get("preview_text") if isinstance(art.get("preview_text"), str) else None,
        "cover": cover,
        "blocks": blocks,
        "entities": entities,
        "media": media,
        "markdown": None,
        "body_kind": "structured" if blocks else "preview",
    }
    if blocks:
        article["markdown"] = render_article_markdown(article)
    return article


def map_fx_tweet(s: Any) -> dict | None:
    if not isinstance(s, dict) or s.get("type") == "tombstone":
        return None
    tid = as_str(s.get("id"))
    if not tid:
        return None
    raw_author = s.get("author")
    author = map_fx_user(raw_author)
    if author is None:
        if isinstance(raw_author, dict):
            h = raw_author.get("screen_name")
            author = sparse_author(h if isinstance(h, str) and HANDLE_RE.match(h) else None,
                                   name=as_str(raw_author.get("name")))
        else:
            author = sparse_author(None)
    text = s.get("text") if isinstance(s.get("text"), str) else ""
    replying = s.get("replying_to") if isinstance(s.get("replying_to"), dict) else None
    quote = s.get("quote") if isinstance(s.get("quote"), dict) else None
    reposted = s.get("reposted_by") if isinstance(s.get("reposted_by"), dict) else None
    article = map_fx_article(s.get("article"), tid, author) if isinstance(s.get("article"), dict) else None
    return {
        "id": tid,
        "url": status_url(author["handle"], tid) if author.get("handle") else safe_url(s.get("url")),
        "author": author,
        "created_at": norm_date(s.get("created_at")) or epoch_to_iso(s.get("created_timestamp")),
        "text": text,
        "is_note": bool(s.get("is_note_tweet")),
        "parent_id": as_str(replying.get("status")) if replying else None,
        "conversation_id": as_str(s.get("conversation_id")) or as_str(s.get("conversationID")),
        "reposted_by": ({"id": as_str(reposted.get("id")), "handle": as_str(reposted.get("screen_name")),
                         "name": as_str(reposted.get("name"))} if reposted else None),
        "quoted_id": as_str(quote.get("id")) if quote and quote.get("type") != "tombstone" else None,
        "media": map_fx_media_list(s.get("media")),
        "article": article,
        "sensitive": bool(s.get("possibly_sensitive")),
        "text_quality": "full" if text else "empty",
    }


def fetch_fx_status(transport: Transport, ctx: Ctx, post_id: str) -> Attempt:
    provider = "fx"

    def parse(resp):
        data = resp.json()
        if not isinstance(data, dict):
            raise _Reject()
        status = data.get("status")
        if isinstance(status, dict) and status.get("type") == "tombstone":
            raise _Reject("removed")
        tw = map_fx_tweet(status)
        if not tw or tw["id"] != post_id or not _substantive(tw):
            raise _Reject()
        return Attempt(provider, "ok", resp.status, data=tw, coverage="post", canonical_url=tw["url"])

    return _run(provider, transport, ctx, f"{FX}/status/{post_id}", accept=JSON_ACCEPT, parse=parse)


def fetch_fx_profile(transport: Transport, ctx: Ctx, handle: str) -> Attempt:
    provider = "fx"

    def parse(resp):
        data = resp.json()
        user = map_fx_user(data.get("user") if isinstance(data, dict) else None)
        if not user or not user["id"] or user["handle"].lower() != handle.lower():
            raise _Reject()
        return Attempt(provider, "ok", resp.status, data=user, coverage="profile", canonical_url=user["url"])

    return _run(provider, transport, ctx, f"{FX}/profile/{handle}", accept=JSON_ACCEPT, parse=parse)


def fetch_fx_timeline(transport: Transport, ctx: Ctx, handle: str, count: int, cursor: str | None = None) -> Attempt:
    provider = "fx"
    url = f"{FX}/profile/{handle}/statuses?count={int(count)}"
    if cursor:
        url += "&cursor=" + quote(cursor, safe="")

    def parse(resp):
        data = resp.json()
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise _Reject()
        items: list[dict] = []
        seen: set[str] = set()
        grouped_truncated = False
        for entry in data["results"]:
            if not isinstance(entry, dict):
                continue
            if isinstance(entry.get("statuses"), list) or entry.get("type") == "thread":
                if entry.get("truncated"):
                    grouped_truncated = True
                candidates = entry.get("statuses") or []
            else:
                candidates = [entry]
            for raw in candidates:
                tw = map_fx_tweet(raw)
                if tw and _substantive(tw) and tw["id"] not in seen:
                    seen.add(tw["id"])
                    items.append(tw)
        if not items:
            raise _Reject("miss")
        cursor_obj = data.get("cursor") if isinstance(data.get("cursor"), dict) else {}
        warnings = ["GROUPED_THREADS_TRUNCATED"] if grouped_truncated else []
        return Attempt(provider, "ok", resp.status, warnings=warnings,
                       data={"items": items, "bottom": as_str(cursor_obj.get("bottom"))},
                       coverage="snapshot", canonical_url=profile_url(handle))

    return _run(provider, transport, ctx, url, accept=JSON_ACCEPT, parse=parse)


def map_fx_article_index_entry(entry: Any, handle: str) -> dict | None:
    if not isinstance(entry, dict):
        return None
    art = entry.get("article") if isinstance(entry.get("article"), dict) else {}
    post_id, article_id = as_str(entry.get("id")), as_str(art.get("id"))
    if not post_id or not article_id or not post_id.isdigit() or not article_id.isdigit():
        return None
    author = sparse_author(handle)
    cover = map_fx_article_media_entity(art.get("cover_media")) if isinstance(art.get("cover_media"), dict) else None
    return {
        "post_id": post_id,
        "article_id": article_id,
        "author": author,
        "url": article_url(handle, post_id),
        "title": as_str(art.get("title")),
        "preview": art.get("preview_text") if isinstance(art.get("preview_text"), str) else None,
        "cover": cover,
        "blocks": [],
        "entities": [],
        "media": [],
        "markdown": None,
        "body_kind": "preview",
    }


def fetch_fx_articles(transport: Transport, ctx: Ctx, handle: str, count: int, cursor: str | None = None) -> Attempt:
    provider = "fx"
    url = f"{FX}/profile/{handle}/articles?count={int(count)}"
    if cursor:
        url += "&cursor=" + quote(cursor, safe="")

    def parse(resp):
        data = resp.json()
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise _Reject()
        items = []
        seen: set[str] = set()
        for entry in data["results"]:
            art = map_fx_article_index_entry(entry, handle)
            if art and art["post_id"] not in seen:
                seen.add(art["post_id"])
                items.append(art)
        if not items:
            raise _Reject("miss")
        cursor_obj = data.get("cursor") if isinstance(data.get("cursor"), dict) else {}
        return Attempt(provider, "ok", resp.status, data={"items": items, "bottom": as_str(cursor_obj.get("bottom"))},
                       coverage="preview", canonical_url=profile_url(handle))

    return _run(provider, transport, ctx, url, accept=JSON_ACCEPT, parse=parse)


def fetch_fx_thread(transport: Transport, ctx: Ctx, post_id: str) -> Attempt:
    provider = "fx"

    def parse(resp):
        data = resp.json()
        if not isinstance(data, dict):
            raise _Reject()
        status_raw = data.get("status")
        if isinstance(status_raw, dict) and status_raw.get("type") == "tombstone":
            raise _Reject("removed")
        focal = map_fx_tweet(status_raw)
        if not focal or focal["id"] != post_id:
            raise _Reject()
        entries = []
        for raw in data.get("thread") or []:
            tw = map_fx_tweet(raw)
            if tw and _substantive(tw):
                entries.append(tw)
        if not _substantive(focal) and not entries:
            raise _Reject()
        return Attempt(provider, "ok", resp.status, data={"focal": focal, "entries": entries},
                       coverage="author_chain", canonical_url=focal["url"])

    return _run(provider, transport, ctx, f"{FX}/thread/{post_id}", accept=JSON_ACCEPT, parse=parse)


# ---------------------------------------------------------------------------
# VxTwitter mapping
# ---------------------------------------------------------------------------

def fetch_vx_status(transport: Transport, ctx: Ctx, post_id: str) -> Attempt:
    provider = "vx"

    def parse(resp):
        d = resp.json()
        if not isinstance(d, dict) or as_str(d.get("tweetID")) != post_id:
            raise _Reject()
        handle = d.get("user_screen_name")
        handle = handle if isinstance(handle, str) and HANDLE_RE.match(handle) else None
        author = sparse_author(handle, name=as_str(d.get("user_name")),
                               avatar_url=safe_url(d.get("user_profile_image_url")))
        media = []
        for m in d.get("media_extended") or []:
            if not isinstance(m, dict) or not safe_url(m.get("url")):
                continue
            size = m.get("size") if isinstance(m.get("size"), dict) else {}
            kind = {"image": "photo", "video": "video", "gif": "gif"}.get(m.get("type"), "photo")
            media.append(media_item(id=as_str(m.get("id_str")), kind=kind, url=safe_url(m.get("url")),
                                    thumbnail_url=safe_url(m.get("thumbnail_url")),
                                    alt=m.get("altText") if isinstance(m.get("altText"), str) else None,
                                    width=as_int(size.get("width")), height=as_int(size.get("height"))))
        text = d.get("text") if isinstance(d.get("text"), str) else ""
        article = None
        art = d.get("article")
        if isinstance(art, dict):
            aid = None
            match = re.search(r"x\.com/i/article/([1-9][0-9]{0,19})", text or "")
            if match:
                aid = match.group(1)
            img = safe_url(art.get("image"))
            article = {
                "post_id": post_id,
                "article_id": aid,
                "author": author,
                "url": article_url(handle, post_id) if handle else None,
                "title": as_str(art.get("title")),
                "preview": art.get("preview_text") if isinstance(art.get("preview_text"), str) else None,
                "cover": media_item(kind="photo", url=img, thumbnail_url=img) if img else None,
                "blocks": [],
                "entities": [],
                "media": [],
                "markdown": None,
                "body_kind": "preview",
            }
        qrt = d.get("qrt") if isinstance(d.get("qrt"), dict) else None
        tweet = {
            "id": post_id,
            "url": status_url(handle, post_id) if handle else safe_url(d.get("tweetURL")),
            "author": author,
            "created_at": epoch_to_iso(d.get("date_epoch")) or norm_date(d.get("date")),
            "text": text,
            "is_note": len(text) > 280,
            "parent_id": as_str(d.get("replyingToID")),
            "conversation_id": as_str(d.get("conversationID")),
            "reposted_by": None,
            "quoted_id": as_str(qrt.get("tweetID")) if qrt else None,
            "media": media,
            "article": article,
            "sensitive": bool(d.get("possibly_sensitive")),
            "text_quality": "full" if text else "empty",
        }
        if not _substantive(tweet):
            raise _Reject()
        return Attempt(provider, "ok", resp.status, data=tweet, coverage="post", canonical_url=tweet["url"],
                       source_as_of=epoch_to_iso(d.get("fetched_on")))

    return _run(provider, transport, ctx, f"{VX}/status/{post_id}", accept=JSON_ACCEPT, parse=parse)


def fetch_vx_profile(transport: Transport, ctx: Ctx, handle: str) -> Attempt:
    provider = "vx"

    def parse(resp):
        d = resp.json()
        if not isinstance(d, dict):
            raise _Reject()
        screen = d.get("screen_name")
        if not isinstance(screen, str) or screen.lower() != handle.lower():
            raise _Reject()
        uid = as_str(d.get("id"))
        if not uid:
            raise _Reject()
        user = {
            "id": uid,
            "handle": screen,
            "name": as_str(d.get("name")),
            "bio": d.get("description") if isinstance(d.get("description"), str) else None,
            "avatar_url": safe_url(d.get("profile_image_url")),
            "location": as_str(d.get("location")),
            "joined_at": norm_date(d.get("created_at")),
            "followers": as_int(d.get("followers_count")),
            "following": as_int(d.get("following_count")),
            "post_count": as_int(d.get("tweet_count")),
            "url": profile_url(screen),
        }
        return Attempt(provider, "ok", resp.status, data=user, coverage="profile", canonical_url=user["url"],
                       source_as_of=epoch_to_iso(d.get("fetched_on")))

    return _run(provider, transport, ctx, f"{VX}/{handle}", accept=JSON_ACCEPT, parse=parse)


# ---------------------------------------------------------------------------
# Readers: Jina Reader and Defuddle
# ---------------------------------------------------------------------------

_BAD_PAGE = re.compile(
    r"(hmm\.{0,3}\s*this page (doesn't|does not) exist|this post is unavailable|something went wrong|"
    r"javascript is not available|enable javascript|sign in to x|join x today|log in to x|"
    r"this account (doesn't|does not) exist|page not found|content unavailable)", re.I)
_LOGIN_ONLY = re.compile(r"^\[?(log in|sign up)\]?\(https://x\.com/i/jf/onboarding", re.I)
_STOP_LINE = re.compile(
    r"^(##\s+(Conversation|Replies|Discover more|Related)|More on X|What.s happening|Trending now|"
    r"Terms of Service|Privacy Policy|Who to follow)", re.I)


def _plain_length(md: str) -> int:
    plain = re.sub(r"https?://\S+", "", md)
    plain = re.sub(r"[#*_>`\[\]()!\-|:\s]", "", plain)
    return len(plain)


def _relevant_url(url: str | None, handle: str, kind: str, ident: str) -> bool:
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() != "https" or host not in ("x.com", "www.x.com", "twitter.com", "www.twitter.com"):
        return False
    segs = [s for s in parts.path.split("/") if s]
    return (len(segs) == 3 and segs[0].lower() == handle.lower() and segs[1].lower() == kind
            and segs[2] == ident and segs[2].isdigit())


def _reader_clean(body: str) -> str:
    kept: list[str] = []
    for line in body.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = line.strip()
        if kept and _STOP_LINE.match(stripped):
            break
        if _LOGIN_ONLY.match(stripped):
            continue
        if stripped in ("## Post", "## Conversation", "## Replies", "## Discover more", "[](https://x.com/)"):
            continue
        kept.append(line.rstrip())
    while kept and not kept[0].strip():
        kept.pop(0)
    while kept and not kept[-1].strip():
        kept.pop()
    text = "\n".join(kept)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _jina_parts(text: str) -> tuple[str | None, str | None, str | None, str]:
    marker = "Markdown Content:"
    idx = text.find(marker)
    if idx < 0:
        raise _Reject("malformed")
    header, body = text[:idx], text[idx + len(marker):].lstrip("\n")
    title = source = published = None
    for line in header.splitlines():
        if line.startswith("Title:"):
            title = line[6:].strip() or None
        elif line.startswith("URL Source:"):
            source = line[11:].strip() or None
        elif line.startswith("Published Time:"):
            published = line[15:].strip() or None
    return title, source, published, body


def _title_author(title: str | None, handle: str) -> tuple[str | None, str | None]:
    if title:
        m = re.match(r"^(.+?)\s+\(@([A-Za-z0-9_]{1,15})\)\s+on\s+X", title)
        if m:
            return m.group(1).strip(), m.group(2)
    return None, None


def fetch_jina(transport: Transport, ctx: Ctx, handle: str, post_id: str, *, article: bool) -> Attempt:
    provider = "jina"
    kind = "article" if article else "status"
    x_url = f"https://x.com/{handle}/{kind}/{post_id}"

    def parse(resp):
        title, source, published, body = _jina_parts(resp.text())
        if not _relevant_url(source, handle, kind, post_id):
            raise _Reject()
        cleaned = _reader_clean(body)
        if not cleaned or (_BAD_PAGE.search(cleaned[:600]) and _plain_length(cleaned) < 300):
            raise _Reject("miss")
        name, _ = _title_author(title, handle)
        author = sparse_author(handle, name=name)
        if article:
            if not title or _plain_length(cleaned) < 250:
                raise _Reject("miss")
            return Attempt(provider, "ok", resp.status, warnings=["READER_EXTRACTED"], coverage="body",
                           canonical_url=article_url(handle, post_id),
                           data={"post_id": post_id, "article_id": None, "author": author,
                                 "url": article_url(handle, post_id), "title": title, "preview": None,
                                 "cover": None, "blocks": [], "entities": [], "media": [],
                                 "markdown": cleaned, "body_kind": "reader"})
        if _plain_length(cleaned) < 1:
            raise _Reject("miss")
        return Attempt(provider, "ok", resp.status, warnings=["READER_EXTRACTED"], coverage="post",
                       canonical_url=status_url(handle, post_id),
                       data={"id": post_id, "url": status_url(handle, post_id), "author": author,
                             "created_at": norm_date(published), "text": cleaned,
                             "is_note": len(cleaned) > 280, "parent_id": None, "conversation_id": None,
                             "reposted_by": None, "quoted_id": None, "media": [], "article": None,
                             "sensitive": False, "text_quality": "reader"})

    return _run(provider, transport, ctx, JINA + x_url, accept=TEXT_ACCEPT, parse=parse)


def _defuddle_parts(text: str) -> tuple[dict[str, str], str]:
    fm: dict[str, str] = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if m:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            fm[k.strip().lower()] = v.replace('\\"', '"').replace("\\\\", "\\")
    return fm, body.strip()


def fetch_defuddle(transport: Transport, ctx: Ctx, handle: str, post_id: str, *, article: bool) -> Attempt:
    provider = "defuddle"
    kind = "article" if article else "status"
    x_url = f"https://x.com/{handle}/{kind}/{post_id}"

    def parse(resp):
        fm, body = _defuddle_parts(resp.text())
        source = fm.get("source")
        if not _relevant_url(source, handle, kind, post_id):
            raise _Reject()
        if not body or (_BAD_PAGE.search(body[:600]) and _plain_length(body) < 300):
            raise _Reject("miss")
        fm_author = (fm.get("author") or "").strip().lstrip("@")
        if fm_author and fm_author.lower() != handle.lower():
            raise _Reject()
        author = sparse_author(handle)
        if article:
            title = fm.get("title") or None
            if not title or _plain_length(body) < 250:
                raise _Reject("miss")
            return Attempt(provider, "ok", resp.status, warnings=["READER_EXTRACTED"], coverage="body",
                           canonical_url=article_url(handle, post_id),
                           data={"post_id": post_id, "article_id": None, "author": author,
                                 "url": article_url(handle, post_id), "title": title, "preview": None,
                                 "cover": None, "blocks": [], "entities": [], "media": [],
                                 "markdown": body, "body_kind": "reader"})
        if _plain_length(body) < 1:
            raise _Reject("miss")
        return Attempt(provider, "ok", resp.status, warnings=["READER_EXTRACTED"], coverage="post",
                       canonical_url=status_url(handle, post_id),
                       data={"id": post_id, "url": status_url(handle, post_id), "author": author,
                             "created_at": norm_date(fm.get("published")), "text": body,
                             "is_note": len(body) > 280, "parent_id": None, "conversation_id": None,
                             "reposted_by": None, "quoted_id": None, "media": [], "article": None,
                             "sensitive": False, "text_quality": "reader"})

    return _run(provider, transport, ctx, DEFUDDLE + x_url, accept=MD_ACCEPT, parse=parse)


# ---------------------------------------------------------------------------
# Official embed and optional syndication widget
# ---------------------------------------------------------------------------

def fetch_publish_post(transport: Transport, ctx: Ctx, handle: str, post_id: str) -> Attempt:
    provider = "publish"
    url = PUBLISH + "?url=" + quote(status_url(handle, post_id), safe="") + "&omit_script=true"

    def parse(resp):
        d = resp.json()
        if not isinstance(d, dict) or not _relevant_url(d.get("url"), handle, "status", post_id):
            raise _Reject()
        html_text = d.get("html")
        if not isinstance(html_text, str):
            raise _Reject()
        m = re.search(r"<p[^>]*>(.*?)</p>", html_text, re.S)
        if not m:
            raise _Reject()
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        if not text:
            raise _Reject()
        author_url = d.get("author_url")
        author_handle = None
        if isinstance(author_url, str):
            segs = [s for s in urlsplit(author_url).path.split("/") if s]
            if len(segs) == 1 and HANDLE_RE.match(segs[0]):
                author_handle = segs[0]
        author = sparse_author(author_handle or handle,
                               name=as_str(d.get("author_name")),
                               url=safe_url(author_url) or profile_url(handle))
        tweet = {"id": post_id, "url": status_url(handle, post_id), "author": author, "created_at": None,
                 "text": text, "is_note": False, "parent_id": None, "conversation_id": None,
                 "reposted_by": None, "quoted_id": None, "media": [], "article": None,
                 "sensitive": False, "text_quality": "excerpt"}
        return Attempt(provider, "ok", resp.status, warnings=["EXCERPT_ONLY"], data=tweet, coverage="excerpt",
                       canonical_url=status_url(handle, post_id))

    return _run(provider, transport, ctx, url, accept=JSON_ACCEPT, parse=parse)


def map_syndication_tweet(t: Any) -> dict | None:
    if not isinstance(t, dict):
        return None
    tid = as_str(t.get("id_str")) or as_str(t.get("id"))
    if not tid or not tid.isdigit():
        return None
    u = t.get("user") if isinstance(t.get("user"), dict) else {}
    handle = u.get("screen_name")
    handle = handle if isinstance(handle, str) and HANDLE_RE.match(handle) else None
    author = sparse_author(handle, name=as_str(u.get("name")),
                           author_id=as_str(u.get("id_str")) or as_str(u.get("id")),
                           avatar_url=safe_url(u.get("profile_image_url_https")))
    text = t.get("full_text") if isinstance(t.get("full_text"), str) else (
        t.get("text") if isinstance(t.get("text"), str) else "")
    media = []
    ents = t.get("entities") if isinstance(t.get("entities"), dict) else {}
    for m in ents.get("media") or []:
        if not isinstance(m, dict) or not safe_url(m.get("media_url_https")):
            continue
        sizes = m.get("sizes") if isinstance(m.get("sizes"), dict) else {}
        size = sizes.get("large") if isinstance(sizes.get("large"), dict) else {}
        kind = {"photo": "photo", "video": "video", "animated_gif": "gif"}.get(m.get("type"), "photo")
        media.append(media_item(id=as_str(m.get("id_str")), kind=kind, url=safe_url(m.get("media_url_https")),
                                thumbnail_url=safe_url(m.get("media_url_https")),
                                alt=m.get("ext_alt_text") if isinstance(m.get("ext_alt_text"), str) else None,
                                width=as_int(size.get("w")), height=as_int(size.get("h"))))
    quality = "truncated" if text.rstrip().endswith("…") else ("full" if text else "empty")
    return {
        "id": tid,
        "url": status_url(handle, tid) if handle else None,
        "author": author,
        "created_at": norm_date(t.get("created_at")),
        "text": text,
        "is_note": False,
        "parent_id": as_str(t.get("in_reply_to_status_id_str")),
        "conversation_id": as_str(t.get("conversation_id_str")),
        "reposted_by": None,
        "quoted_id": as_str((t.get("quoted_status") or {}).get("id_str")) if isinstance(t.get("quoted_status"), dict) else None,
        "media": media,
        "article": None,
        "sensitive": bool(t.get("possibly_sensitive")),
        "text_quality": quality,
    }


def fetch_syndication_timeline(transport: Transport, ctx: Ctx, handle: str, user_id: str, limit: int) -> Attempt:
    provider = "syndication"

    def parse(resp):
        html_text = resp.text()
        m = re.search(r"<script[^>]*\bid=[\"']__NEXT_DATA__[\"'][^>]*>(.*?)</script>", html_text, re.S)
        if not m:
            raise _Reject()
        data = json.loads(m.group(1))
        props = data.get("props") if isinstance(data, dict) else None
        pp = props.get("pageProps") if isinstance(props, dict) else None
        if not isinstance(pp, dict):
            raise _Reject()
        owner = as_str(pp.get("userId"))
        if owner is not None and owner != user_id:
            raise _Reject()
        timeline = pp.get("timeline") if isinstance(pp.get("timeline"), dict) else {}
        entries = timeline.get("entries") if isinstance(timeline.get("entries"), list) else []
        if not entries:
            raise _Reject("miss")
        items, seen = [], set()
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            content = entry.get("content") if isinstance(entry.get("content"), dict) else {}
            tw = map_syndication_tweet(content.get("tweet"))
            if tw and tw["id"] not in seen:
                seen.add(tw["id"])
                items.append(tw)
        if not items:
            raise _Reject()
        if owner is None and not any((t["author"] or {}).get("id") == user_id for t in items):
            raise _Reject()  # account context could not be verified
        warnings = ["TEXT_MAY_BE_TRUNCATED", "NO_PAGINATION"]
        if len(items) > limit:
            warnings.append("PAGE_TRUNCATED")
        page = make_page(items[:limit], next_cursor=None, gaps=[])
        return Attempt(provider, "ok", resp.status, warnings=warnings, data=page, coverage="snapshot",
                       canonical_url=profile_url(handle))

    return _run(provider, transport, ctx, f"{SYNDICATION}/{user_id}", accept=HTML_ACCEPT, parse=parse)
