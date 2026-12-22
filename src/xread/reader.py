"""Fallback orchestration for post, profile, timeline, thread, article and articles."""

from __future__ import annotations

import random
import re
import time
from typing import Any

import httpx

from . import providers as P
from .models import Attempt, assemble_thread, make_page, make_result, now_iso, sparse_author
from .policy import Policy, load_policy
from .targets import (Target, InputError, article_url, check_cursor, encode_cursor, profile_url,
                      status_url)
from .transport import AccessStop, BudgetStop, Ctx, Transport

INDEX_PAGE_SIZE = 12
MAX_THREAD_ENTRIES = 50
_ARTICLE_LINK = re.compile(
    r"(?:https?://)?(?:www\.|mobile\.)?(?:x|twitter)\.com/(i|[A-Za-z0-9_]{1,15})/article/([1-9][0-9]{0,19})\b",
    re.I)


def _find_article_link(text: str) -> tuple[str, str, str | None] | None:
    m = _ARTICLE_LINK.search(text or "")
    if not m:
        return None
    prefix, ident = m.group(1), m.group(2)
    return ("i", ident, None) if prefix.lower() == "i" else ("h", ident, prefix)


class Reader:
    def __init__(self, policy: Policy | None = None, *, client: httpx.Client | None = None,
                 clock=time.time, monotonic=time.monotonic, sleep=time.sleep, jitter=None):
        self.policy = policy or load_policy()
        self.clock, self.monotonic = clock, monotonic
        self.transport = Transport(self.policy, client=client, clock=clock, monotonic=monotonic,
                                   sleep=sleep, jitter=jitter)

    def close(self) -> None:
        self.transport.close()

    def __enter__(self) -> "Reader":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ------------------------------------------------------------------ entry
    def read(self, target: Target, *, limit: int | None = None, cursor: str | None = None) -> dict:
        handlers = {
            "post": self._read_post, "profile": self._read_profile, "timeline": self._read_timeline,
            "thread": self._read_thread, "article": self._read_article, "articles": self._read_articles,
        }
        handler = handlers.get(target.kind)
        if handler is None:
            raise InputError("UNSUPPORTED_ANONYMOUS_SEARCH",
                             "Anonymous X-wide search is not available. Use a known handle, post or Article URL.")
        state: dict[str, Any] = {"attempts": [], "ctx": Ctx(self.monotonic() + self.policy.deadline_s)}
        try:
            return handler(target, state, limit=limit, cursor=cursor)
        except AccessStop as exc:
            return self._error(target.kind, state, exc.code, exc.message, retry_at=exc.retry_at)
        except BudgetStop as exc:
            return self._error(target.kind, state, exc.code, exc.message, retry_at=exc.retry_at)

    # ---------------------------------------------------------------- helpers
    def _error(self, kind: str, state: dict, code: str, message: str, *, hint: str | None = None,
               retry_at: str | None = None, extra: dict | None = None) -> dict:
        error = {"code": code, "message": message, "retry_at": retry_at}
        if hint:
            error["hint"] = hint
        if extra:
            error.update(extra)
        return make_result(kind, state="error", fetched_at=now_iso(self.clock()), attempts=state["attempts"],
                           error=error)

    def _ok(self, state: dict, kind: str, att: Attempt, *, data: Any = None, coverage: str | None = None,
            state_name: str = "ok", warnings: list[str] | None = None, canonical_url: str | None = None,
            source_url: str | None = None) -> dict:
        return make_result(kind, state=state_name, fetched_at=now_iso(self.clock()),
                           data=att.data if data is None else data,
                           coverage=coverage or att.coverage, provider=att.provider,
                           source_url=source_url, canonical_url=canonical_url or att.canonical_url,
                           source_as_of=att.source_as_of,
                           warnings=[*(att.warnings or []), *(warnings or [])], attempts=state["attempts"])

    def _post_provider(self, name: str, ctx: Ctx, post_id: str, handle: str | None) -> Attempt:
        if name == "fx":
            return P.fetch_fx_status(self.transport, ctx, post_id)
        if name == "vx":
            return P.fetch_vx_status(self.transport, ctx, post_id)
        if name == "jina":
            return P.fetch_jina(self.transport, ctx, handle or "", post_id, article=False)
        if name == "defuddle":
            return P.fetch_defuddle(self.transport, ctx, handle or "", post_id, article=False)
        return P.fetch_publish_post(self.transport, ctx, handle or "", post_id)

    def _best_post(self, ctx: Ctx, handle_hint: str | None, state: dict, post_id: str):
        """Returns (ok_attempt, partial_attempt, handle, removed)."""
        attempts, handle = state["attempts"], handle_hint
        best_partial = None
        for name in ("fx", "vx", "jina", "defuddle", "publish"):
            if not self.policy.has(name):
                continue
            if name in ("jina", "defuddle", "publish") and not handle:
                continue
            att = self._post_provider(name, ctx, post_id, handle)
            attempts.append(att)
            if att.outcome == "removed":
                return None, None, handle, True
            if att.outcome != "ok":
                continue
            tw = att.data
            author_handle = (tw.get("author") or {}).get("handle")
            if not handle and author_handle:
                handle = author_handle
            art = tw.get("article")
            if art and art.get("body_kind") == "structured":
                return att, None, handle, False
            if art and art.get("body_kind") == "preview":
                if best_partial is None:
                    best_partial = att
                continue
            if tw.get("text_quality") in ("excerpt", "truncated") or att.coverage == "excerpt":
                if best_partial is None:
                    best_partial = att
                continue
            return att, None, handle, False
        return None, best_partial, handle, False

    # ------------------------------------------------------------------- post
    def _read_post(self, target: Target, state: dict, *, limit=None, cursor=None) -> dict:
        ctx = state["ctx"]
        ok, partial, _handle, removed = self._best_post(ctx, target.handle, state, target.post_id)
        if removed:
            return self._error("post", state, "POST_UNAVAILABLE", "This post is no longer available.",
                               hint="The provider reported it as removed; mirrors are not consulted.")
        if ok is not None:
            return self._ok(state, "post", ok, canonical_url=ok.canonical_url)
        if partial is not None:
            tw = partial.data
            warnings = []
            if tw.get("article") and tw["article"].get("body_kind") == "preview":
                warnings.append("ARTICLE_PREVIEW_ONLY")
            coverage = "excerpt" if partial.coverage == "excerpt" else "post"
            return self._ok(state, "post", partial, state_name="partial", warnings=warnings, coverage=coverage)
        return self._error("post", state, "NO_USABLE_SOURCE", "No provider returned this post.",
                           hint="Check the post ID, or retry later; providers are intermittent.")

    # ---------------------------------------------------------------- profile
    def _read_profile(self, target: Target, state: dict, *, limit=None, cursor=None) -> dict:
        ctx = state["ctx"]
        for name in ("fx", "vx"):
            if not self.policy.has(name):
                continue
            att = (P.fetch_fx_profile(self.transport, ctx, target.handle) if name == "fx"
                   else P.fetch_vx_profile(self.transport, ctx, target.handle))
            state["attempts"].append(att)
            if att.outcome == "ok":
                return self._ok(state, "profile", att, canonical_url=att.data["url"])
        if not any(self.policy.has(n) for n in ("fx", "vx")):
            return self._error("profile", state, "CAPABILITY_DISABLED", "All profile providers are disabled.")
        return self._error("profile", state, "PROFILE_UNAVAILABLE", "Could not verify this profile.",
                           hint="Try a known post URL.")

    # --------------------------------------------------------------- timeline
    def _read_timeline(self, target: Target, state: dict, *, limit=None, cursor=None) -> dict:
        ctx, handle, attempts = state["ctx"], target.handle, state["attempts"]
        count = self.policy.page_limit if limit is None else int(limit)
        if not 1 <= count <= 50:
            raise InputError("INVALID_LIMIT", "limit must be between 1 and 50.")
        token = None
        if cursor:
            token = check_cursor(cursor, kind="timeline", handle=handle, count=count, provider="fx")
        if not self.policy.has("fx") and not self.policy.has("syndication"):
            return self._error("timeline", state, "CAPABILITY_DISABLED", "No timeline provider is enabled.")
        if self.policy.has("fx"):
            bottom = token["c"] if token else None
            offset = int(token.get("o") or 0) if token else 0
            boundary = token.get("b") if token else None
            att = P.fetch_fx_timeline(self.transport, ctx, handle, count, cursor=bottom)
            attempts.append(att)
            if att.outcome == "ok":
                raw_items = att.data["items"]
                if offset:
                    if offset >= len(raw_items) or raw_items[offset - 1]["id"] != boundary:
                        return self._error("timeline", state, "PAGE_CHANGED",
                                           "The upstream page changed since this cursor was issued.",
                                           hint="Re-run without --cursor to start from the first page.")
                    raw_items = raw_items[offset:]
                page_items = raw_items[:count]
                truncated = len(raw_items) > len(page_items)
                next_cursor = None
                bottom_new = att.data.get("bottom")
                if truncated:
                    next_cursor = encode_cursor({"v": 1, "p": "fx", "k": "timeline", "h": handle.lower(),
                                                 "n": count, "c": bottom, "o": offset + len(page_items),
                                                 "b": page_items[-1]["id"]})
                elif bottom_new:
                    next_cursor = encode_cursor({"v": 1, "p": "fx", "k": "timeline", "h": handle.lower(),
                                                 "n": count, "c": bottom_new, "o": 0, "b": None})
                warnings = ["PAGE_TRUNCATED"] if truncated else []
                page = make_page(page_items, next_cursor=next_cursor, gaps=[])
                return self._ok(state, "timeline", att, data=page, coverage="snapshot", warnings=warnings,
                                canonical_url=profile_url(handle))
            if token:
                return self._error("timeline", state, "NO_USABLE_SOURCE",
                                   "The timeline continuation could not be fetched from its original provider.",
                                   hint="Re-run without --cursor to start from the first page.")
        if not token and self.policy.has("syndication"):
            user_id = target.user_id
            if not user_id and self.policy.has("vx"):
                prof = P.fetch_vx_profile(self.transport, ctx, handle)
                attempts.append(prof)
                if prof.outcome == "ok":
                    user_id = prof.data["id"]
            if user_id:
                att = P.fetch_syndication_timeline(self.transport, ctx, handle, user_id, count)
                attempts.append(att)
                if att.outcome == "ok":
                    return self._ok(state, "timeline", att, coverage="snapshot",
                                    canonical_url=profile_url(handle))
            else:
                return self._error("timeline", state, "USER_ID_REQUIRED",
                                   "Numeric syndication needs the account's numeric user ID.",
                                   hint="Supply --user-id (a numeric ID) or use FxTwitter.", extra=None)
        return self._error("timeline", state, "NO_USABLE_SOURCE", "No timeline snapshot could be fetched.",
                           hint="FxTwitter timelines are intermittent; retry, or enable providers.numeric_syndication "
                                "with a numeric --user-id.")

    # ----------------------------------------------------------------- thread
    def _read_thread(self, target: Target, state: dict, *, limit=None, cursor=None) -> dict:
        ctx, attempts, post_id = state["ctx"], state["attempts"], target.post_id
        if self.policy.has("fx"):
            att = P.fetch_fx_thread(self.transport, ctx, post_id)
            attempts.append(att)
            if att.outcome == "removed":
                return self._error("thread", state, "POST_UNAVAILABLE", "This post is no longer available.")
            if att.outcome == "ok":
                focal, raw_entries = att.data["focal"], att.data["entries"]
                chain, gaps = assemble_thread(focal, raw_entries)
                chain_ids = {t["id"] for t in chain}
                dropped = sum(1 for e in raw_entries if e["id"] not in chain_ids)
                warnings: list[str] = []
                if dropped:
                    warnings.append("NON_AUTHOR_ENTRIES_DROPPED")
                if len(chain) > MAX_THREAD_ENTRIES:
                    chain = chain[:MAX_THREAD_ENTRIES]
                    warnings.append("THREAD_TRUNCATED")
                canonical = focal["url"] or status_url(focal["author"]["handle"], post_id)
                if len(chain) == 1:
                    page = make_page(chain, focal_id=post_id, gaps=gaps)
                    return self._ok(state, "thread", att, data=page, coverage="root_only", state_name="partial",
                                    warnings=["THREAD_INCOMPLETE", *warnings], canonical_url=canonical)
                page = make_page(chain, focal_id=post_id, gaps=gaps)
                if gaps:
                    warnings.append("THREAD_GAPS")
                return self._ok(state, "thread", att, data=page, coverage="author_chain",
                                state_name="partial" if gaps else "ok", warnings=warnings, canonical_url=canonical)
        # fallback: single focal post
        ok, partial, _handle, removed = self._best_post(ctx, target.handle, state, post_id)
        if removed:
            return self._error("thread", state, "POST_UNAVAILABLE", "This post is no longer available.")
        chosen = ok or partial
        if chosen is not None:
            focal = chosen.data
            page = make_page([focal], focal_id=post_id, gaps=[])
            canonical = focal["url"] or (status_url(focal["author"]["handle"], post_id)
                                         if focal["author"].get("handle") else None)
            return self._ok(state, "thread", chosen, data=page, coverage="root_only", state_name="partial",
                            warnings=["THREAD_INCOMPLETE"], canonical_url=canonical)
        return self._error("thread", state, "NO_USABLE_SOURCE", "The thread could not be read.",
                           hint="Check the post URL, or try reading it as a single post.")

    # --------------------------------------------------------------- articles
    def _read_articles(self, target: Target, state: dict, *, limit=None, cursor=None) -> dict:
        ctx, handle, attempts = state["ctx"], target.handle, state["attempts"]
        count = self.policy.page_limit if limit is None else int(limit)
        if not 1 <= count <= 50:
            raise InputError("INVALID_LIMIT", "limit must be between 1 and 50.")
        token = None
        if cursor:
            token = check_cursor(cursor, kind="articles", handle=handle, count=INDEX_PAGE_SIZE, provider="fx")
        if not self.policy.has("fx"):
            return self._error("articles", state, "CAPABILITY_DISABLED", "The Article index needs the fx provider.")
        bottom = token["c"] if token else None
        offset = int(token.get("o") or 0) if token else 0
        boundary = token.get("b") if token else None
        att = P.fetch_fx_articles(self.transport, ctx, handle, INDEX_PAGE_SIZE, cursor=bottom)
        attempts.append(att)
        if att.outcome != "ok":
            return self._error("articles", state, "NO_USABLE_SOURCE", "The Article index could not be fetched.",
                               hint="FxTwitter is intermittent for Article indexes; retry later.")
        raw_items = att.data["items"]
        if offset:
            if offset >= len(raw_items) or raw_items[offset - 1]["post_id"] != boundary:
                return self._error("articles", state, "PAGE_CHANGED",
                                   "The upstream index page changed since this cursor was issued.",
                                   hint="Re-run without --cursor to start from the first page.")
            raw_items = raw_items[offset:]
        page_items = raw_items[:count]
        truncated = len(raw_items) > len(page_items)
        bottom_new = att.data.get("bottom")
        next_cursor = None
        if truncated:
            next_cursor = encode_cursor({"v": 1, "p": "fx", "k": "articles", "h": handle.lower(),
                                         "n": INDEX_PAGE_SIZE, "c": bottom,
                                         "o": offset + len(page_items), "b": page_items[-1]["post_id"]})
        elif bottom_new:
            next_cursor = encode_cursor({"v": 1, "p": "fx", "k": "articles", "h": handle.lower(),
                                         "n": INDEX_PAGE_SIZE, "c": bottom_new, "o": 0, "b": None})
        page = make_page(page_items, next_cursor=next_cursor, gaps=[])
        return self._ok(state, "articles", att, data=page, coverage="preview", warnings=[], canonical_url=profile_url(handle))

    # ---------------------------------------------------------------- article
    def _status_chain_article(self, ctx: Ctx, post_id: str, handle_hint: str | None, state: dict) -> dict:
        attempts = state["attempts"]
        for name in ("fx", "vx"):
            if not self.policy.has(name):
                continue
            att = (P.fetch_fx_status(self.transport, ctx, post_id) if name == "fx"
                   else P.fetch_vx_status(self.transport, ctx, post_id))
            attempts.append(att)
            if att.outcome == "removed":
                return {"removed": True}
            if att.outcome != "ok":
                continue
            tw = att.data
            handle = (tw.get("author") or {}).get("handle") or handle_hint
            art = tw.get("article")
            if art:
                if art.get("body_kind") == "structured":
                    return {"evaluated": True, "att": att, "structured": art, "tweet": tw, "handle": handle}
                return {"evaluated": True, "preview_att": att, "preview_art": art, "tweet": tw, "handle": handle}
            link = _find_article_link(tw.get("text") or "")
            if link:
                return {"evaluated": True, "att": att, "link": link, "tweet": tw, "handle": handle}
            return {"evaluated": True, "att": att, "tweet": tw, "handle": handle}
        return {"evaluated": False, "handle": handle_hint}

    def _run_article_readers(self, ctx: Ctx, state: dict, post_id: str, handle: str,
                             article_id: str | None, author: dict | None = None) -> Attempt | None:
        for name in ("jina", "defuddle"):
            if not self.policy.has(name):
                continue
            att = (P.fetch_jina(self.transport, ctx, handle, post_id, article=True) if name == "jina"
                   else P.fetch_defuddle(self.transport, ctx, handle, post_id, article=True))
            state["attempts"].append(att)
            if att.outcome == "ok":
                art = att.data
                art["post_id"] = post_id
                art["article_id"] = article_id or art.get("article_id")
                art["author"] = author or sparse_author(handle)
                art["url"] = article_url(handle, post_id)
                return att
        return None

    def _article_preview_result(self, state: dict, att: Attempt, art: dict, post_id: str, handle: str | None,
                                author: dict | None, article_id: str | None) -> dict:
        preview = dict(art)
        preview["post_id"] = post_id
        preview["article_id"] = article_id or preview.get("article_id")
        preview["author"] = author or preview.get("author") or sparse_author(handle)
        if handle:
            preview["url"] = article_url(handle, post_id)
        preview["body_kind"] = "preview"
        return self._ok(state, "article", att, data=preview, state_name="partial", coverage="preview",
                        warnings=["ARTICLE_PREVIEW_ONLY"], canonical_url=preview.get("url"))

    def _scan_article_index(self, ctx: Ctx, state: dict, handle: str, article_id: str,
                            cursor: str | None = None) -> dict:
        attempts = state["attempts"]
        cur = None
        if cursor:
            token = check_cursor(cursor, kind="articles", handle=handle, count=INDEX_PAGE_SIZE, provider="fx")
            cur = token["c"]
        requested: set[str] = set()
        seen_posts: set[str] = set()
        pages = 0
        continuation = None
        while pages < self.policy.article_max_pages:
            att = P.fetch_fx_articles(self.transport, ctx, handle, INDEX_PAGE_SIZE, cursor=cur)
            attempts.append(att)
            if att.outcome != "ok":
                return {"status": "failed" if pages == 0 else "miss", "att": att, "pages": pages,
                        "continuation": continuation}
            pages += 1
            if cur is not None:
                requested.add(cur)
            items = att.data["items"]
            new_ids = {i["post_id"] for i in items if i["post_id"] not in seen_posts}
            bottom = att.data.get("bottom")
            if bottom:
                continuation = encode_cursor({"v": 1, "p": "fx", "k": "articles", "h": handle.lower(),
                                              "n": INDEX_PAGE_SIZE, "c": bottom, "o": 0, "b": None})
            else:
                continuation = None
            for item in items:
                if item["article_id"] != article_id:
                    continue
                post_id = item["post_id"]
                detail = P.fetch_fx_status(self.transport, ctx, post_id)
                attempts.append(detail)
                if detail.outcome == "ok":
                    art = detail.data.get("article")
                    if detail.data["id"] != post_id or not art or art.get("article_id") != article_id:
                        continue  # conflicting identity invalidates this mapping
                    return {"status": "match", "post_id": post_id, "article": art,
                            "author": detail.data["author"], "tweet": detail.data,
                            "preview_att": detail, "pages": pages}
                if detail.outcome == "removed":
                    continue
                return {"status": "pair", "post_id": post_id, "article_id": article_id, "pages": pages}
            seen_posts |= {i["post_id"] for i in items}
            if not bottom or bottom in requested or not new_ids:
                return {"status": "miss", "pages": pages, "continuation": None}
            cur = bottom
        return {"status": "miss", "pages": pages, "continuation": continuation}

    def _read_article(self, target: Target, state: dict, *, limit=None, cursor=None) -> dict:
        ctx = state["ctx"]
        if not any(self.policy.has(n) for n in ("fx", "vx", "jina", "defuddle")):
            return self._error("article", state, "CAPABILITY_DISABLED", "No article provider is enabled.")
        post_id: str | None = target.post_id
        internal_id: str | None = target.article_id
        handle_hint: str | None = target.author_hint or target.handle
        preview_att: Attempt | None = None
        preview_art: dict | None = None
        evaluated = False
        handle: str | None = handle_hint
        author_override: dict | None = None
        allow_probe = target.article_id is not None

        if post_id:
            res = self._status_chain_article(ctx, post_id, handle_hint, state)
            if res.get("removed"):
                return self._error("article", state, "POST_UNAVAILABLE", "This post is no longer available.")
            if res.get("structured"):
                return self._ok(state, "article", res["att"], data=res["structured"], coverage="body",
                                canonical_url=res["structured"].get("url"))
            handle = res.get("handle") or handle_hint
            evaluated = bool(res.get("evaluated"))
            if res.get("preview_art"):
                preview_att, preview_art = res["preview_att"], res["preview_art"]
                author_override = (res.get("tweet") or {}).get("author")
            link = res.get("link")
            if link:
                kind, lid, lhandle = link
                if kind == "i" and lid != post_id:
                    internal_id, post_id = lid, None
                    handle_hint = handle
                elif kind == "h" and lid != post_id:
                    res2 = self._status_chain_article(ctx, lid, lhandle or handle, state)
                    if res2.get("removed"):
                        return self._error("article", state, "POST_UNAVAILABLE", "This post is no longer available.")
                    if res2.get("structured"):
                        return self._ok(state, "article", res2["att"], data=res2["structured"], coverage="body",
                                        canonical_url=res2["structured"].get("url"))
                    if res2.get("preview_art"):
                        preview_att, preview_art = res2["preview_att"], res2["preview_art"]
                        post_id, handle = lid, res2.get("handle") or lhandle or handle
                        author_override = (res2.get("tweet") or {}).get("author")
                    elif res2.get("evaluated"):
                        return self._error("article", state, "NO_ARTICLE_ON_POST",
                                           "The linked post does not contain an X Article.",
                                           hint="Use `xread post <url>` to read the post itself.")
                    else:
                        post_id, handle, evaluated = lid, lhandle or handle, False
                elif evaluated and preview_art is None:
                    return self._error("article", state, "NO_ARTICLE_ON_POST",
                                       "This post does not contain an X Article.",
                                       hint="Use `xread post <url>` to read the post itself.")
            elif evaluated and preview_art is None:
                return self._error("article", state, "NO_ARTICLE_ON_POST",
                                   "This post does not contain an X Article.",
                                   hint="Use `xread post <url>` to read the post itself.")

        if post_id is not None:
            # Verified publishing post (or a supplied candidate URL): try readers, then preview.
            article_id = internal_id or (preview_art or {}).get("article_id")
            if handle:
                reader_att = self._run_article_readers(ctx, state, post_id, handle, article_id, author_override)
                if reader_att is not None:
                    return self._ok(state, "article", reader_att, data=reader_att.data, coverage="body",
                                    canonical_url=article_url(handle, post_id))
            if preview_art is not None and preview_att is not None:
                return self._article_preview_result(state, preview_att, preview_art, post_id, handle,
                                                    author_override or preview_art.get("author"), article_id)
            if evaluated:
                return self._error("article", state, "NO_ARTICLE_ON_POST",
                                   "This post does not contain an X Article.",
                                   hint="Use `xread post <url>` to read the post itself.")
            if handle and self.policy.has("fx"):
                # Direct lookup failed entirely: the number may be an internal Article ID.
                internal_id, post_id = post_id, None
            else:
                return self._error("article", state, "NO_USABLE_SOURCE", "The Article could not be fetched.",
                                   hint="Retry with a full Article URL or --author HANDLE.")

        if allow_probe and post_id is None and internal_id is not None and cursor is None and preview_art is None:
            # One status probe: the /i/article/ path can contain a publishing post ID.
            if self.policy.has("fx"):
                probe = P.fetch_fx_status(self.transport, ctx, internal_id)
                state["attempts"].append(probe)
                if probe.outcome == "removed":
                    return self._error("article", state, "POST_UNAVAILABLE", "This post is no longer available.")
                if probe.outcome == "ok" and probe.data.get("article"):
                    art = probe.data["article"]
                    if art.get("body_kind") == "structured":
                        return self._ok(state, "article", probe, data=art, coverage="body",
                                        canonical_url=art.get("url"))
                    preview_att, preview_art = probe, art
                    post_id, handle = internal_id, probe.data["author"].get("handle") or handle
                    author_override = probe.data["author"]

        if post_id is not None:
            article_id = internal_id or (preview_art or {}).get("article_id")
            if handle:
                reader_att = self._run_article_readers(ctx, state, post_id, handle, article_id, author_override)
                if reader_att is not None:
                    return self._ok(state, "article", reader_att, data=reader_att.data, coverage="body",
                                    canonical_url=article_url(handle, post_id))
            if preview_art is not None and preview_att is not None:
                return self._article_preview_result(state, preview_att, preview_art, post_id, handle,
                                                    author_override or preview_art.get("author"), article_id)
            return self._error("article", state, "NO_USABLE_SOURCE", "The Article body could not be fetched.",
                               hint="Try again later or open the Article in a browser.")

        # Internal ID mapping through the author's Fx index (bounded scan).
        if internal_id is not None:
            if not handle_hint:
                return self._error("article", state, "NEED_AUTHOR_OR_POST_URL",
                                   "This internal Article ID needs an author handle or the publishing post URL.",
                                   hint="Retry with --author HANDLE or pass https://x.com/HANDLE/article/POST_ID.")
            if not self.policy.has("fx"):
                return self._error("article", state, "CAPABILITY_DISABLED",
                                   "Internal Article ID lookup needs the fx provider.")
            scan = self._scan_article_index(ctx, state, handle_hint, internal_id, cursor)
            status = scan["status"]
            if status == "match":
                post_id, art, author = scan["post_id"], scan["article"], scan["author"]
                if art.get("body_kind") == "structured":
                    return self._ok(state, "article", scan["preview_att"], data=art, coverage="body",
                                    canonical_url=art.get("url"))
                reader_att = self._run_article_readers(ctx, state, post_id, handle_hint, internal_id, author)
                if reader_att is not None:
                    return self._ok(state, "article", reader_att, coverage="body",
                                    canonical_url=article_url(handle_hint, post_id))
                return self._article_preview_result(state, scan["preview_att"], art, post_id, handle_hint,
                                                    author, internal_id)
            if status == "pair":
                post_id = scan["post_id"]
                reader_att = self._run_article_readers(ctx, state, post_id, handle_hint, internal_id,
                                                       sparse_author(handle_hint))
                if reader_att is not None:
                    return self._ok(state, "article", reader_att, coverage="body",
                                    canonical_url=article_url(handle_hint, post_id))
                return self._error("article", state, "NO_USABLE_SOURCE",
                                   "The Article was located, but its body could not be retrieved.",
                                   hint=f"Open https://x.com/{handle_hint}/article/{post_id} in a browser.")
            pages = scan.get("pages", 0)
            message = (f"Article {internal_id} was not found in the first {pages} index page(s) for @{handle_hint}."
                       if pages else "The Article index could not be read.")
            hint = (f"List the author's Articles with `xread articles {handle_hint}` and pass the publishing Article URL "
                    "to `xread article`.")
            return self._error("article", state, "ARTICLE_UNRESOLVED", message, hint=hint,
                               extra={"cursor": scan.get("continuation")} if scan.get("continuation") else None)
        return self._error("article", state, "NO_USABLE_SOURCE", "The Article could not be fetched.",
                           hint="Retry with a full Article URL or --author HANDLE.")
