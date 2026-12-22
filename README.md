# xread

[![CI](https://github.com/Abdullah-Masto/xread/actions/workflows/ci.yml/badge.svg)](https://github.com/Abdullah-Masto/xread/actions/workflows/ci.yml)

Read public X (x.com / twitter.com) posts, profiles, timeline snapshots, author threads and long-form Articles **without an X account, cookies, API key or vendor login**.

`xread` is a local command-line tool and Python library. It tries a short, fixed chain of keyless public sources for each request and stops at the first adequate result. It never fetches x.com HTML directly, follows redirects, stores cookies or sends credentials.

This project implements the MVP described in [plan.md](plan.md), based on the live verification report in [research.md](research.md) (22 December 2026).

## What works, and what does not

| Resource | Provider order (first adequate result wins) | Reliability |
|---|---|---|
| Post | FxTwitter v2 → VxTwitter → Jina Reader → Defuddle → official X Publish embed | Good. Long posts ("Notes") and media come through. The embed fallback is labelled partial/excerpt. |
| Profile | FxTwitter → VxTwitter | Good, but a false 404 from FxTwitter is possible; Vx data may be days old (shown as `source_as_of`). |
| Timeline (one page) | FxTwitter → optional numeric syndication widget | Inconsistent. The FxTwitter timeline endpoint frequently returns 404/500 (500 for `@karpathy` on 22 Dec 2026); opt-in numeric syndication returns a cached snapshot that can lag behind the account, with no pagination. |
| Thread | FxTwitter author thread → single focal post | FxTwitter works for many author threads; fallback returns the focal post marked `THREAD_INCOMPLETE`. |
| Article | FxTwitter structured body → Jina Reader → Defuddle → VxTwitter preview | Structured bodies and reader fallbacks work. Internal Article IDs need the author's index (bounded scan). |
| Article index | FxTwitter `/articles` | Intermittent like timelines. |
| Search | Not supported | Anonymous X-wide search is unavailable; `xread search` exits 2 with `UNSUPPORTED_ANONYMOUS_SEARCH`. |

Known limits:

- No anonymous X-wide search, no replies listing, no lists/media tabs, no polls.
- Third-party providers may use their own upstream access/caches; this tool sends no credentials, but their backend authentication is unknown. X's Terms restrict unauthorized scraping — see [Access and fair use](#access-and-fair-use).
- Dead or blocked sources are deliberately excluded: XCancel/Nitter, TwitterAPI.io, public RSSHub/RSS-Bridge instances, raw x.com HTML.
- Not implemented from the plan: on-disk content cache, Bird.makeup, Thread Reader App, Google News RSS discovery, Jina profile excerpts, cross-process SQLite scheduling (pacing/cooldowns use a small JSON state file).

## Install

Requires Python 3.12+ (developed on Windows with Python 3.14; the code is platform-neutral).

```powershell
git clone https://github.com/Abdullah-Masto/xread.git
cd xread
python -m pip install -e .
```

Use `python -m pip install .` for a non-editable install. The only runtime dependency is `httpx`, installed with the package. The `xread` command is then on PATH; `python -m xread ...` works too.

## Usage

```powershell
xread post 20
xread post https://x.com/OpenAI/status/2135017304492564807
xread post 2135098332821311956 --format json

xread profile NASA
xread profile @OpenAI

xread timeline NASA --limit 10
xread timeline NASA --limit 10 --cursor '<token from previous page>'
xread timeline NASA --limit 10 --user-id 11348282      # uses numeric syndication only if enabled in config

xread thread https://x.com/naval/status/1002103360646823936 --format md

xread article https://x.com/0xRicker/article/2035334040216113631 --format md
xread article https://x.com/i/article/2034702043743444992 --author 0xRicker
xread article https://x.com/i/article/2034702043743444992 --author 0xRicker --cursor '<token>'

xread articles coreyganim --limit 12
xread articles coreyganim --limit 5 --cursor '<token from previous page>'
```

- `--format text|md|json` — defaults to `text` (or `output.format` in config).
- stdout carries only the selected format; diagnostics for bad input/config go to stderr.
- Text/Markdown outputs strip terminal control sequences, neutralize raw HTML and unsafe link schemes, and label coverage honestly (`partial`, `excerpt`, `preview`, `snapshot`, `author_chain`, `root_only`).
- Continuation tokens are opaque `xread` tokens bound to provider, command, handle and page size. They never contain executable URLs. Passing one to a different handle/command or with a different page size fails with `INVALID_CURSOR`.
- If a provider returns more items than the display `--limit`, the token carries an offset into the same upstream page plus a boundary ID. If that page changed in between, the command fails with `PAGE_CHANGED` instead of silently skipping items.

### Exit codes

| Code | Meaning |
|---:|---|
| 0 | Adequate result (`state=ok`) |
| 2 | Bad input, unsupported capability, missing author hint, `NO_ARTICLE_ON_POST`, disabled capability, invalid cursor |
| 3 | Usable partial result (`state=partial`): excerpt-only post, preview-only Article, incomplete thread |
| 4 | No usable source, unresolved Article, deadline/budget reached, page changed |
| 5 | Policy/access/rate-limit stop (`RATE_LIMITED`, `ACCESS_RESTRICTED`, `POLICY_DENIED`) |

### JSON result shape (`schema_version = 1`)

Top level: `schema_version, kind, state, data, coverage, provider, source_url, canonical_url, fetched_at, source_as_of, cached, warnings[], attempts[], error?`

- `attempts[]` lists each provider tried in order: `provider`, `outcome` (`ok`, `miss`, `unstable`, `malformed`, `timeout`, `network`, `too_large`, `redirect`, `removed`), HTTP `status`, `warnings`. No response bodies are recorded.
- `error` is `{code, message, retry_at, hint?, cursor?}` on failures.
- All IDs (post, user, media, Article, quoted, parent) are decimal strings and survive JSON round trips exactly; missing counts are `null`, never `0`; dates are UTC ISO 8601 or `null`; `source_as_of` is distinct from local `fetched_at`.
- Normalized records: **Profile** (`id, handle, name, bio, avatar_url, location, joined_at, followers, following, post_count, url`), **Tweet** (`id, url, author, created_at, text, is_note, parent_id, conversation_id, reposted_by, quoted_id, media[], article?, sensitive, text_quality`), **Article** (`post_id, article_id, author, url, title, preview, cover, blocks[], entities[], media[], markdown, body_kind`), **Media** (`id, kind, url, thumbnail_url, alt, width, height, duration_seconds, variants[]`), **Page/Thread** (`items[], next_cursor, returned_count, oldest_at, newest_at, gaps[], focal_id?, excerpt?`).
- `text_quality`: `full` | `truncated` | `excerpt` | `empty` | `reader`.
- `body_kind`: `structured` (Fx blocks rendered in reading order) | `reader` (Jina/Defuddle extracted Markdown) | `preview` (title/preview only — never presented as a body).

## How each read is routed

**Post** — Fx status → Vx status → Jina status → Defuddle status → Publish oEmbed (Jina/Defuddle/Publish are skipped if no author handle is known). The response author always wins over the URL handle, so a reposted Note is credited to its true author with `reposted_by` kept separately. A truncated/excerpt-only result is `partial`.

**Article** — Publishing post IDs and internal Article IDs are different numbers. For `/{handle}/article/{p}`, `/{handle}/status/{p}` or a bare ID, the tool reads the post first; a structured FxTwitter article body wins; otherwise Jina then Defuddle on the author Article URL; otherwise a Vx teaser becomes a `partial` preview. An empty `preview_text` is never substituted for a missing body. For `/i/article/{n}`, the tool allows one Fx status probe (the path can contain a publishing post ID), then needs `--author` to scan the author's Fx Article index in 12-record pages (max 3 pages per call). A bounded miss returns `ARTICLE_UNRESOLVED` with a `cursor` to continue. Index pairs are verified on the detail response; conflicting identities invalidate the mapping. A post that links to an Article (e.g. `https://x.com/.../article/...`) is followed once.

**Thread** — Fx `/thread/{p}` entries are validated as the focal author's, deduplicated by ID, kept in provider order, truncated at 50, and gaps are derived from parent links. Non-author entries are dropped. A single-post result or the fallback single post is `partial` with coverage `root_only`.

**Timelines** — Fx `/profile/{h}/statuses` flattens grouped thread entries, keeps repost context, deduplicates, and computes oldest/newest observed dates from items. An empty upstream payload is treated as a miss, never as an empty account. If Fx fails there is no Jina/Defuddle fallback. Numeric syndication (`syndication.twitter.com/srv/timeline-profile/user-id/{id}`) is **off by default**; enable it explicitly in config. It returns one cached snapshot with no pagination, a `TEXT_MAY_BE_TRUNCATED` warning, and entries in widget order (a pinned post can appear first even though `newest_at` reports the actual newest item). To get a specific post, pass its ID/URL to `xread post`.

**Profiles** — Fx → Vx; the returned handle must match the requested handle (case-insensitive). A single provider 404 is not treated as proof of non-existence.

### Failure, budget and rate policy

- Every read has one wall-clock deadline (default 30 s), at most 8 GETs, and a 4 MiB response cap.
- Client pacing defaults to 10 requests/min per host and 20 requests/min globally, persisted in `%LOCALAPPDATA%\xread\state.json` and shared across invocations. Wait times count against the deadline.
- One retry for timeouts, connection errors and 502/503/504 (1 s + jitter, still subject to pacing), if budget permits.
- 429 stops the whole operation, honors `Retry-After` (seconds or HTTP-date, default 60 s), and persists a per-host cooldown. 401/403/451 are access stops. Providers are never rotated to defeat limits.
- Only HTTPS GETs to an allowlisted host + route are possible (`ALLOWED_ROUTES` in `src/xread/transport.py`); redirects are not followed; no cookies or auth headers are stored or sent.

## Configuration

Optional TOML at `%APPDATA%\xread\config.toml` (`~/.config/xread/config.toml` on macOS/Linux; override with `XREAD_CONFIG`). Pacing state is stored in `%LOCALAPPDATA%\xread` (`~/.local/state/xread` elsewhere; override with `XREAD_STATE_DIR`). Unknown keys and secrets are rejected.

```toml
[providers]
enabled = ["fx", "vx", "jina", "defuddle", "publish"]  # reviewed allowlist (default)
numeric_syndication = false                             # opt-in widget transport, off by default

[request]
connect_s = 3
read_s = 8
deadline_s = 30
max_gets = 8
max_bytes = 4194304

[rate]
per_host_rpm = 10
global_rpm = 20

[page]
limit = 10            # 1-50

[article]
max_pages = 3         # index pages scanned per internal-ID lookup (1-10)

[output]
format = "text"       # text | md | json
```

Enabling `numeric_syndication` is an operator decision: it relies on an undocumented X widget transport with no established license for extracting or redistributing it.

## Access and fair use

- This tool is for on-demand reading of **public** content by an individual. It does not bypass logins, paywalls, protected accounts or deleted content, and it does not recover material a provider reports as removed.
- It respects `Retry-After`, paces requests conservatively and stops on access restrictions. Do not run it as a bulk scraper, analytics service, dossier builder or redistributor.
- Third-party lookups reveal the requested links/handles to those providers (FxTwitter, VxTwitter, Jina, Defuddle, X Publish). Media CDN links can expire; only links and alt text are returned, never downloaded files.
- X's Terms (October 2026) restrict crawling/scraping without prior written consent; provider terms and robots directives also apply. Review and approve each enabled route before non-personal use. Technical availability is not legal clearance.

## License

MIT — see [LICENSE](LICENSE). Third-party providers have their own terms; the license covers this code only.

## Layout

```
.github/workflows/ci.yml   install + smoke check on Python 3.12-3.14
pyproject.toml, LICENSE, README.md
src/xread/
  cli.py          argparse entry point, exit-code mapping
  targets.py      input validation, canonical links, cursor tokens
  policy.py       TOML config, defaults, allowlist
  transport.py    allowlisted HTTPS GETs, pacing, cooldowns, budgets, retries
  providers.py    Fx, Vx, Jina, Defuddle, Publish oEmbed, syndication adapters + normalizers
  article_md.py   structured Article block/entity renderer and Markdown sanitizer
  models.py       schema_version 1 records, date normalization, thread assembly
  reader.py       fallback orchestration for every command
  render.py       text / Markdown / JSON output
research.md, plan.md
```
