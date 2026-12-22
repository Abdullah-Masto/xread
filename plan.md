# A local reader for public X links and accounts

**Feasibility on 22 December 2026 — Build a best-effort reader for known public links and handles.** A Windows user can read many posts, long posts and Articles without supplying an X account, cookies, an API key or a vendor login. Profiles, timeline snapshots and author threads are worth supporting with visible coverage limits. **Anonymous X-wide search, complete or consistently recent timelines, every reply and universal lookup by internal Article ID are unavailable.** No method demonstrated all of these capabilities.

The client and its operator need no X session. Hosted providers may use accounts, licensed data, guest access or caches upstream. **If the requirement forbids any logged-in backend anywhere, the full tool is unverified and should not be promised.** A restricted build can offer permitted official embeds only, with much less coverage. Technical availability also leaves permission unresolved. Review the [access conditions](#access-conditions) before live use.

## What the evidence supports

The baseline is the [research report](research.md#ranked-findings) and its [406 HTTP observations](research.md#verification-log--22-december-2026) from one Windows network. Counts below describe those samples. They are unsuitable as uptime estimates, quotas or required live-test counts.

| Source in research rank order | Evidence | Product decision |
|---|---|---|
| [FxTwitter v2](research.md#fxembed-and-bettertwitfix) | Three Articles had 59, 98 and 114 blocks. One Note contained 4,004 characters. An author thread had 31 entries, while the conversation endpoint returned 93 replies and a cursor. Valid profile and timeline requests also returned 404 or 500 on repeat. | First structured source for all five reads. Treat profile misses as inconclusive. |
| [X Publish and syndication](research.md#publish-widgets-and-syndication) | oEmbed delivered ordinary post text but truncated a Note. Numeric embeds returned 20 NASA, 20 OpenAI and 101 jack entries. Some leading dates for jack were years old. Handle embeds returned 429. | Use allowed embeds for a limited post view. Keep the undocumented numeric timeline parser separate and off unless permitted. |
| [Jina Reader and Defuddle](research.md#readers) | Both rendered opening and closing Article material using author URLs. Only Jina gave profile excerpts, without stable individual post links. Internal-ID requests returned shells or onboarding. Defuddle can depend on Fx. | Recover readable Markdown when JSON falls short. Never count them as independent corroboration or treat excerpts as feed records. |
| [VxTwitter](research.md#fxembed-and-bettertwitfix) | Long text, a photo, an MP4 and numeric user IDs worked. NASA profile data was three days old. Article results were teasers. | Second structured source for posts and profiles. Use numeric IDs for permitted widget lookup. |
| [Google News RSS](research.md#discovery) | 11 NASA status results over seven days. Only 75 of 100 “Mars” titles mentioned Mars. A known Article phrase returned zero. | Optional, explicitly incomplete discovery only. |
| [Bird.makeup](research.md#federation-chat-and-cross-posts) and [Thread Reader](research.md#readers) | Bird mirrored jack and a NASA photo but missed the tested Article. An existing three-post unroll worked. The 31-entry thread was unavailable there. | Optional last resorts for previously captured material. Never request a new unroll or assume a complete archive. |

Exclude XCancel (451), Nitter.net (notice and 410 feeds), TwitterAPI.io (410), sampled public RSSHub and RSS-Bridge routes (failures), Fx search (explicit 503), raw X HTML shells and official X data APIs (credentials required). Current RSSHub and FreshRSS XProfiles have source-reviewed logged-out paths for limited reads, without a verified deployment. Reassess separately only if hosting is wanted. Nitter's operator sessions conflict with this scope.

## First release

Ship **one local command, `xread`, backed by a small Python library**. Use Python 3.12+ with `argparse`, `dataclasses`, `json`, `tomllib`, `html.parser`, `sqlite3` and `unittest`. Use `httpx` as the sole direct runtime dependency for bounded HTTPS requests, streaming and test transports. Python handles large integers exactly and runs in PowerShell. Use UTF-8 output and decimal strings for all identifiers. No browser, background process, database server or open port is needed.

**MVP** includes post and Note reading with media links, a profile, one timeline page at a time, an author thread, Article reading and bounded author-index resolution. Support text, JSON and Markdown, explicit source and freshness labels, and useful failure messages. Include Fx, Vx, Jina, Defuddle and permitted oEmbed handling. Isolate numeric syndication behind a policy switch. The Fx timeline still works on its own when available. Treat Article index paging as an internal resolver plus a simple listing command.

**Defer** Bird, Thread Reader, Google discovery, separate reply browsing, list and media tabs, bulk downloads, polling, archive storage, self-hosted feeds, web UI and HTTP service. This keeps the first release focused on reading a supplied target. A later UI can call the same library. Do not promise native search or private access in any release.

### PowerShell usage

| Invocation | Expected outcome |
|---|---|
| `xread post 20 --format json` | Read by ID. An author URL is unnecessary for Fx and Vx. |
| `xread post https://x.com/OpenAI/status/2135017304492564807` | Show the Note and credit the actual author, polynoamial. |
| `xread profile NASA` | Return available bio, ID, statistics and source timestamp. |
| `xread timeline NASA --limit 10` | One snapshot with returned count, date range and any next cursor. |
| `xread timeline NASA --user-id 11348282` | Supply a known ID for the optional numeric fallback. Check identity before use. |
| `xread thread https://x.com/naval/status/1002103360646823936 --format md` | Ordered author posts with links and marked gaps. |
| `xread article https://x.com/0xRicker/article/2035334040216113631 --format md` | Resolve the publishing post and render the body. |
| `xread article https://x.com/i/article/2034702043743444992 --author 0xRicker` | Match the internal ID in a bounded author index, then fetch the post. |
| `xread articles coreyganim --limit 12` | List titles, both IDs where known, author links and a continuation if present. No automatic body fetches. |

Use `--cursor '<returned-token>'` for the next timeline or index page. Reserve stdout for the selected format. Put human diagnostics on stderr and include machine-readable warnings in JSON. A normal first line could read **NASA · 10 posts returned · snapshot · via FxTwitter · newest observed 2026-12-21 UTC**. Display the actual dates or “date unknown”. Never label a snapshot “latest”.

## Components and data contract

Proposed future repository layout follows. This document is the planning deliverable.

| Path | Responsibility |
|---|---|
| `pyproject.toml`, `src/xread/cli.py` | Install the console entry point, parse arguments and map result states to process exits. |
| `src/xread/targets.py`, `models.py` | Validate input, construct canonical targets and define versioned records. |
| `src/xread/reader.py`, `articles.py`, `threads.py` | Select eligible providers, enforce a shared request budget, resolve IDs and assemble content. |
| `src/xread/providers/{fx,vx,publish,syndication,jina,defuddle}.py` | Own endpoint construction, response parsing and capability declarations. Add optional providers in separate modules later. |
| `src/xread/{transport,policy,cache,config}.py` | Enforce allowed hosts, routes, access conditions, limits, timeouts, caching and cooldowns centrally. |
| `src/xread/render.py`, `tests/{fixtures,unit,live}/` | Safe text, Markdown and JSON output, synthetic fixtures, offline tests and opt-in canaries. |

The public library operation is `Reader.read(target, options) → Result`. The CLI constructs a target with `kind`, optional `handle`, `post_id`, `article_id`, `user_id` and original link. Options include limit, cursor and deadline. Each adapter declares supported kinds and implements `fetch(target, context) → Attempt`. An attempt includes provider, outcome, status, normalized candidate, warnings and optional retry time. Only the transport sends requests. The resolver owns decisions about quality, fallback and stopping.

**Input rules.** Accept a handle with optional @, a positive decimal ID in an appropriate command, or an HTTPS x.com or twitter.com URL with a recognized profile, status or Article path. Allow only explicit host variants such as www.x.com. Strip query and fragment, reject credentials, ports, nested URLs, encoded separators and unexpected path segments. Validate handles with `[A-Za-z0-9_]{1,15}` and IDs as 1–20 decimal digits. Treat a URL handle as a hint for posts. Verify profile targets case-insensitively and use the response author's identity for attribution. Never resolve a supplied URL by fetching it directly.

### Version 1 record schema

Unknown scalar fields are null. A missing count never becomes zero. All IDs, including reply, media and Article IDs, are strings. Normalize known dates to UTC ISO 8601 and keep source timestamps distinct from local fetch time.

| Record | Fields and invariants |
|---|---|
| Result | `schema_version=1`, `kind`, `state` (ok, partial, error), `data`, `coverage`, `provider`, `source_url`, `canonical_url`, `fetched_at`, `source_as_of`, `cached`, `warnings[]`, `attempts[]`, optional `error{code,message,retry_at}`. Keep per-component provenance when identity and body came from different sources. |
| Profile | `id, handle, name, bio, avatar_url, location, joined_at, followers, following, post_count, url`. Require a verified handle for a profile result. Embedded authors may be sparse. |
| Tweet | `id, url, author:Profile, created_at, text, is_note, parent_id, conversation_id, reposted_by, quoted_id, media[], article:Article?, sensitive, text_quality`. Require a matching ID and meaningful text, media or Article. Preserve repost context separately. |
| Article | `post_id, article_id, author, url, title, preview, cover, blocks[], entities[], media[], markdown, body_kind` (structured, reader, preview). Keep ordered block type, text, depth, inline styles and entity ranges. Reader-only results may lack an internal ID. |
| Media | `id, kind, url, thumbnail_url, alt, width, height, duration_seconds, variants[]`. Each variant holds URL, MIME type and bitrate when known. |
| Page / Thread | `items[]`, `next_cursor`, `returned_count`, `oldest_at`, `newest_at`, `gaps[]`, optional `focal_id`, `excerpt`. Timeline and thread items are Tweets. Index items are Article previews. Unlinked excerpts stay separate from identified items. |

Use `coverage` values such as `post`, `body`, `snapshot`, `author_chain`, `excerpt`, `preview` and `root_only`. An ok snapshot fulfills a one-page request without asserting historical completeness. Partial means the requested unit itself is degraded, for example a preview instead of a body. Preserve the best validated candidate, preferring structured content over equally complete text. Never splice unrelated provider text or silently merge counters.

## Provider routing

Try eligible sources **sequentially**, stopping at the first adequate result. Skip unsupported shapes and disabled providers without a request. Fallback applies to inconclusive misses, missing fields, transport failures or malformed responses, subject to the stop rules below.

| Target | Order and success condition |
|---|---|
| Single post | Fx status → Vx status → Jina status → Defuddle status → permitted Publish embed → optional Bird. Stop on a matching substantive post or media-only post. If Article evidence exists, use the Article path for its body. Keep a truncated quote as partial. |
| Profile | Fx profile → Vx profile → already available matching author from a post or numeric widget → Jina profile excerpt → optional Bird bio. Never fetch a whole timeline just to populate optional counts. |
| Timeline | Fx statuses → permitted numeric syndication → Jina profile excerpt. Obtain the numeric ID from supplied input, a validated cache record or one Vx/Fx profile lookup per provider as needed. Do not recursively invoke timeline resolution. A failed continuation stays with its original provider. |
| Thread | Fx thread → optional existing Thread Reader unroll → single focal post via the post chain. Return root-only coverage if that is all that survives. Keep replies separate. |
| Article | Resolve a publishing post ID → Fx status Article → Jina author Article URL → Defuddle author Article URL → Vx preview if needed. If the handle is unknown, try Vx earlier for identity. Reuse earlier attempts. Only the Fx index supports the tested internal-ID mapping. |

### Wire contracts

All templates use HTTPS GET. Substitute validated path segments, encode query values once and omit the cursor parameter on page one. Here `p` means publishing or focal post ID, `h` handle, `u` numeric user ID, `n` count and `c` opaque provider cursor. Use JSON Accept headers for JSON, HTML for widgets and text/Markdown for readers. Validate status, type and content before accepting a response. Field names below use the report plus narrow checks of the [Fx schema](https://api.fxtwitter.com/2/openapi.json) and Vx NASA JSON.

| Adapter and exact request | Parsing and normalization |
|---|---|
| `https://api.fxtwitter.com/2/status/{p}` | Check application code and `status.id`. Map `status.author.screen_name`, `text`, `is_note_tweet`, `replying_to.status`, `reposted_by`, `quote.id`, `media.all[]` and `article`. Handle tombstones explicitly. |
| `https://api.fxtwitter.com/2/profile/{h}` | Map `user.id, screen_name, name, description, avatar_url, followers, following, statuses, joined` into Profile. Apply the same mapper to post authors. |
| `https://api.fxtwitter.com/2/profile/{h}/statuses?count={n}&cursor={c}` | Read `results[]`. Flatten grouped `statuses[]` in provider order, retaining conversation IDs and truncation markers. Deduplicate by post ID, preserve repost context, expose `cursor.bottom` when supplied. Default request count 10. |
| `https://api.fxtwitter.com/2/profile/{h}/articles?count=12&cursor={c}` | Map `results[].id` to `results[].article.id`, title and preview. Use `cursor.bottom`. Never treat an index record alone as a body. |
| `https://api.fxtwitter.com/2/thread/{p}` | Read `status`, `author` and `thread[]`. Validate the focal ID and author links. A null thread or a single post does not demonstrate a multi-post chain. |
| Later, `https://api.fxtwitter.com/2/conversation/{p}?cursor={c}` | Separate `status`, `thread[]` and `replies[]`. Normalize parent links including `parent_id` where supplied. Expose a returned bottom cursor only after verifying its shape. |
| `https://api.vxtwitter.com/status/{p}` or `https://api.vxtwitter.com/{h}/status/{p}` | Choose one. Check `tweetID`, map `tweetURL, user_screen_name, user_name, text, date_epoch, conversationID, media_extended[], mediaURLs, article, fetched_on`. Preserve teaser-only classification. |
| `https://api.vxtwitter.com/{h}` | Map flat `id, screen_name, name, description, profile_image_url, followers_count, following_count, tweet_count, created_at, fetched_on`. Surface stale source dates even on a fresh GET. |
| `https://publish.x.com/oembed?url={encoded_status_url}&omit_script=true` | Encode `https://x.com/{h}/status/{p}`. Check canonical URL, author and blockquote. Use the supported embed presentation where required. Only show a text excerpt if permitted. An anchor, ellipsis or short link cannot satisfy an Article or thread. |
| Conditional `https://syndication.twitter.com/srv/timeline-profile/user-id/{u}` | Extract only the JSON script with ID `__NEXT_DATA__`. Read `props.pageProps.timeline.entries[].content.tweet`, `id_str, created_at, full_text, user`. Verify account context, allow reposts, mark text as potentially truncated and return no pagination. Reject empty shells. |
| `https://r.jina.ai/https://x.com/{h}/status/{p}`, `https://r.jina.ai/https://x.com/{h}/article/{p}`, `https://r.jina.ai/https://x.com/{h}` | Parse readable text after the reader header. Check returned source URL when present, isolate the requested post from navigation and replies, preserve Markdown. Return unlinked profile prose only as an excerpt. |
| `https://defuddle.md/https://x.com/{h}/status/{p}`, `https://defuddle.md/https://x.com/{h}/article/{p}` | Same identity and body checks. No profile route. Skip if it would simply route around an upstream restriction. |
| Later, `https://bird.makeup/@{h}/{p}`, `https://bird.makeup/@{h}` | Extract a matching mirrored post or bio from HTML. Identify it as a mirror. Ignore local follower counts. |
| Later, `https://threadreaderapp.com/thread/{p}.html` | Accept an existing matching unroll with ordered post sections. Reject login, unavailable and search-form pages even on HTTP 200. Preserve unmatched sections as excerpts only. |

**Media handling.** Return the provider's original HTTPS links and alt text. Preserve supplied photo dimensions, video formats, durations and thumbnails. Include the Article cover and inline media in reading order. Never guess CDN identifiers, fetch tracking images, autoplay, execute HTML or download files by default. Label sensitive media, show a placeholder for broken references and warn that CDN URLs can expire. A photo and MP4 were verified in the [media checks](research.md#fxembed-and-bettertwitfix).

## Reading an Article

The [Article trials](research.md#articles-and-long-posts) show why the reader needs two IDs. For example, the author link ends in **2035334040216113631**, while the body identifies Article **2034702043743444992**. Sending the second value to Fx status returned 404 for this example and the other two internal IDs.

1. **Classify the input.** Treat a bare number, `/{h}/status/{p}` or `/{h}/article/{p}` as a candidate publishing post. A successful status can contain an Article even when its ordinary text is empty. A long Note without an Article object stays a Tweet. If the post contains an explicit expanded X Article link, validate it through the same parser and follow at most one distinct Article reference. Keep linking and publishing posts separate. Never chase arbitrary short links. A short link alone proves nothing.
2. **Handle ambiguous IDs.** For `/i/article/{number}`, check a previously validated mapping first. Allow one status probe because the path can contain a publishing ID. Accept this interpretation only when the returned post ID matches and it actually carries an Article. Otherwise require an author hint for the internal ID. Report `NEED_AUTHOR_OR_POST_URL` when absent. An ambiguous author Article link can also use its handle to try the index after a failed direct lookup. An ordinary status ID alone never triggers an index scan.
3. **Map internal IDs.** Request 12 index records at a time. Compare the exact decimal string to `article.id`, record the paired post ID and verify author and both IDs on the detail response. Never select by title, proximity or guessed dates. If the detail has no body, a verified index pair can supply the author URL for a reader. A conflicting identity invalidates the mapping. Stop on match, missing or repeated cursor, no new IDs, failure, deadline or three pages by default. The report found A on page 2, B on page 3 and C on page 1. Do not rely on fixed positions or a requested count being honored. For a bounded miss return `ARTICLE_UNRESOLVED` with pages checked and an available continuation. A user can continue with `articles` and supply the matching publishing URL.
4. **Render the body.** Read `status.article.content.blocks` in order. Resolve `content.entityMap` by its declared keys and associate atomic media with `media_entities`. Preserve headings, paragraphs, nested lists, quotations, links and inline styles. Test offset handling with emoji. Preserve unknown block text and mark missing embeds. Use title, author, source link and cover once. Do not substitute `preview_text` for missing blocks. There was no demonstrated body pagination. Pagination applies to the author index.
5. **Recover readable text.** With a verified publishing ID and handle, try Jina then Defuddle using the author Article URL. A status URL is also usable when that was the supplied form. Choose one form per reader to avoid duplicate traffic. Require substantive article-specific body content beyond a title or known teaser, with matching source or attribution. Reject JavaScript prompts, onboarding, unavailable pages and unrelated login content. Mark reader output as extracted Markdown with uncertain formatting and completeness. Never present an unverified reverse mapping as a match. If only a teaser survives, return partial with `ARTICLE_PREVIEW_ONLY` and the original link. If a valid ordinary post has no Article evidence, return `NO_ARTICLE_ON_POST` for an explicit Article request.

## Reading threads and timeline pages

**Author thread.** Start from the supplied focal post. Combine the Fx focal status with the thread entries, deduplicate by ID and validate each author's numeric ID, using a matching handle only when IDs are missing. Walk known parent links backward to the earliest connected author post and forward along self-replies through the focal post. Preserve provider order where parent metadata is missing and label uncertain ordering. Mark missing parents and tombstones as gaps. Keep divergent branches distinct and avoid loops. Never promote quotes, reposts or third-party replies into the main chain. A middle post may yield only a fragment. Preserve that fragment and link to the focal post. Return at most 50 entries per request and flag truncation.

**Fallback and replies.** A verified pre-existing unroll can replace a weaker fragment once the optional adapter exists. A single status or Jina conversation rendering alone cannot establish a full chain. Return the focal post with `THREAD_INCOMPLETE` if necessary. Later expose `replies` as a separate one-page command with an explicit continuation. The observed 93 reply entries and 31 author posts measure different things. Do not fan out into per-reply GETs.

**Timelines.** Keep source order, flag pinned or reposted entries when identifiable and compute the observed date range from parseable timestamps. Never infer the account owner from the first item's author. If a supplied numeric ID conflicts with the handle, reject that fallback. If no stable IDs exist, show only a labeled excerpt. Never equate an empty upstream payload with an empty account. Offer individual `post` reads for truncated entries. Avoid hydrating every item.

**Continuations.** Wrap each upstream cursor in a length-limited, URL-safe token carrying schema version, provider, resource kind, handle, requested count and cursor value. Validate all fields against the command and reconstruct the allowed route locally. A token never contains an executable URL. If the provider returns more records than the display limit, retain a page-start cursor and offset plus a boundary ID for resume. Re-fetch the same page and fail with `PAGE_CHANGED` if the boundary moved. For a snapshot with no upstream cursor, label any local truncation and offer a larger limit within the cap. Never pass an Fx cursor to another provider. Only Article index continuation was live-verified across multiple pages.

## Discovery and search

Return `UNSUPPORTED_ANONYMOUS_SEARCH` locally for `xread search`. Direct the user to a known handle or URL. Once implemented, offer a separate `xread discover --account NASA --days 7` or `xread discover --topic Mars --days 7`. The output heading must say **Google News index · incomplete coverage · snippets only**.

Use `https://news.google.com/rss/search?q={encoded_query}&hl=en-US&gl=US&ceid=US%3Aen` with `site:x.com/NASA/status when:7d` or `site:x.com "Mars" when:7d`. Validate the handle, bound topic length, escape quotes and encode the entire query once. Parse size-limited RSS with DTDs and external entities disabled. Return title, source, publication date, snippet and Google link as discovery records. Deduplicate by GUID or link. Do not manufacture X IDs, decode opaque redirects or present snippets as Tweets. A zero result means no indexed matches were returned. No automated fallback from timeline or Article requests to discovery.

## Request policy and configuration

Load optional TOML from `%APPDATA%\xread\config.toml`. CLI output and paging flags override local defaults. Reject unknown keys, secrets and arbitrary endpoint overrides. These are proposed conservative client limits. A provider's stricter terms or response headers always prevail.

| Key | Type and default | Meaning |
|---|---|---|
| `providers.enabled` | list of provider names, defaults to the reviewed build allowlist | Enable reviewed capabilities only. Candidate set is fx, vx, jina, defuddle and publish. An unreviewed development build defaults to offline fixtures. No account setup is required. |
| `providers.numeric_syndication` | boolean, false | Requires explicit permission for this transport and inclusion in the build's allowed routes. A flag alone grants no permission. |
| `request.connect_s`, `request.read_s`, `request.deadline_s` | integers, 3 / 8 / 30 | One wall-clock budget includes connection, reads, waits, retries and every fallback. |
| `request.max_gets`, `request.max_bytes` | integers, 8 / 4194304 | Hard per-command attempt cap and decoded bytes per response. Count retries and ID lookup calls. |
| `rate.per_host_rpm`, `rate.global_rpm` | integers, 10 / 20 | One request in flight, minimum six seconds between starts per host and three globally. Share pacing across local invocations. |
| `page.limit`, `article.max_pages` | integers, 10 / 3 | Timeline display limit 1–50. Article index requests use 12. Cap automatic index scans at three pages. |
| `cache.disk`, `output.format` | boolean false, enum `text` | Optional local content cache and default presentation. Other formats are `md` and `json`. |

**Scheduling.** Fx documents 1,000 v2 requests per minute per IP and Jina advertised 20 anonymous RPM in the report. Other quotas are uncertain. Apply the lower client limits across all routes, including aliases. Store only host scheduling times and cooldowns in a small SQLite file under `%LOCALAPPDATA%\xread` by default. Reserve start times transactionally. If a wait exceeds the remaining budget, return the best partial result and a retry time. A three-page index scan and one detail request require at least 18 seconds at this pace. Never run providers in parallel for a single target.

**Caching.** Deduplicate identical attempts within one read. When permitted and enabled, cache normalized records by provider, schema version, kind, normalized ID or handle, page size and cursor digest. Suggested maximum TTLs are 15 minutes for posts, Articles and threads, 5 minutes for profiles and ID pairs, and 2 minutes for timelines and index pages. Respect shorter upstream expiry and no-store directives. Recheck policy before cache reads. Do not cache failures, access denials or unresolved IDs as facts. Purge expired entries on startup and support `xread cache clear` for content without resetting cooldowns. Do not serve expired data or resurrect known removals.

**Retries and stopping.** Retry an idempotent GET once for a timeout, connection reset or transient 502/503/504 if budget permits. Use exponential delay starting at one second with up to 500 ms random jitter, subject to the longer pacing interval and any Retry-After. A feature explicitly reported unavailable gets no retry. A generic 404 or empty 500 may justify the next eligible provider. On 429 stop the operation, honor Retry-After as seconds or HTTP date and persist a cooldown, defaulting to 60 seconds when absent. Do not rotate providers to defeat limits. Stop on an authentication wall, explicit restriction, challenge, policy denial, confirmed deletion or protection. Suppress conflicting cached content and avoid mirror recovery in these cases.

**Failure contract.** Validate HTTP 200 responses for application errors, empty bodies, HTML shells and mismatched identities. A provider-specific extraction failure is distinct from an authoritative access restriction. Return exit 0 for an adequate result, 2 for bad input or unsupported capability, 3 for a usable partial result, 4 for no usable source, and 5 for policy, access or rate-limit stops. If all eligible providers fail, return `state=error`, null data, `NO_USABLE_SOURCE` or a more specific code, sanitized provider outcomes and one actionable hint. For example, “Could not verify this profile. Try a known post URL.” Never assert deletion from a lone 404 or emit empty content as success.

## Access conditions

- Limit the product to on-demand reading of public content. The [report's terms review](research.md#interpretation) cites the [October 2026 X Terms](https://legal.x.com/assets/tos/en/2026-10-09/x-terms-of-service-2026-10-09.pdf#page=18) on published interfaces and prior written consent for crawling or scraping. Before enabling a route, document permitted use, applicable X and provider terms, robots directives, display and retention obligations, quota and review date. Disable unclear or disallowed access. Robots permission alone does not grant reuse rights. If official embeds require their own display treatment, offer a link or compliant embed only. Technical feasibility leaves legal clearance unresolved.
- Never collect credentials, browser cookies, guest tokens or API keys. Do not create sessions, automate login, bypass CAPTCHAs, evade geographic or audience restrictions, rotate proxies or recover restricted, deleted, private, protected or subscriber-only material. A third party is no exemption from those rules.
- Use a descriptive user agent, verified TLS, a fixed HTTPS host and route allowlist and no automatic redirects or persisted cookies. Never send local credentials or forward arbitrary URLs to readers. Treat HTML and Markdown as untrusted input. Strip terminal control sequences, escape unsafe markup and allow only safe link schemes.
- Attribute the author, canonical post or Article, provider and retrieval date. Notify users that third-party lookups reveal requested links and handles to those providers. Avoid raw response logs, author dossiers, analytics, bulk exports and redistribution. Restrict optional local storage to the current user, support removal and honor takedowns. Respect copyright, media rights and personal-data obligations.

## Verification and release gates

**Offline suite on every change.** Use synthetic or permission-cleared minimal fixtures, `httpx.MockTransport`, a fake clock and deterministic jitter. Reject unmocked requests. Run `py -3.12 -m unittest discover -s tests/unit` on Windows with the package installed. CI must require no credentials, network or live provider. Check the following cases.

1. Large IDs survive exact JSON round trips. Reject malicious hosts, injected paths, mismatched IDs, cursor reuse across handles and unsafe output. Preserve the true author of a reposted Note.
2. Test Article A with empty post text, B with no inline media and C with rich entities. Cover two- and three-page mapping, repeated cursors, missing authors, a wrong internal ID, preview-only Vx, onboarding disguised as HTTP 200, reader success, emoji offsets and an ordinary Note.
3. Verify author chains with duplicate focal posts, missing parents, branches, cycles, tombstones and unrelated replies. Test grouped timeline entries, stale dates, user ID mismatch, truncated text and widget schema changes.
4. Assert call order and maximum GETs for 404 → Vx success, 500 → fallback, malformed data, access stops, 429 cooldown across invocations, deadline exhaustion, cache expiry, disabled adapters and total failure. Verify stdout JSON, warnings, redaction and exit codes.

**Opt-in live checks.** Require both `XREAD_LIVE=1` and a deliberately selected live test group, with the same access policy and pacing as production. Probe one adapter at a time without fallback or automatic retries so failures remain visible. Use separate small groups instead of running the entire matrix on every build.

| Group | Known target and semantic check |
|---|---|
| Post and media | Fx status 20 must match the requested ID and have text. Vx NASA 2135098332821311956 should yield a photo. Fx 2132163081526493577 should expose a video URL. Do not download files. |
| Profiles and feeds | Fx OpenAI and Vx NASA should identify their handles. Test Fx NASA statuses with count 10 as a volatile probe. If allowed, check numeric 11348282 for dated entries. Check Publish jack/20 for a blockquote. |
| Article and Note | Check Fx 2035334040216113631 for Article ID 2034702043743444992 and ordered body blocks. Independently check Jina and Defuddle author URLs for substantive opening and closing sections. Verify 2135017304492564807 remains a long post. Test index continuation separately within budget. |
| Thread | Fx 1002103360646823936 should contain the focal post and multiple author entries. If added, test Thread Reader 1644127596119195649 and Bird jack/20 for actual content. |
| Discovery, later | Validate Google News RSS structure for the NASA seven-day query. Zero matches is valid. |

**Drift response.** Track provider, capability, HTTP class, latency, required-field presence, parser outcome and item-count range without content or handles. A 200 shell, missing required structure or identity mismatch fails that adapter's check. Unknown optional fields are tolerated. Distinguish rate limits and unstable feeds from parser drift. After two independent permitted checks show the same structural failure, disable the affected capability in the release configuration, review a sanitized fixture, repair the adapter and require a passing canary before re-enabling it. Never loosen identity checks to make a probe pass.

## Delivery order and decision points

Estimates assume one developer and exclude permission review and third-party delays.

| Step | Effort | Exit condition |
|---|---:|---|
| 1. Define route policy, target parser, records, CLI and mock transport | 1 day | Offline CLI rejects invalid input and reports disabled capabilities clearly. |
| 2. Add Fx and Vx post/profile adapters, media, pacing and error handling | 1–1.5 days | A known post, Note and profile normalize correctly. Fallback and stop tests pass. |
| 3. Add Article detail, bounded index lookup, Markdown readers and rendering | 1.5–2 days | All three Article fixture cases, an internal-ID miss and a teaser-only result behave correctly. |
| 4. Add timeline paging, author threads, allowed embed adapters and optional cache | 1.5–2 days | Stale snapshots, incomplete threads and disabled syndication give honest results. |
| 5. Finish Windows packaging, fixture CI, permitted live checks and usage guide | 1 day | Clean install, all offline tests pass, sample reads verified per enabled capability and limitations documented. |

**Total MVP estimate is 6–7.5 developer-days.** Allow another 1–2 days for optional discovery and existing mirror readers after review. If no permitted Article or timeline source passes, mark that feature unavailable and reassess the release scope before advertising coverage.

| Highest risks | Mitigation |
|---|---|
| Permission changes or an absolute ban on opaque upstream authentication | Review each route, keep a narrow allowlist and disclose any resulting loss of capability. |
| Fx changes affecting multiple routes and Defuddle simultaneously | Isolate adapters, test each directly, retain Vx and Jina where independently useful and expose partial outcomes. |
| Wrong identity, misleading freshness or incomplete bodies | Verify paired IDs, prefer returned authors, show source dates and distinguish body, preview, excerpt and snapshot. |
| Rate limits, expired media or unexpected retention of personal data | Bound requests, respect cooldowns, link media only and keep persistent content caching off by default. |

### Questions for the user

1. Is a keyless client sufficient if a hosted provider's own authentication is unknown? A strict end-to-end prohibition would rule out claims of full coverage.
2. Will the tool be for personal local reading or a shared or commercial service? The design assumes personal local use. A shared service needs a separate rights, privacy and capacity review.
3. Is a PowerShell command with Markdown and JSON enough for the first release, or is a paste-a-link interface essential? The estimate assumes the CLI.
