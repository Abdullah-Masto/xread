"""Render FxTwitter-style Article blocks (Draft.js-like) to Markdown."""

from __future__ import annotations

import re
from typing import Any

_SAFE_URL = re.compile(r"^https?://", re.I)
_MD_LINK = re.compile(r"\]\(([^)\s]+)")
_STYLE_ORDER = ("Code", "Strikethrough", "Bold", "Italic")
_STYLE_MARKERS = {
    "Code": ("`", "`"),
    "Strikethrough": ("~~", "~~"),
    "Bold": ("**", "**"),
    "Italic": ("*", "*"),
}
_HEADERS = {
    "header-one": "#",
    "header-two": "##",
    "header-three": "###",
    "header-four": "####",
    "header-five": "#####",
    "header-six": "######",
}
_HTML_OPEN = re.compile(r"<(?=[A-Za-z/!?])")


def safe_url(url: Any) -> str | None:
    """Return the URL only when it uses an allowed scheme."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    return url if _SAFE_URL.match(url) else None


def sanitize_markdown(text: str) -> str:
    """Neutralize raw HTML and unsafe link targets in provider-derived Markdown."""
    text = _HTML_OPEN.sub("&lt;", text)
    return _MD_LINK.sub(lambda m: "](%s" % (m.group(1) if _SAFE_URL.match(m.group(1)) else "#"), text)


def _clean(text: str) -> str:
    return "".join(ch for ch in text if ch in "\n\t" or ord(ch) >= 32).replace("\x7f", "")


def _alt_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        return "media"
    return value.replace("[", "(").replace("]", ")").replace("\n", " ").strip()


def _wrap_range(text: str, start: int, end: int, ranges: list[tuple[str, int, int, Any]], entities: dict[str, dict]) -> str:
    link_url = None
    styles: set[str] = set()
    for kind, s, e, value in ranges:
        if not (s <= start and end <= e):
            continue
        if kind == "link":
            url = safe_url(value)
            if url and (link_url is None or (e - s) >= link_url[1] - link_url[0]):
                link_url = (s, e, url)  # widest link wins; ties keep the first
        elif kind == "style":
            styles.add(value)
    seg = text[start:end]
    for style in reversed(_STYLE_ORDER):
        if style in styles:
            left, right = _STYLE_MARKERS[style]
            seg = f"{left}{seg}{right}"
    if link_url:
        seg = f"[{seg}]({link_url[2]})"
    return seg


def render_inline(block: dict, entities: dict[str, dict]) -> str:
    text = block.get("text") or ""
    n = len(text)
    if n == 0:
        return ""
    ranges: list[tuple[str, int, int, Any]] = []
    for r in block.get("inline_styles") or []:
        style = r.get("style")
        if style not in _STYLE_MARKERS:
            continue
        off = max(0, min(n, int(r.get("offset", 0))))
        end = min(n, off + max(0, int(r.get("length", 0))))
        if end > off:
            ranges.append(("style", off, end, style))
    for r in block.get("entity_ranges") or []:
        entity = entities.get(str(r.get("key")))
        if not entity or entity.get("type") not in ("LINK", "MENTION", "HASHTAG"):
            continue
        data = entity.get("data") or {}
        url = data.get("url") or data.get("href") or data.get("expanded_url")
        if not url and entity.get("type") == "MENTION" and data.get("screen_name"):
            url = f"https://x.com/{data['screen_name']}"
        if not url and entity.get("type") == "HASHTAG" and data.get("hashtag"):
            url = f"https://x.com/hashtag/{data['hashtag']}"
        if not safe_url(url):
            continue
        off = max(0, min(n, int(r.get("offset", 0))))
        end = min(n, off + max(0, int(r.get("length", 0))))
        if end > off:
            ranges.append(("link", off, end, url))
    if not ranges:
        return text
    points = sorted({0, n} | {r[1] for r in ranges} | {r[2] for r in ranges})
    return "".join(_wrap_range(text, a, b, ranges, entities) for a, b in zip(points, points[1:]) if b > a)


def _render_atomic(block: dict, entities: dict[str, dict], media_by_id: dict[str, dict]) -> str:
    parts: list[str] = []
    ranges = block.get("entity_ranges") or []
    for r in ranges:
        entity = entities.get(str(r.get("key")))
        if not entity:
            parts.append("_[missing embed]_")
            continue
        etype = entity.get("type")
        data = entity.get("data") or {}
        if etype == "DIVIDER":
            parts.append("---")
        elif etype == "MARKDOWN":
            md = data.get("markdown")
            parts.append(md if isinstance(md, str) and md.strip() else "_[missing embed]_")
        elif etype == "MEDIA":
            items = data.get("mediaItems") or []
            rendered = []
            for item in items:
                media = media_by_id.get(str(item.get("mediaId") or ""))
                url = safe_url(media.get("url")) if media else None
                if not url:
                    rendered.append("_[media unavailable]_")
                elif media.get("kind") in ("photo", "gif"):
                    rendered.append(f"![{_alt_text(media.get('alt'))}]({url})")
                else:
                    rendered.append(f"[video]({url})")
            parts.extend(rendered or ["_[missing embed]_"])
        else:
            md = data.get("markdown") or data.get("url")
            parts.append(md if isinstance(md, str) and md.strip() else "_[missing embed]_")
    if not parts:
        text = (block.get("text") or "").strip()
        parts.append(text if text else "_[missing embed]_")
    return "\n\n".join(parts)


def render_article_markdown(article: dict) -> str:
    """Render article blocks, entities and media in reading order."""
    entities = {str(e.get("key")): e for e in article.get("entities") or [] if isinstance(e, dict)}
    media_by_id = {str(m.get("id")): m for m in article.get("media") or [] if isinstance(m, dict) and m.get("id")}
    chunks: list[tuple[str, str]] = []  # (kind, text)
    for block in article.get("blocks") or []:
        btype = block.get("type") or "unstyled"
        depth = max(0, int(block.get("depth") or 0))
        if btype == "atomic":
            chunks.append(("atomic", _render_atomic(block, entities, media_by_id)))
        elif btype in _HEADERS:
            inline = render_inline(block, entities).strip()
            if inline:
                chunks.append(("header", f"{_HEADERS[btype]} {inline}"))
        elif btype == "blockquote":
            inline = render_inline(block, entities) or (block.get("text") or "")
            lines = [ln.strip() for ln in _clean(inline).split("\n")]
            chunks.append(("quote", "\n".join("> " + ln if ln else ">" for ln in lines)))
        elif btype == "unordered-list-item":
            chunks.append(("ul", f"{'  ' * depth}- {render_inline(block, entities).strip()}"))
        elif btype == "ordered-list-item":
            chunks.append(("ol", f"{'  ' * depth}1. {render_inline(block, entities).strip()}"))
        elif btype == "code-block":
            code = _clean(block.get("text") or "")
            chunks.append(("code", f"```\n{code}\n```"))
        else:
            inline = render_inline(block, entities).strip()
            if inline:
                chunks.append(("p", inline))
        # keep list items tight
    out = ""
    for i, (kind, text) in enumerate(chunks):
        if i == 0:
            out = text
        elif kind == "ul" and chunks[i - 1][0] == "ul":
            out += "\n" + text
        elif kind == "ol" and chunks[i - 1][0] == "ol":
            out += "\n" + text
        else:
            out += "\n\n" + text
    return out.strip()
