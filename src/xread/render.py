"""Text, Markdown and JSON presentation for normalized results."""

from __future__ import annotations

import json
import re
from typing import Any

from .article_md import sanitize_markdown

_ESC = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")

_EXIT2_CODES = {"UNSUPPORTED_ANONYMOUS_SEARCH", "NEED_AUTHOR_OR_POST_URL", "NO_ARTICLE_ON_POST",
                "CAPABILITY_DISABLED", "INVALID_CURSOR"}
_EXIT5_CODES = {"RATE_LIMITED", "ACCESS_RESTRICTED", "POLICY_DENIED"}


def exit_code_for(result: dict) -> int:
    state = result.get("state")
    if state == "ok":
        return 0
    if state == "partial":
        return 3
    code = (result.get("error") or {}).get("code")
    if code in _EXIT2_CODES:
        return 2
    if code in _EXIT5_CODES:
        return 5
    return 4


def clean_text(value: Any) -> str:
    """Strip terminal control sequences and control characters from untrusted text."""
    if not isinstance(value, str):
        return ""
    return _CTRL.sub("", _ESC.sub("", value)).replace("\r\n", "\n").replace("\r", "\n")


def _dt(iso: str | None) -> str:
    if not iso:
        return "date unknown"
    return f"{iso[:10]} {iso[11:16]} UTC" if len(iso) >= 16 else iso


def _author_label(author: dict | None) -> str:
    author = author or {}
    name, handle = clean_text(author.get("name")).strip(), author.get("handle")
    if name and handle:
        return f"{name} (@{handle})"
    if handle:
        return f"@{handle}"
    return name or "unknown author"


def _md_safe(value: Any) -> str:
    """Untrusted inline text made safe for Markdown/HTML output."""
    return sanitize_markdown(clean_text(value)).replace("\n", " ").strip()


def _attempts_line(result: dict) -> str:
    parts = []
    for a in result.get("attempts") or []:
        text = f"{a.get('provider')}={a.get('outcome')}"
        if a.get("status") is not None:
            text += f"({a.get('status')})"
        parts.append(text)
    return ", ".join(parts)


def _media_lines(media: list[dict]) -> list[str]:
    lines = []
    for m in media or []:
        url = m.get("url") or ""
        alt = clean_text(m.get("alt") or "").strip()
        kind = m.get("kind") or "media"
        extra = f" — {alt}" if alt else ""
        dims = ""
        if m.get("width") and m.get("height"):
            dims = f" ({m['width']}×{m['height']})"
        lines.append(f"- {kind}: {url}{dims}{extra}")
        for v in m.get("variants") or []:
            if v.get("url") and v.get("url") != url:
                br = f" {v['bitrate']} bps" if v.get("bitrate") else ""
                lines.append(f"  - variant: {v['url']}{br}")
    return lines


def _render_error(result: dict, fmt: str) -> str:
    error = result.get("error") or {}
    lines = [f"ERROR [{error.get('code', 'ERROR')}]: {clean_text(error.get('message', ''))}"]
    if error.get("hint"):
        lines.append(f"Hint: {clean_text(error['hint'])}")
    if error.get("retry_at"):
        lines.append(f"Retry at: {error['retry_at']}")
    if error.get("cursor"):
        lines.append(f"Continuation cursor: {error['cursor']}")
    if result.get("attempts"):
        lines.append(f"Attempts: {_attempts_line(result)}")
    if result.get("fetched_at"):
        lines.append(f"Fetched: {_dt(result.get('fetched_at'))}")
    return "\n".join(lines)


def _render_post_text(result: dict) -> str:
    tw = result["data"]
    state = "partial" if result["state"] == "partial" else "post"
    lines = [f"{_author_label(tw.get('author'))} · {state} · via {result.get('provider')} · {_dt(tw.get('created_at'))}"]
    if tw.get("url"):
        lines.append(tw["url"])
    if tw.get("reposted_by"):
        lines.append(f"Reposted by @{tw['reposted_by'].get('handle')}")
    if result.get("source_as_of"):
        lines.append(f"Source as of: {_dt(result['source_as_of'])}")
    text = clean_text(tw.get("text") or "").strip()
    if text:
        lines += ["", text]
    media_lines = _media_lines(tw.get("media") or [])
    if media_lines:
        lines += ["", "Media:", *media_lines]
    art = tw.get("article")
    if art:
        lines += ["", f"Article: {clean_text(art.get('title') or '(untitled)')} [{art.get('body_kind')}] {art.get('url') or ''}".rstrip()]
        if art.get("body_kind") != "structured" and art.get("body_kind") != "preview":
            lines.append(f"(use --format md or json for the Article body)")
    if result.get("warnings"):
        lines += ["", "Warnings: " + ", ".join(result["warnings"])]
    if result.get("next_cursor"):
        lines.append(f"Next cursor: {result['next_cursor']}")
    return "\n".join(lines)


def _render_profile_text(result: dict) -> str:
    p = result["data"]
    lines = [f"{_author_label(p)} · profile · via {result.get('provider')}"]
    lines.append(f"ID: {p.get('id') or 'unknown'}")
    if p.get("bio") is not None:
        lines.append(f"Bio: {clean_text(p['bio'])}")
    if p.get("location"):
        lines.append(f"Location: {clean_text(p['location'])}")
    lines.append(f"Joined: {_dt(p.get('joined_at'))}")
    stats = []
    if p.get("followers") is not None:
        stats.append(f"Followers: {p['followers']:,}")
    if p.get("following") is not None:
        stats.append(f"Following: {p['following']:,}")
    if p.get("post_count") is not None:
        stats.append(f"Posts: {p['post_count']:,}")
    if stats:
        lines.append(" · ".join(stats))
    lines.append(p.get("url") or "")
    if result.get("source_as_of"):
        lines.append(f"Source as of: {_dt(result['source_as_of'])} (provider's data may be stale)")
    if result.get("warnings"):
        lines.append("Warnings: " + ", ".join(result["warnings"]))
    return "\n".join(lines)


def _render_timeline_text(result: dict) -> str:
    page = result["data"]
    handle = None
    if page["items"]:
        handle = (page["items"][0].get("author") or {}).get("handle")
    canon = (result.get("canonical_url") or "").rstrip("/").split("/")[-1] or handle or "account"
    newest = page.get("newest_at")
    newest_label = f"newest observed {_dt(newest)}" if newest else "dates unknown"
    lines = [f"{canon} · {page['returned_count']} posts returned · snapshot · via {result.get('provider')} · {newest_label}"]
    if page.get("oldest_at"):
        lines.append(f"Oldest observed: {_dt(page['oldest_at'])}")
    if result.get("warnings"):
        lines.append("Warnings: " + ", ".join(result["warnings"]))
    for i, tw in enumerate(page["items"], 1):
        author = tw.get("author") or {}
        lines.append("")
        lines.append(f"{i}. {_author_label(author)} · {_dt(tw.get('created_at'))} · {tw.get('url') or ''}".rstrip(" ·"))
        if tw.get("reposted_by"):
            lines.append(f"   Reposted by @{tw['reposted_by'].get('handle')}")
        text = clean_text(tw.get("text") or "").strip()
        if text:
            lines.append("   " + text.replace("\n", "\n   "))
        for m in _media_lines(tw.get("media") or []):
            lines.append("   " + m)
        if tw.get("article"):
            lines.append(f"   Article: {clean_text(tw['article'].get('title') or '')} [{tw['article'].get('body_kind')}]")
        if tw.get("text_quality") in ("truncated", "excerpt", "reader"):
            lines.append(f"   (text quality: {tw['text_quality']}; use `xread post {tw.get('url') or tw['id']}` for a full read)")
    if page.get("next_cursor"):
        lines += ["", f"Next cursor: {page['next_cursor']}"]
    return "\n".join(lines)


def _render_thread_text(result: dict) -> str:
    page = result["data"]
    items = page["items"]
    first = items[0] if items else {}
    label = _author_label(first.get("author"))
    cov = result.get("coverage")
    lines = [f"{label} · {page['returned_count']} posts returned · author thread ({cov}) · via {result.get('provider')}"]
    if result.get("warnings"):
        lines.append("Warnings: " + ", ".join(result["warnings"]))
    for gap in page.get("gaps") or []:
        after = gap.get("after") or "start"
        lines.append(f"Gap: missing parent {gap.get('missing_parent')} between {after} and {gap.get('before')}")
    for i, tw in enumerate(items, 1):
        lines.append("")
        lines.append(f"{i}. {_author_label(tw.get('author'))} · {_dt(tw.get('created_at'))} · {tw.get('url') or ''}".rstrip(" ·"))
        text = clean_text(tw.get("text") or "").strip()
        if text:
            lines.append("   " + text.replace("\n", "\n   "))
        for m in _media_lines(tw.get("media") or []):
            lines.append("   " + m)
        if tw.get("id") == page.get("focal_id"):
            lines.append("   (focal post)")
    return "\n".join(lines)


def _render_article_text(result: dict) -> str:
    art = result["data"]
    lines = [f"{_author_label(art.get('author'))} · {art.get('body_kind')} · via {result.get('provider')}"]
    lines.append(clean_text(art.get("title") or "(untitled)"))
    if art.get("url"):
        lines.append(art["url"])
    if art.get("article_id"):
        lines.append(f"Article ID: {art['article_id']} · Post ID: {art.get('post_id')}")
    if result.get("warnings"):
        lines.append("Warnings: " + ", ".join(result["warnings"]))
    body = art.get("markdown")
    if body:
        lines += ["", sanitize_markdown(clean_text(body))]
    elif art.get("preview"):
        lines += ["", clean_text(art["preview"])]
    if art.get("cover") and art["cover"].get("url"):
        lines.append(f"\nCover: {art['cover']['url']}")
    if art.get("body_kind") == "preview" and art.get("url"):
        lines.append("\nThis is only the Article preview. Open the link or try again later for the full body.")
    return "\n".join(lines)


def _render_articles_text(result: dict) -> str:
    page = result["data"]
    canon = (result.get("canonical_url") or "").rstrip("/").split("/")[-1]
    lines = [f"{canon} · {page['returned_count']} articles returned · index previews · via {result.get('provider')}"]
    for i, art in enumerate(page["items"], 1):
        lines.append("")
        lines.append(f"{i}. {clean_text(art.get('title') or '(untitled)')}")
        lines.append(f"   post: {art.get('url')} · article ID: {art.get('article_id')}")
        if art.get("preview"):
            lines.append("   " + clean_text(art["preview"])[:300].replace("\n", " "))
    if result.get("warnings"):
        lines.append("\nWarnings: " + ", ".join(result["warnings"]))
    if page.get("next_cursor"):
        lines += ["", f"Next cursor: {page['next_cursor']}"]
    return "\n".join(lines)


def _render_md(result: dict) -> str:
    if result["state"] == "error":
        return _render_error(result, "md")
    kind = result["kind"]
    if kind == "post":
        tw = result["data"]
        author = tw.get("author") or {}
        lines = [f"# Post by {_md_safe(_author_label(author))}", ""]
        meta = [f"via {result.get('provider')}"]
        if tw.get("created_at"):
            meta.append(_dt(tw["created_at"]))
        if tw.get("url"):
            meta.append(f"[source]({tw['url']})")
        lines.append(" · ".join(meta))
        if tw.get("reposted_by"):
            lines.append(f"Reposted by @{tw['reposted_by'].get('handle')}")
        if tw.get("sensitive"):
            lines.append("Sensitive media: yes")
        lines += ["", sanitize_markdown(clean_text(tw.get("text") or "").strip()) or "_(no text)_"]
        for m in tw.get("media") or []:
            url = m.get("url")
            if not url:
                continue
            alt = _md_safe(m.get("alt") or m.get("kind") or "media").replace("[", "(").replace("]", ")")
            lines.append(f"\n![{alt}]({url})" if m.get("kind") in ("photo", "gif") else f"\n[{m.get('kind') or 'media'}]({url})")
        art = tw.get("article")
        if art:
            lines += ["", f"## Article: {_md_safe(art.get('title') or '(untitled)')}", ""]
            lines.append(f"[{art.get('url') or 'Article'}]({art.get('url') or '#'}) · {art.get('body_kind')}")
            if art.get("markdown") and art.get("body_kind") in ("structured", "reader"):
                lines += ["", sanitize_markdown(clean_text(art["markdown"]))]
            elif art.get("preview"):
                lines += ["", sanitize_markdown(clean_text(art["preview"]))]
        if result.get("warnings"):
            lines += ["", "> Warnings: " + ", ".join(result["warnings"])]
        return "\n".join(lines)
    if kind == "profile":
        p = result["data"]
        lines = [f"# {_md_safe(_author_label(p))}", ""]
        if p.get("bio"):
            lines.append(f"> {_md_safe(p['bio'])}")
        lines.append("")
        lines.append(f"- ID: {p.get('id') or 'unknown'}")
        if p.get("location"):
            lines.append(f"- Location: {_md_safe(p['location'])}")
        lines.append(f"- Joined: {_dt(p.get('joined_at'))}")
        if p.get("followers") is not None:
            lines.append(f"- Followers: {p['followers']:,}")
        if p.get("following") is not None:
            lines.append(f"- Following: {p['following']:,}")
        if p.get("post_count") is not None:
            lines.append(f"- Posts: {p['post_count']:,}")
        lines.append(f"- Profile: {p.get('url')}")
        lines.append("")
        lines.append(f"via {result.get('provider')}")
        return "\n".join(lines)
    if kind in ("timeline", "thread"):
        page = result["data"]
        title = "Timeline snapshot" if kind == "timeline" else "Author thread"
        lines = [f"# {title}", ""]
        if result.get("warnings"):
            lines.append("> Warnings: " + ", ".join(result["warnings"]))
            lines.append("")
        for gap in page.get("gaps") or []:
            lines.append(f"> Gap: missing parent {gap.get('missing_parent')} (after {gap.get('after') or 'start'}, before {gap.get('before')})")
            lines.append("")
        for i, tw in enumerate(page["items"], 1):
            lines.append(f"## {i}. {_md_safe(_author_label(tw.get('author')))}")
            meta = [f"[post]({tw.get('url')})", _dt(tw.get("created_at"))]
            if tw.get("id") == page.get("focal_id"):
                meta.append("focal")
            if tw.get("reposted_by"):
                meta.append(f"reposted by @{tw['reposted_by'].get('handle')}")
            lines.append(" · ".join(meta))
            lines.append("")
            lines.append(clean_text(tw.get("text") or "").strip() or "_(no text)_")
            for m in tw.get("media") or []:
                if m.get("url"):
                    lines.append(f"\n[{m.get('kind') or 'media'}]({m['url']})")
            lines.append("")
        if page.get("next_cursor"):
            lines.append(f"Next cursor: `{page['next_cursor']}`")
        return "\n".join(lines)
    if kind == "article":
        art = result["data"]
        lines = [f"# {_md_safe(art.get('title') or '(untitled)')}", ""]
        meta = [_md_safe(_author_label(art.get("author"))), f"via {result.get('provider')}", art.get("body_kind") or ""]
        if art.get("url"):
            meta.append(f"[source]({art['url']})")
        lines.append(" · ".join(m for m in meta if m))
        if art.get("article_id"):
            lines.append(f"Article ID: {art['article_id']} · Post ID: {art.get('post_id')}")
        if result.get("warnings"):
            lines.append("Warnings: " + ", ".join(result["warnings"]))
        body = art.get("markdown") or art.get("preview") or ""
        if body:
            lines += ["", sanitize_markdown(clean_text(body))]
        if art.get("cover") and art["cover"].get("url"):
            lines += ["", f"![cover]({art['cover']['url']})"]
        return "\n".join(lines)
    if kind == "articles":
        page = result["data"]
        lines = ["# Article index", ""]
        for i, art in enumerate(page["items"], 1):
            lines.append(f"{i}. [{_md_safe(art.get('title') or '(untitled)')}]({art.get('url')})")
            lines.append(f"   - article ID: {art.get('article_id')} · post ID: {art.get('post_id')}")
            if art.get("preview"):
                lines.append(f"   - {_md_safe(art['preview'])[:300]}")
        if page.get("next_cursor"):
            lines += ["", f"Next cursor: `{page['next_cursor']}`"]
        return "\n".join(lines)
    return json.dumps(result, ensure_ascii=False, indent=2)


def render(result: dict, fmt: str = "text") -> str:
    if fmt == "json":
        return json.dumps(result, ensure_ascii=False, indent=2)
    if fmt == "md":
        return _render_md(result)
    if result.get("state") == "error":
        return _render_error(result, "text")
    renderers = {
        "post": _render_post_text, "profile": _render_profile_text, "timeline": _render_timeline_text,
        "thread": _render_thread_text, "article": _render_article_text, "articles": _render_articles_text,
    }
    renderer = renderers.get(result.get("kind"))
    if renderer is None:
        return json.dumps(result, ensure_ascii=False, indent=2)
    return renderer(result)
