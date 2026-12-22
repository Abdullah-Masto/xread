# Reading public X content without an X account

**Checked 22 December 2026** · Independent HTTP observations from one Windows network, plus current source and documentation review. All dates in the log refer to that day. This is a feasibility study. No service uptime or permission to reuse content is implied.

## Ranked findings

| Rank | Best use | What actually worked without caller credentials | Main limitation |
|---:|---|---|---|
| 1 | [FxTwitter v2](https://api.fxtwitter.com/2/openapi.json) | Known posts, authors, photos, video URLs, long text, three full Articles, paged Article indexes, a 31-post thread and a 93-entry reply page. Some user timelines and media tabs. | Intermittent 404/500 for valid accounts. Search explicitly unavailable. Unofficial. |
| 2 | [X Publish](https://publish.x.com/) and X-hosted embed payloads | oEmbed returned ordinary post text. Numeric user and list embeds returned real posts, timestamps and profile data. | Official embedding and internal widget transport have different support and terms. Some feeds were old, long posts truncated. |
| 3 | [Jina Reader](https://jina.ai/reader/) and [Defuddle](https://defuddle.md/) | Readable Markdown from public post URLs and author Article URLs. Jina also rendered some profile posts. | Only Jina gave profile excerpts. Defuddle uses FxTwitter for some X extraction. Neither resolved the tested internal Article ID. |
| 4 | [VxTwitter](https://github.com/dylanpdx/BetterTwitFix/blob/main/api.md) | Single posts, long text, photo/video URLs and profile JSON including numeric IDs. | Some profiles stale or failed. Article previews only. No verified timeline or search. |
| 5 | [Google News RSS](https://news.google.com/rss/search?q=site%3Ax.com%2FNASA%2Fstatus%20when%3A7d&hl=en-US&gl=US&ceid=US%3Aen) | Selected public X posts via account and topic searches. 11 items for a week of NASA status URLs. | Indexed snippets, Google links, incomplete recall and noisy results. |
| 6 | [Bird.makeup](https://bird.makeup/) and [Thread Reader](https://threadreaderapp.com/) | Some mirrored posts and existing thread pages. | Coverage depends on prior capture or an existing unroll. |

**Self-hosting candidates with no X session by design** include current RSSHub for a narrow user/post subset and FreshRSS XProfiles for user feeds. Both were source-verified. No local deployment was made. None of the sampled public RSSHub or Nitter feeds delivered usable X RSS. No general anonymous X search API passed a live content check.

### Interpretation

- **Anonymous** means no user-supplied key, saved cookies, X account or login in these tests. A hosted vendor may use its own accounts, cached data, commercial access or guest sessions. Its backend cannot be certified account-free by observing the client. Where the stricter requirement applies, distinguish X's published embeds and guest-capable open source from opaque proxies.
- **Guest** means a public client can receive a temporary session without signing into a user account. **Provider key** means vendor signup, possibly billing. **X auth** includes operator accounts on a self-hosted server and X developer credentials. Free access and permission for automated reuse are separate questions.
- Each service below is hosted unless self-hosting is discussed. Unpriced anonymous requests cost the tester nothing. Where no quota or price is given, it was not established. Successful GETs measure availability on this network, not capacity, completeness, regional availability or a service guarantee.
- **Terms matter.** [X Terms, October 2026](https://legal.x.com/assets/tos/en/2026-10-09/x-terms-of-service-2026-10-09.pdf#page=18) restrict access to published interfaces under applicable conditions and expressly prohibit crawling or scraping without prior written consent. Treat undocumented transport, scraping, mirrors and redistribution as high-risk dependencies. A public response, open-source license or paid proxy does not establish a right to collect, republish or retain another person's work. [X's Article help](https://help.x.com/en/using-x/articles) describes audience restrictions. No private, protected, deleted or subscriber-only access was tested or assumed. Respect rate limits, removal requests, copyright, privacy and each provider's terms. No CAPTCHA solving, proxy rotation or login bypass was used.

## Articles and long posts

The critical distinction is between the **publishing post ID** and **the internal Article ID**. Current examples of `x.com/{handle}/article/{number}` rendered with the publishing post ID. A link using `x.com/i/article/{number}` may carry the internal ID. The path alone does not establish what the number identifies.

| Test | Public author URL with post ID | Internal Article ID | FxTwitter status result |
|---|---|---|---|
| A · March 21 | [0xRicker](https://x.com/0xRicker/article/2035334040216113631) · `2035334040216113631` | `2034702043743444992` | [59 blocks](https://api.fxtwitter.com/2/status/2035334040216113631), 5,882 text characters, 7 media entities |
| B · March 23 | [coreyganim](https://x.com/coreyganim/article/2036070952987988290) · `2036070952987988290` | `2036066202166976512` | [98 blocks](https://api.fxtwitter.com/2/status/2036070952987988290), 7,433 characters, 0 separate media entities |
| C · December 12 | [0xRicker](https://x.com/0xRicker/article/2131775609281949913) · `2131775609281949913` | `2131763390485819392` | [114 blocks](https://api.fxtwitter.com/2/status/2131775609281949913), 8,790 characters, 17 media entities |

A and B came from [published regression examples](https://github.com/kepano/defuddle/issues/208). C came from the live author index. Character counts sum block text without inserted separators. Full body means substantive content through the closing sections or structured blocks, without a claim of exact visual fidelity, every embedded item or parity with an authenticated view.

- **Structured bodies.** `https://api.fxtwitter.com/2/status/{post_id}` returned `status.article`. Legacy `https://api.fxtwitter.com/{handle}/status/{post_id}` and `https://api.fxtwitter.com/status/{post_id}` expose `tweet.article`. On A the ordinary text was empty. Fields included `id`, `title`, `preview_text`, `cover_media`, `content.blocks`, `content.entityMap` and `media_entities`. Headers, lists, quotations and atomic blocks were present. URL-only post text can also be a link to an Article. The API's literal `/{handle}/article/{id}` path failed even with a valid post ID.
- **Index and ID mapping.** `https://api.fxtwitter.com/2/profile/{handle}/articles?count=12` gives `results[].id` and `results[].article.id` together. In a successful run the first two 0xRicker pages each held 12 records, finding A on page 2. Three 12-record coreyganim pages found B on page 3. Subsequent requests included the preceding `cursor.bottom` as `cursor`. All five were HTTP 200. C appeared on page 1. The first 12 0xRicker records had no body blocks. A separate index request returned 404 and a request for 50 yielded 12. This lookup is conditional on knowing the author and reaching the relevant page.
- **Reader URLs.** [Jina A](https://r.jina.ai/https://x.com/0xRicker/article/2035334040216113631) and [Defuddle A](https://defuddle.md/https://x.com/0xRicker/article/2035334040216113631) included opening and closing material. Both also returned long bodies for B. Jina returned C via both author URL forms. Microlink identified A's canonical author URL with the post ID. Jina's `/i/article/` tests hit onboarding, including a separate Dan Koe example. Defuddle's `/i/article/{post_id}` worked for A because the number could be looked up as a post. The internal number gave a shell. Substituting each of the three internal IDs into FxTwitter v2 status gave 404. **No verified universal reverse lookup for an internal ID alone.**
- **Previews and missing coverage.** VxTwitter returned A's title, cover and preview, and a short link as the normal text. B and C also lacked blocks. oEmbed returned a short link for A and 404 for its author Article URL. Raw X HTML was a script shell. Nitter source has Article routes but public checks failed. No full Article came from RSSHub, Thread Reader, Bird.makeup or the archive samples. Empty Wayback lookups do not establish that no alternate snapshot exists.
- **Long posts or Notes.** [Noam Brown's post](https://x.com/polynoamial/status/2135017304492564807) appeared in OpenAI's feed. Fx returned 4,004 characters with an expanded trailing link, Vx 3,923 through the closing prose, Jina and Defuddle the concluding text. No Article object was needed. oEmbed ended with an ellipsis. An [OpenAI post](https://x.com/OpenAI/status/2135114759423078503) gave 502 Fx characters and 449 Vx characters. Link expansion changes lengths. A feed may contain another author's repost and a URL's handle can be misleading. IDs are decimal strings, often beyond JavaScript's safe integer precision.

## X-hosted access and embed services

### Publish, widgets and syndication

| Host and path | Coverage and test | Access, stability and scope |
|---|---|---|
| `https://publish.x.com/oembed?url={encoded_public_URL}&omit_script=true` | [Jack](https://publish.x.com/oembed?url=https%3A%2F%2Fx.com%2Fjack%2Fstatus%2F20) and NASA returned author, canonical URL and blockquote HTML. A reply with `hide_thread=false` still exposed just one blockquote in raw JSON. | Anonymous official embed method. `publish.twitter.com/oembed` redirects. Both twitter.com and x.com inputs passed. No guaranteed text completeness or profile stats. |
| `https://api.twitter.com/1/statuses/oembed.json?id={id}` | Legacy alias returned Jack text. | Anonymous in this check. Legacy status-show API failed. |
| `https://platform.twitter.com/widgets.js` and `https://platform.twitter.com/embed/Tweet.html?id={id}` | Script and boot page respond. Profile/list oEmbed returned an anchor, not embedded posts in the response. | Hosted rendering, no local data API or verified script-rendered timeline in these two GETs. |
| `https://syndication.twitter.com/srv/timeline-profile/user-id/{numeric_user_id}` | [NASA](https://syndication.twitter.com/srv/timeline-profile/user-id/11348282) 20 entries, [OpenAI](https://syndication.twitter.com/srv/timeline-profile/user-id/4398626122) 20, [Jack](https://syndication.twitter.com/srv/timeline-profile/user-id/12) 101. | Anonymous widget transport, undocumented dependency. NASA included Dec 21 posts. Jack's leading dates were 2024, 2020, 2019. Ordering and recency vary. |
| `https://syndication.twitter.com/srv/timeline-list/list-id/{list_id}` | [Best in Energy](https://syndication.twitter.com/srv/timeline-list/list-id/711104096506216448) 77 distinct entries, another [public list](https://syndication.twitter.com/srv/timeline-list/list-id/1502570462752219136) 55. Both had Dec 22 timestamps. | Anonymous public lists. Counts are snapshots. No exhaustive pagination verified. |
| `https://syndication.twitter.com/srv/timeline-profile/screen-name/{handle}` | NASA, OpenAI, jack and elonmusk all returned 429. | Handle variant unavailable here. No quota inferred. |
| `https://cdn.syndication.twimg.com/tweet-result?id={id}&lang=en&token={widget_value}` | Forbidden with and without a parameter, including a [react-tweet](https://github.com/vercel/react-tweet/blob/main/packages/react-tweet/src/api/fetch-tweet.ts)-style value. [Vercel demo](https://react-tweet.vercel.app/api/tweet/20) returned JSON for 20 but HTTP 400 for A and the long post. | Internal endpoint. Demo may be cached, unsuitable as a guaranteed API. React component is self-hostable, low setup. |
| `https://cdn.syndication.twimg.com/timeline/profile?screen_name={handle}`, `/timeline/conversation?id={id}` | Both 200 with zero bytes. Two `/srv/timeline-conversation/…` shapes gave 404. | No working conversation feed here. Legacy `syndication.twitter.com/tweets.json` and follow-button info also empty. |
| `https://x.com/{handle}/status/{id}`, `/{handle}`, `/search?q={q}` | Direct unauthenticated GETs gave JavaScript shells. Mobile and old hosts redirected. Browser-rendered public content can differ, as Jina shows. | No full interactive browser test. No native RSS at the old sample paths. |
| `https://x.com/i/moments/{id}` | Legacy [Moment oEmbed](https://publish.x.com/oembed?url=https%3A%2F%2Ftwitter.com%2Fi%2Fmoments%2F650667182356082688) exposed a title and anchor, direct page a shell. | [Creation retired for most users](https://www.engadget.com/twitter-sunsets-moments-feature-232038071.html). No verified collection body. |

The five positive numeric payloads were HTML containing a JSON script with ID `__NEXT_DATA__`. The observed path was `props.pageProps.timeline.entries[].content.tweet` with `id_str`, `created_at`, `full_text` and a user object with bio, avatar URL, name, follower and friend counts. The 20 OpenAI entries had a maximum `full_text` length of 303. No `note_tweet` or `article_results` strings occurred in any of these five samples. The widget transport is a useful observation about X embeds, with no established license here for extracting or redistributing it.

### FxEmbed and BetterTwitFix

[FxEmbed API documentation](https://github.com/FxEmbed/FxEmbed/blob/main/docs/src/content/docs/api/introduction.mdx) specifies **1,000 requests per minute per IP for v2**. This ceiling was not load-tested. Caller access was free and keyless. [Live schema](https://api.fxtwitter.com/2/openapi.json) and [repository spec](https://github.com/FxEmbed/FxEmbed/blob/main/docs/specs/fxtwitter-openapi.json) distinguish the following routes under `https://api.fxtwitter.com/2`.

| Path | Observed coverage |
|---|---|
| `/status/{id}` | Single complete status, author and rich entities, including Article blocks and long text where present. Legacy URLs discussed above. |
| `/thread/{id}` | [Naval](https://api.fxtwitter.com/2/thread/1002103360646823936) returned a 31-entry author thread. |
| `/conversation/{id}?cursor={cursor}` | [Same root](https://api.fxtwitter.com/2/conversation/1002103360646823936) returned one focal thread entry, 93 reply entries and a continuation cursor. No all-replies claim. Jack also returned conversation JSON. |
| `/profile/{handle}` and legacy `/{handle}` at API root | OpenAI, 0xRicker and elonmusk succeeded in v2. NASA and jack sometimes gave false 404s despite valid posts. Author objects often contained the desired stats. |
| `/profile/{handle}/statuses?count={n}&cursor={cursor}` | OpenAI returned 13 entries in one default request and 500 in another. OpenAI and NASA with count 10 returned 200 then 404 and 500 respectively. Jack worked. A profile 404 is inconclusive. |
| `/profile/{handle}/media`, `/profile/{handle}/articles` | Positive media runs had 15 OpenAI and 10 NASA items. Article pagination verified separately. |
| `/search?q={query}`, `/search/users?q={query}`, `/typeahead?q={query}`, `/status/{id}/quotes` | Each returned 503 with an explicit unavailability message. `/trends` gave 200 and an empty array. No public general search. |
| `/profile/{handle}/about`, `/followers`, `/following` under the profile path and `/status/{id}/reposts` | Present in spec. Not live-verified. Counts already appeared in user objects. |

[FxEmbed self-hosting](https://github.com/FxEmbed/FxEmbed/blob/main/docs/src/content/docs/deployment/index.mdx) targets Cloudflare Workers, Node and Wrangler. Medium setup for the wrapper. Backend credential and connection requirements for full parity with the hosted service were not independently verified. [Configuration](https://github.com/FxEmbed/FxEmbed/blob/main/docs/src/content/docs/deployment/configuration.mdx) groups `fxtwitter.com`, `fixupx.com` and `twittpr.com` as embed domains. Their `/{handle}/status/{id}` pages had metadata for Jack. `d.` direct media, `t.` text and `i.` instant-view variants are presentation routes. A's responses lacked the full body in ordinary HTTP. `api.fixupx.com` failed to resolve in testing. These aliases do not give independent coverage.

[VxTwitter / BetterTwitFix](https://github.com/dylanpdx/BetterTwitFix) served `https://api.vxtwitter.com/{handle}/status/{id}`, `/status/{id}` and `/{handle}`. NASA's JSON exposed name, creation date, description, numeric ID, location, follower/following counts, avatar and post count. Its `fetched_on` corresponded to December 19, three days before testing. Jack and OpenAI worked. 0xRicker returned a 500 profile extraction error. The two guessed timeline paths failed. Hosted anonymous API, unknown quota, self-hostable with moderate maintenance and unverified upstream parity. The normal `vxtwitter.com` HTML was a redirect stub. No separate documented universal API under the generic name BetterTweetEmbed was verified.

**Media evidence.** [NASA photo post](https://api.fxtwitter.com/2/status/2135098332821311956) supplied a 1920 × 1280 photo with alt text. Its [CDN JPEG](https://pbs.twimg.com/media/HaFknngWcAAIG4c.jpg?name=orig) returned 156,264 bytes. [NASA video post](https://api.fxtwitter.com/2/status/2132163081526493577) yielded a 71.716-second MP4 URL on both Fx and Vx. Local yt-dlp simulation independently resolved the same media ID `2132162894628290560`. CDN links on `pbs.twimg.com/media/{key}.{ext}` and `video.twimg.com/…` require prior discovery, can expire and convey no redistribution rights.

## RSS, Atom and alternative front ends

### RSSHub

The [route directory at the observed revision](https://github.com/DIYgod/RSSHub/tree/765ad62253b78cd9a9fbe11a259857282b1819b6/lib/routes/twitter) contains the following routes under `https://{rsshub-host}/twitter`. Brackets represent optional segments. Public instances can run older code, disable routes or lack operator credentials.

| Template | Coverage | No-account assessment |
|---|---|---|
| `/user/{handle}[/{routeParams}]` | Recent posts | Current [user route](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/user.ts) supports a logged-out subset. Explicit reply inclusion, forced repost inclusion and custom count require a configured backend. |
| `/tweet/{handle}/status/{post_id}[/{original}]` | One post, potentially some replies | [Correct route](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/tweet.ts) has a logged-out code path. Neither `/tweet/{id}` nor `/user/{handle}/tweet` is a separate single-post route. The user segment also documents a plus-prefixed numeric user ID. |
| `/keyword/{query}[/{routeParams}]` | Keyword, hashtag, search operators | Configured backend. No separate `/search` file. |
| `/list/{list_id}[/{routeParams}]` | Public list | Configured backend. |
| `/media/{handle}[/{routeParams}]`, `/likes/{handle}[/{routeParams}]` | Media tab, likes | Configured backend. A route definition does not make private likes readable. |
| `/home[/{routeParams}]`, `/home_latest[/{routeParams}]` | Personalized feeds | Account-specific access. |
| `/trends[/{woeid}]`, `/spaces/{username}` | Location trends, Spaces | [Trends](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/trends.ts) checks consumer credentials. [Spaces](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/spaces.ts) documents an X auth token. |

[Backend selection](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/api/index.ts) gives logged-out implementations only to user info, user tweets and one tweet. [Logged-out reader](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/api/logged-out-api/api.ts) describes approximately five originals plus a pinned item in the HTML case, and a switch to client rendering observed December 18. [Guest fallback](https://github.com/DIYgod/RSSHub/blob/master/lib/routes/twitter/api/logged-out-api/guest.ts) documents roughly 50 user timeline calls per 15 minutes per guest token, an implementation estimate only. The reader handles Note text. No dedicated Article route or structured Article body handling was found there. Other calls depend on configured third-party, X web or developer access. Self-hostable, moderate server effort and substantial upstream churn.

**Public results.** `rsshub.app` ultimately redirected sampled Twitter routes to Google's 404 page. `rsshub.rssforever.com` had a working homepage but returned 503 configuration or route errors on the user, status, Article post, long post, keyword, list, media, likes, trends, Spaces and home checks. `rsshub.feeded.xyz` went to a domain sale page. Two additional instances failed or challenged the request. This evidence does not negate the newer upstream logged-out code.

### Nitter, XCancel, Twiiit and other viewers

- [Upstream Nitter](https://github.com/zedeus/nitter) was archived in GitHub metadata, last push October 9. [nitter.net](https://nitter.net/) served the maintainer's legal notice at profile, post, Article and search paths, with 410 for feeds. [XCancel](https://xcancel.com/) explicitly reported suspension, HTTP 451 across those categories. The sampled Poast domain failed DNS/connection checks. These are service-specific results.
- Nitter traditionally serves `/{handle}`, `/{handle}/status/{id}`, `/{handle}/with_replies`, `/{handle}/media`, `/{handle}/articles`, `/search?f=tweets&q={query}` and `/i/lists/{list_id}`. [RSS routes](https://github.com/zedeus/nitter/blob/master/src/routes/rss.nim) include `/{handle}/rss`, `/{handle}/{tab}/rss` (with_replies, media, search or articles), `/search/rss?f=tweets&q={query}`, `/i/lists/{id}/rss` and `/{handle}/lists/{slug}/rss`. RSS is instance-dependent. An articles-only feed has no multi-user variant in that code.
- [Article router](https://github.com/zedeus/nitter/blob/master/src/routes/article.nim) renders `/i/article/{id}` and redirects `/{handle}/article/{id}` and `/{handle}/status/{id}/article` to it. This establishes intended support, not successful delivery on a current instance. [Session code](https://github.com/zedeus/nitter/blob/master/src/auth.nim) and [deployment](https://github.com/zedeus/nitter/blob/master/compose.yml) depend on operator sessions. High-maintenance Nim/Redis or container deployment with X accounts. Visitors may be anonymous even where operators cannot be.
- [Instance monitor](https://status.d420.de/api/v1/instances) reported `nitter.netbub.com` healthy with RSS and linked [Shitter](https://codeberg.org/shitter/shitter) version 2026.12.12. A later monitor GET returned 429. Direct profile, search, post, feed and Article GETs on that host hit a block. `nitter.jaydenha.uk` returned a browser check or 429. `nitter.meowing.monster` failed connection. `nitter.tiekoetter.com`, `nitter.space` and `nitter.privacyredirect.com` were blocked or reset. No conclusion about interactive users elsewhere or independent guest-only fork support.
- [Twiiit](https://twiiit.com/) claimed three live instances. `https://twiiit.com/{handle}[/status/{id}]` redirected to `shitter.privacy2026.st` or `nuku.trabun.org`, both challenged. It has no independent data. [LibreRedirect](https://github.com/libredirect/browser_extension), [X-to-Nitter redirect](https://github.com/bryanvillarin/x-to-nitter-redirect), bookmarklets and hostname-rewrite bots share the destination's limits.
- `https://twstalker.com/{handle}`, `/search?q={q}` and status paths, `https://www.sotwe.com/{handle}` and TwitterViewer returned challenges. Twuko failed TLS. [GetXAPI's viewer](https://www.getxapi.com/tools/twitter-viewer) loaded a free profile/search form. Actual anonymous result delivery in that UI remains unverified. Twitonomy, Tweet Binder and Social Searcher returned analytics pages or a Google search form. None was verified as a keyless structured source.

### Feed generators and bridges

| Service | Access, coverage, cost and limits | Evidence |
|---|---|---|
| [RSS-Bridge](https://github.com/RSS-Bridge/rss-bridge/blob/master/bridges/TwitterBridge.php) | PHP self-hosting, low installation effort, fragile Twitter connector. `{base}/?action=display&bridge=Twitter&context=By+username&u={handle}&format=Atom`. Keyword context `By+keyword+or+hashtag&q={q}`, list context `By+list+ID&listid={id}`. | Public `rss-bridge.org/bridge01/` returned 500 for users, a keyword and a list. Upstream 404s observed. Site states noncommercial and max 10k requests/day. |
| [FreshRSS XProfiles](https://github.com/shcheglovnd/FreshRSS-xExtension-XProfiles) | Free extension, modest setup with FreshRSS. Accepts X profile URLs, stores seen posts. Current README describes HTML plus guest fallback. | Source reviewed, runtime unverified. No verified search or Article body. |
| [Open RSS](https://openrss.org/x.com/NASA) | `https://openrss.org/x.com/{handle}`. Free provider token via email. | HTTP 503 with token instructions. No anonymous feed. |
| [RSS.app](https://rss.app/rss-feed/create-twitter-rss-feed) | Previously advertised profile, hashtag and search generation. [Free plan](https://help.rss.app/en/articles/11164162-guide-to-the-free-plan) covers two native feeds. [Pricing](https://rss.app/pricing) displayed Basic at $8.32/month billed annually. Generated feed URLs generally use a provider ID. | Live X-generator page returned 404 despite indexed copy. No current X-specific entitlement or working feed confirmed. |
| [FetchRSS](https://fetchrss.com/prices) | Signup, general feed builder. Free five feeds with daily refresh, Basic $4.95/month. | `/twitter` redirected home. No current X support confirmed. |
| [PolitePol / PolitePaul](https://politepaul.com/en/prices) | Generic selector-based web feeds. Three free feeds every 90 min without scripts. Paid plans from $5/month. | Old domain redirected. Script-only X pages limit plain extraction. No working X feed verified. |
| [Weir](https://weirapp.io/blog/twitter-rss-feed) | Provider-account monitors for users, lists and searches with feed URLs. [Pricing](https://weirapp.io/pricing) advertised 2,000 monthly free credits and $10 for 60,000, with separate monitor economics. | Guide and pricing responded. No account created and no monitor run. |
| [Google Alerts](https://www.google.com/alerts) and ordinary feed readers | Account-based monitoring of indexed pages or pre-existing feeds. | Sign-in page observed. A reader alone adds no X access. |

No arbitrary public `/{handle}.rss` or `.atom` service was demonstrated to be a complete X user feed. A private generated feed URL can contain a bearer secret even where the feed reader sees no login prompt.

## Search, readers and archives

### Discovery

- [Google News RSS](https://news.google.com/rss/search?q=site%3Ax.com%2FNASA&hl=en-US&gl=US&ceid=US%3Aen) accepted `https://news.google.com/rss/search?q={encoded_query}&hl=en-US&gl=US&ceid=US:en`. The query `site:x.com/NASA` returned 100 items attributed to x.com, including a profile entry. `site:x.com/NASA/status when:7d` returned 11. Its leading solstice item matched NASA's Dec 21 photo post independently found on Fx, Vx, syndication and Bird.makeup. The links were opaque Google News links. `site:x.com "Mars" when:7d` gave 100 X items, only 75 with Mars in their titles. The exact phrase tested for Article A gave zero. This is free, selective index discovery. There is no verified completeness, chronological guarantee, fixed limit or full Article body.
- [Bing](https://www.bing.com/search?q=site%3Ax.com%2FNASA%2Fstatus%2F+solstice) HTML and `/search?format=rss&q={query}` responded but ignored the target constraint in the sample. All ten RSS links were off X. Google HTML returned a script prompt. `https://html.duckduckgo.com/html/?q={query}` returned a challenge. Engine snippets can identify URLs but are stale or truncated and subject to search-provider terms.
- [Yahoo Japan Realtime](https://search.yahoo.co.jp/realtime/search?p=NASA) is a regional public search candidate. `?p={query}` and `/realtime/search/tweet/{id}` returned an EEA/UK unavailability notice on this network. [Trends24](https://trends24.in/united-states/) rendered country and worldwide topics by hour, without a verified matching post stream. GetDayTrends and TwitTrend were blocked. Trending terms, account timelines and full-text search answer different questions.
- X search, Jina-wrapped X search and hashtag links, Fx search, Nitter, RSSHub and RSS-Bridge produced no usable anonymous X-wide search. Commercial product and integration claims are listed separately below.

### Readers

| Method | Capabilities, access and constraints |
|---|---|
| `https://r.jina.ai/https://x.com/{handle}/status/{post_id}` | [Reader](https://jina.ai/reader/) rendered normal posts, long text, Articles, some conversation material and partial profile text. [NASA](https://r.jina.ai/https://x.com/NASA) and OpenAI lacked stable individual status links in the returned excerpts. Search, hashtag and author Articles tab hit onboarding. Public limit advertised at 20 RPM without a key. [Self-hostable code](https://github.com/jina-ai/reader), browser infrastructure required. Hosted results may be cached. |
| `https://defuddle.md/https://x.com/{handle}/status/{post_id}` | Post, Note, image links and Article Markdown. Profile failed. No key in tests, quota unverified. [Extractor](https://github.com/kepano/defuddle/blob/main/src/extractors/x-oembed.ts) includes FxTwitter and oEmbed paths. Lightweight local JS/CLI possible. |
| `https://api.microlink.io/?url={encoded_url}` | Jack's text and Article metadata, canonical URL, cover and preview. No full Article. Keyless in tests. [Pricing](https://microlink.io/pricing) also describes a registered free key tier. Anonymous quota unconfirmed. |
| [URLToText](https://urltotext.com/documentation/api-docs/url-to-text/) | `POST https://urltotext.com/api/v1/urltotext/`, provider token and credits. Supports JS rendering. Public form loaded. No X extraction confirmed. `micropull.com` returned a lander redirect script. No identifiable working Micropull X reader was established. |
| [Thread Reader App](https://threadreaderapp.com/thread/1644127596119195649.html) | `/thread/{post_id}.html` served an already-unrolled three-post thread anonymously. `/user/{handle}` returned thread indexes and `/search?q=NASA` a lookup form. Naval's root showed an unavailable message. A and a recent post redirected to authentication. No assumption of on-demand unrolling, search or Article support. [Unrollnow](https://unrollnow.com/) gave 503, Typefully's tested ID path 404 and Twtext a connection failure. |
| [x2md](https://github.com/yshmarov/x2md), [xview-readonly](https://github.com/EdgeOfAssembly/xview-readonly), [ultimate-twitter-reader](https://github.com/ooocm9/ultimate-twitter-reader) | Recent local readers and wrappers, low to moderate setup. x2md combines Fx status, Article and media with Nitter conversation data. xview and the reading skill depend on public providers. Reviewed only. No independent coverage beyond their sources. |

### Archives

| Method | Anonymous result and limitations |
|---|---|
| [Wayback availability](https://archive.org/wayback/available?url=twitter.com%2Fjack%2Fstatus%2F20), `https://web.archive.org/cdx/search/cdx?url={url}&output=json`, `https://web.archive.org/web/{timestamp}/{url}` | Jack had an available snapshot pointer, while CDX and replay returned 429. NASA lookup timed out inside HTTP 200. No closest snapshot for A's status, internal URL, author URL or B's author URL. A snapshot can preserve only a JS shell. |
| `https://archive.today/{full_url}`, `https://archive.ph/{full_url}` | CAPTCHA on the post and Article samples. Existing captures might still be manually readable elsewhere. |
| `https://ghostarchive.org/search?term={encoded_url}` | Cloudflare 403 for the post and Article checks. No archived body verified. |
| Legacy search caches | Google cache URL landed on Search. [Google](https://searchengineland.com/google-search-officially-retires-cache-link-437122) and [Bing](https://searchengineland.com/bing-officially-removes-cache-link-from-search-results-449220) retired cache links. Snippets remain separate from full-page archives. |

These are hosted, opportunistic historical sources. No new snapshot submission was made. Local archiving software cannot supply historical pages it never captured.

## Federation, chat and cross-posts

- [Bird.makeup](https://bird.makeup/@nasa) exposed profiles and public HTML at `https://bird.makeup/@{handle}/{post_id}` and `/users/{handle}/statuses/{post_id}`. [Jack](https://bird.makeup/@jack/20) and [NASA](https://bird.makeup/@nasa/2135098332821311956) worked, including NASA's photo. A and the tested long post were missing. The profile's follower figure describes Fediverse subscribers. The sampled RSS and outbox URLs returned 404. No complete index or guaranteed delivery.
- [Bluesky native RSS](https://bsky.app/profile/did:plc:ewvi7nxzyoun6zhxrhs64oiz/rss) worked as a control with a DID. The tested NASA handle URLs failed, and the guessed Bridgy profile failed an actual public profile lookup. Public Bluesky search returned 403 here. A mirror must really exist, and other posts on Bluesky are independent publications. [tweets-2-bsky](https://github.com/j4ckxyz/tweets-2-bsky) uses operator X cookies and a Bluesky destination. [Bridgy](https://brid.gy/) offers social integrations. [Bluenews](https://www.bluenews.app/) is a Bluesky-oriented news service, returned 521 and supplied no verified X mirror.
- [Telegram public channel previews](https://t.me/s/Elon_Musk) use `https://t.me/s/{channel}[?before={message_id}]`. The example had X status links. [NASA News](https://t.me/s/nasa_news) was a public unofficial news channel with no such links in the sample. These are editorial mirrors, with uncertain provenance and omissions. No general handle-to-channel mapping.
- [Feedshift, formerly TweetShift](https://feedshift.io/) advertises Discord feeds for accounts, hashtags and keywords, requires Discord setup and advertises account linking. Free tier plus paid plans from $25/year in the observed page. A bot posting previews into a server does not establish a public X API. No bot installed or message sent.

## Self-hosted tools and maintenance

The following dates are GitHub repository **last push dates**, sampled via `https://api.github.com/repos/{owner}/{repo}` on the check date. They can reflect unrelated branches or changes. Source review is not an end-to-end pass.

| Project | Last push | Scope, authentication and difficulty |
|---|---|---|
| [FxEmbed](https://github.com/FxEmbed/FxEmbed) / [BetterTwitFix](https://github.com/dylanpdx/BetterTwitFix) | Dec 22 / Dec 17, 2026 | Hosted endpoints tested. Moderate self-host setup, upstream parity unverified. |
| [RSSHub](https://github.com/DIYgod/RSSHub) / [RSS-Bridge](https://github.com/RSS-Bridge/rss-bridge) / [FreshRSS XProfiles](https://github.com/shcheglovnd/FreshRSS-xExtension-XProfiles) | Dec 22 / Dec 21 / Dec 19, 2026 | See RSS section. Public instance failures and current source capabilities differ. |
| [Nitter](https://github.com/zedeus/nitter) | Oct 9, 2026, archived | Real operator sessions, high overhead. Public forks vary. |
| [twscrape](https://github.com/vladkens/twscrape) | Dec 17, 2026 | Search, timelines, users, post details. README explicitly requires authorized X accounts. Python, medium to high operational burden. |
| [twitter-api-client](https://github.com/trevorhobenshield/twitter-api-client) | May 22, 2024 | Historical Python client. Limited guest examples, authenticated cookies for broader features. No current guest search or Article test. High breakage risk. |
| [snscrape](https://github.com/JustAnotherArchivist/snscrape/issues/846) | Nov 15, 2023 | Legacy anonymous scraping, [reported search failures](https://github.com/JustAnotherArchivist/snscrape/issues/760). Easy package installation, no verified current X functionality. |
| [Twikit](https://github.com/d60/twikit) | Mar 10, 2026 | Standard client uses login. Its [guest client](https://github.com/d60/twikit/blob/main/twikit/guest/client.py) defines user, post, highlights and user-timeline lookups. No verified current anonymous search. Python, moderate maintenance. |
| [gallery-dl](https://github.com/mikf/gallery-dl/blob/master/gallery_dl/extractor/twitter.py) | Dec 22, 2026 | Media extraction with guest and cookie branches. [Guest failures reported](https://github.com/mikf/gallery-dl/issues/9505). CLI easy, no local run. Do not assume complete account media access. |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/twitter.py) | Dec 22, 2026 | Easy local public video extraction. Installed 2026.08.19, no config, cache disabled, simulate only. NASA clip resolved to MP4, no file downloaded. Media-specific, not profile/search/Article retrieval. |
| [Defuddle](https://github.com/kepano/defuddle) / [Jina Reader](https://github.com/jina-ai/reader) / [react-tweet](https://github.com/vercel/react-tweet) | Nov 21 / Dec 16 / Sep 24, 2026 | Hosted samples above. Local code inherits transport and rendering limitations. |
| [x2md](https://github.com/yshmarov/x2md) / [LibreRedirect](https://github.com/libredirect/browser_extension) | May 25 / Dec 20, 2026 | Local wrappers, low setup. Destination availability is decisive. |

Source code generally has no per-request license fee. Hosting, browser execution, paid API subscriptions and operator accounts are separate costs. No software was installed for these checks.

## Services requiring signup, payment or X credentials

| Provider | Representative interface | Authentication and observed commercial status |
|---|---|---|
| [X API](https://docs.x.com/x-api/getting-started/pricing) | `https://api.x.com/2/tweets/{id}`, `/2/users/by/username/{handle}`, `/2/users/{id}/tweets`, [search](https://docs.x.com/x-api/posts/search/introduction) at `/2/tweets/search/recent?query={query}` | X developer account and application credentials, even when app-only. Three unauthenticated checks returned 401. Published read prices $0.005/post and $0.010/user with pay-per-use limits. Outside strict scope. |
| [SocialData](https://docs.socialdata.tools/getting-started/pricing/) | `https://api.socialdata.tools/twitter/tweets/{id}`, [search](https://docs.socialdata.tools/reference/get-search-results/) at `/twitter/search?query={query}`, user and timeline endpoints | Bearer key, 401 without it. Typically $0.0002 per returned post or profile, positive balance required. [Rate documentation](https://docs.socialdata.tools/getting-started/rate-limits/) states 120 requests/min across endpoints. No paid response or Article body verified. |
| [TwitterAPI.io](https://twitterapi.io/) | `https://api.twitterapi.io/twitter/tweets?tweet_ids={ids}` | **410 Gone**. The [live response](https://api.twitterapi.io/twitter/tweets?tweet_ids=20) and homepage report permanent discontinuation effective December 19, 2026. Historic free tiers and pricing are obsolete. |
| [APIDance](https://doc.apidance.pro/tweetdetail-11279131e0) | `https://api.apidance.pro/graphql/TweetDetail?variables={encoded_json}`, [UserTweets](https://doc.apidance.pro/usertweets-11279299e0) | Provider API key. HTTP 200 with application code 401 on a keyless request. [Vendor](https://doc.apidance.pro/twitter-api-2361849f0) directs customers to purchase access. No reliable fixed public rate established. |
| [GetXAPI](https://docs.getxapi.com/docs/tweets/advanced-search) | `https://api.getxapi.com/twitter/tweet/advanced_search?q={query}&product=Latest` | Bearer key required, 401 observed. Viewer advertises $0.10 introductory credit and about $0.001 per call. [Pricing](https://www.getxapi.com/pricing) varies by pack. Its web UI is separate. |
| Weir and generic scraping or marketplace APIs | Account/list/search monitors, managed extractors or third-party API plans | A free quota still involves signup. No authenticated tests, purchases, billing records, account creation or monitoring subscriptions. |

## Verification log · 22 December 2026

**406 HTTP observations below**, including repetitions, negatives, legacy URLs, documentation controls and product pages. They are individual observations, not that many independent methods. Each row is an HTTPS GET with redirects followed. Prefix the request column with `https://`. Bytes are decoded response-body bytes from the HTTP client, not wire transfer or text character counts. A dash means no final HTTP result, with transport failure shown in the last column. A missing route, block, timeout, 429 or service notice does not establish global failure. The table excludes malformed local calls subsequently corrected, irrelevant domains, and most source fetches. Other structural inspections and repeated requests are summarized separately. Access was from the workspace network using Python Requests without supplied authentication, persistent cookies or JavaScript execution. No external service uptime was continuously monitored.

### Additional content checks from separate requests

| Request or test | HTTP | Confirmed result |
|---|---|---|
| `syndication.twitter.com/srv/timeline-profile/user-id/11348282` | 200 | 20 distinct NASA posts, 151,309 bytes |
| `syndication.twitter.com/srv/timeline-profile/user-id/4398626122` | 200 | 20 distinct OpenAI posts, 136,895 bytes |
| `syndication.twitter.com/srv/timeline-profile/user-id/12` | 200 | 101 distinct Jack posts, 308,133 bytes |
| `syndication.twitter.com/srv/timeline-list/list-id/711104096506216448` | 200 | 77 distinct post IDs, 604,997 bytes |
| `syndication.twitter.com/srv/timeline-list/list-id/1502570462752219136` | 200 | 55 distinct post IDs, 350,385 bytes |
| `syndication.twitter.com/srv/timeline-profile/screen-name/OpenAI`, `…/NASA?lang=en` | 429 | Rate-limited text |
| `api.fxtwitter.com/2/profile/0xRicker/articles?count=12` and continuation | 200 × 2 | Article A mapped on page 2 |
| `api.fxtwitter.com/2/profile/coreyganim/articles?count=12` and continuations | 200 × 3 | Article B mapped on page 3 |
| `api.fxtwitter.com/2/profile/OpenAI/statuses` | 200 then 500 | 13 posts on success, empty error on repeat |
| `api.fxtwitter.com/2/profile/NASA/statuses` | 404 | Separate request without count |
| `api.fxtwitter.com/2/profile/0xRicker/statuses?with_replies=true` | 500 | Empty error |
| `api.fxtwitter.com/2/profile/0xRicker/articles?count=50` | 200 | 12 records and cursor |
| `api.fxtwitter.com/2/profile/NASA/media?count=5` | 200 then 404 | Successful payload then empty error |
| `api.vxtwitter.com/polynoamial/status/2135017304492564807` | 200 | 3,923 characters with closing prose |
| `status.d420.de/api/v1/instances` | 200 then 429 | Monitor listed a healthy fork, direct block observed |
| Local yt-dlp simulation of `x.com/NASA/status/2132163081526493577` | CLI exit 0 | MP4 metadata. HTTP codes not exposed by the CLI. |

The full request table follows. A, B and C refer to the three Article fixtures above.

### X, widgets, syndication and CDN

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `api.twitter.com/1.1/statuses/show.json?id=20` | 404 | 0 | Legacy API missing |
| `api.twitter.com/1/statuses/oembed.json?id=20` | 200 | 630 | Legacy oEmbed returned Jack text |
| `api.x.com/2/tweets/20` | 401 | 99 | Key required |
| `api.x.com/2/tweets/search/recent?query=NASA` | 401 | 99 | Key required |
| `api.x.com/2/users/by/username/NASA` | 401 | 99 | Key required |
| `cdn.syndication.twimg.com/timeline/conversation?id=20` | 200 | 0 | Empty |
| `cdn.syndication.twimg.com/timeline/profile?screen_name=NASA` | 200 | 0 | Empty |
| `cdn.syndication.twimg.com/tweet-result?id=20&lang=en` | 403 | 22 | Forbidden |
| `cdn.syndication.twimg.com/tweet-result?id=20&lang=en&token=6dq1a2xwd93` | 403 | 22 | Forbidden |
| `cdn.syndication.twimg.com/tweet-result?id=20&lang=en&token=abc` | 403 | 22 | Forbidden |
| `cdn.syndication.twimg.com/tweet-result?id=2035334040216113631&lang=en&token=4xm6uuhof62` | 403 | 22 | Forbidden |
| `cdn.syndication.twimg.com/tweet-result?id=2035334040216113631&lang=en&token=abc` | 403 | 22 | Forbidden |
| `cdn.syndication.twimg.com/tweet-result?id=2135098332821311956&lang=en&token=56blxkkcp92` | 403 | 22 | Forbidden |
| `developer.x.com/en/docs/twitter-for-websites/embedded-tweets/api-reference/oembed` | 200 | 232970 | Redirect to docs overview |
| `help.x.com/en/using-x/how-to-embed-a-post` | 403 | 5257 | Challenge |
| `mobile.twitter.com/jack/status/20` | 200 | 15158 | JS shell |
| `pbs.twimg.com/media/HaFknngWcAAIG4c.jpg?name=orig` | 200 | 156264 | JPEG image |
| `platform.twitter.com/embed/Tweet.html?id=20` | 200 | 429 | Embed bootstrap, no body |
| `platform.twitter.com/widgets.js` | 200 | 93967 | Widget JavaScript |
| `publish.twitter.com/` | 200 | 715 | Publisher bootstrap |
| `publish.twitter.com/oembed?url=https%3A%2F%2Ftwitter.com%2Fjack%2Fstatus%2F20&omit_script=true` | 200 | 521 | Jack text in blockquote |
| `publish.twitter.com/oembed?url=https%3A%2F%2Ftwitter.com%2FNASA` | 200 | 417 | Timeline anchor only |
| `publish.twitter.com/oembed?url=https%3A%2F%2Ftwitter.com%2FNASA%2Fstatus%2F2135098332821311956` | 200 | 997 | NASA blockquote |
| `publish.twitter.com/oembed?url=https%3A%2F%2Fx.com%2F0xRicker%2Fstatus%2F2035334040216113631` | 200 | 751 | Short link only |
| `publish.twitter.com/oembed?url=https%3A%2F%2Fx.com%2Fi%2Farticle%2F2034702043743444992` | 404 | 3656 | Missing |
| `publish.twitter.com/oembed?url=https%3A%2F%2Fx.com%2Fjack%2Fstatus%2F20` | 200 | 630 | Jack text in blockquote |
| `publish.x.com/oembed?url=https%3A%2F%2Ftwitter.com%2Fi%2Fmoments%2F650667182356082688` | 200 | 519 | Moment title and anchor |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2F0xRicker%2Farticle%2F2035334040216113631` | 404 | 3656 | Missing |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2F0xRicker%2Fstatus%2F2131775609281949913` | 200 | 1012 | Embed JSON |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2Fi%2Flists%2F711104096506216448` | 200 | 502 | List name and anchor |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2Fjack%2Fstatus%2F20` | 200 | 630 | Jack text |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2Fnaval%2Fstatus%2F1002103497725173760&hide_thread=false` | 200 | 816 | One reply, no whole thread |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2FOpenAI%2Fstatus%2F2135017304492564807` | 200 | 1166 | Truncated quote |
| `publish.x.com/oembed?url=https%3A%2F%2Fx.com%2FOpenAI%2Fstatus%2F2135114759423078503` | 200 | 1056 | Embed JSON |
| `react-tweet.vercel.app/api/tweet/20` | 200 | 929 | Jack JSON |
| `react-tweet.vercel.app/api/tweet/2035334040216113631` | 400 | 22 | Forbidden in JSON |
| `react-tweet.vercel.app/api/tweet/2135017304492564807` | 400 | 22 | Forbidden in JSON |
| `syndication.twitter.com/srv/timeline-conversation/20` | 404 | 0 | Missing |
| `syndication.twitter.com/srv/timeline-conversation/tweet-id/20` | 404 | 0 | Missing |
| `syndication.twitter.com/srv/timeline-list/list-id/711104096506216448` | 200 | 609527 | List payload |
| `syndication.twitter.com/srv/timeline-list/list-id/711104096506216448` | 200 | 590771 | List payload |
| `syndication.twitter.com/srv/timeline-profile/screen-name/elonmusk` | 429 | 20 | Rate limited |
| `syndication.twitter.com/srv/timeline-profile/screen-name/jack` | 429 | 20 | Rate limited |
| `syndication.twitter.com/srv/timeline-profile/screen-name/NASA` | 429 | 20 | Rate limited |
| `syndication.twitter.com/srv/timeline-profile/user-id/11348282` | 200 | 151309 | Timeline payload |
| `syndication.twitter.com/tweets.json?ids=20` | 200 | 0 | Empty |
| `syndication.twitter.com/widgets/followbutton/info.json?screen_names=NASA` | 200 | 0 | Empty |
| `twitter.com/intent/user?screen_name=NASA` | 200 | 13189 | JS shell |
| `twitter.com/jack` | 200 | 15048 | JS shell after redirect |
| `twitter.com/statuses/user_timeline/NASA.rss` | 200 | 315974 | HTML shell |
| `www.twitter.com/NASA` | 200 | 15048 | JS shell |
| `x.com/0xRicker/article/2034702043743444992` | 200 | 13308 | JS shell |
| `x.com/0xRicker/article/2035334040216113631` | 200 | 13308 | JS shell |
| `x.com/0xRicker/status/2035334040216113631` | 200 | 15158 | JS shell |
| `x.com/i/article/2034702043743444992` | 200 | 13189 | JS shell |
| `x.com/i/article/2035334040216113631` | 200 | 13189 | JS shell |
| `x.com/i/moments/650667182356082688` | 200 | 13189 | JS shell |
| `x.com/i/status/20` | 200 | 13308 | JS shell |
| `x.com/jack/status/20` | 200 | 15158 | JS shell |
| `x.com/NASA/rss` | 200 | 315974 | HTML shell |
| `x.com/search?q=from%3ANASA` | 200 | 13189 | JS shell |

### Embed services and JSON APIs

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `api.fixupx.com/jack/status/20` | — | — | Connection failure (ConnectionError) |
| `api.fixupx.com/NASA` | — | — | DNS error (ConnectionError) |
| `api.fxtwitter.com/0xRicker/article/2034702043743444992` | 404 | 34 | Unknown API route |
| `api.fxtwitter.com/0xRicker/article/2035334040216113631` | 404 | 34 | Unknown API route |
| `api.fxtwitter.com/0xRicker/status/2034702043743444992` | 404 | 47 | Internal ID failed |
| `api.fxtwitter.com/0xRicker/status/2035334040216113631` | 200 | 26604 | Article A, 59 blocks |
| `api.fxtwitter.com/2/conversation/1002103360646823936` | 200 | 166029 | 93 reply entries |
| `api.fxtwitter.com/2/conversation/20` | 200 | 65725 | Conversation JSON |
| `api.fxtwitter.com/2/openapi.json` | 200 | 104990 | Live API schema |
| `api.fxtwitter.com/2/profile/0xRicker` | 200 | 837 | Profile JSON |
| `api.fxtwitter.com/2/profile/0xRicker/articles` | 200 | 26910 | 12 Article records, repeat 404 then 200 |
| `api.fxtwitter.com/2/profile/0xRicker/articles?count=12` | 200 | 26910 | Article index |
| `api.fxtwitter.com/2/profile/0xRicker/articles?count=12` | 200 | 34077 | Article index |
| `api.fxtwitter.com/2/profile/0xRicker/articles?count=20` | 200 | 26910 | 12 records |
| `api.fxtwitter.com/2/profile/0xRicker/media` | 200 | 105435 | Media JSON |
| `api.fxtwitter.com/2/profile/0xRicker/statuses` | 500 | 61 | Empty error |
| `api.fxtwitter.com/2/profile/11348282/statuses` | 404 | 61 | No result |
| `api.fxtwitter.com/2/profile/12` | 404 | 39 | No result |
| `api.fxtwitter.com/2/profile/coreyganim/articles` | 200 | 27997 | 12 Article records |
| `api.fxtwitter.com/2/profile/coreyganim/articles?count=12` | 200 | 35331 | Article index |
| `api.fxtwitter.com/2/profile/elonmusk` | 200 | 785 | Profile JSON |
| `api.fxtwitter.com/2/profile/elonmusk/statuses` | 404 | 61 | No results |
| `api.fxtwitter.com/2/profile/elonmusk/statuses?count=5` | 500 | 61 | Empty error |
| `api.fxtwitter.com/2/profile/jack` | 404 | 39 | User not found |
| `api.fxtwitter.com/2/profile/jack/statuses` | 200 | 106270 | Timeline JSON |
| `api.fxtwitter.com/2/profile/NASA` | 404 | 39 | User not found |
| `api.fxtwitter.com/2/profile/NASA/media` | 200 | 42877 | Media JSON |
| `api.fxtwitter.com/2/profile/NASA/media?count=5` | 200 | 8317 | NASA media, repeat 404 |
| `api.fxtwitter.com/2/profile/NASA/statuses?count=10` | 200 | 74997 | Timeline JSON |
| `api.fxtwitter.com/2/profile/NASA/statuses?count=10` | 500 | 61 | Repeat failed |
| `api.fxtwitter.com/2/profile/NASA/statuses?count=5` | 500 | 61 | Empty error |
| `api.fxtwitter.com/2/profile/OpenAI` | 200 | 1065 | Profile JSON |
| `api.fxtwitter.com/2/profile/OpenAI/media` | 200 | 67410 | Media results |
| `api.fxtwitter.com/2/profile/OpenAI/statuses` | 500 | 61 | Empty error, also 200 with 13 posts |
| `api.fxtwitter.com/2/profile/OpenAI/statuses?count=10` | 200 | 69452 | Timeline JSON |
| `api.fxtwitter.com/2/profile/OpenAI/statuses?count=10` | 404 | 61 | Repeat failed |
| `api.fxtwitter.com/2/search?q=NASA` | 503 | 88 | Explicitly unavailable |
| `api.fxtwitter.com/2/search/users?q=NASA` | 503 | 88 | Explicitly unavailable |
| `api.fxtwitter.com/2/status/1002103360646823936/quotes` | 503 | 88 | Explicitly unavailable |
| `api.fxtwitter.com/2/status/20` | 200 | 1772 | Jack text |
| `api.fxtwitter.com/2/status/20` | 200 | 1772 | Jack text |
| `api.fxtwitter.com/2/status/2034702043743444992` | 404 | 54 | Internal ID failed |
| `api.fxtwitter.com/2/status/2035334040216113631` | 200 | 27415 | Article A, 59 blocks |
| `api.fxtwitter.com/2/status/2036066202166976512` | 404 | 54 | Internal ID failed |
| `api.fxtwitter.com/2/status/2036070952987988290` | 200 | 27800 | Article B, 98 blocks |
| `api.fxtwitter.com/2/status/2036070952987988290` | 200 | 27800 | Article B body |
| `api.fxtwitter.com/2/status/2131763390485819392` | 404 | 54 | Internal ID failed |
| `api.fxtwitter.com/2/status/2131775609281949913` | 200 | 46881 | Article C, 114 blocks |
| `api.fxtwitter.com/2/status/2132163081526493577` | 200 | 5010 | Video metadata |
| `api.fxtwitter.com/2/status/2132163081526493577` | 200 | 5010 | Video metadata |
| `api.fxtwitter.com/2/status/2135017304492564807` | 200 | 19038 | 4,004 chars |
| `api.fxtwitter.com/2/status/2135098332821311956` | 200 | 3259 | Photo and post JSON |
| `api.fxtwitter.com/2/status/2135114759423078503` | 200 | 4330 | 502 characters |
| `api.fxtwitter.com/2/thread/1002103360646823936` | 200 | 47603 | 31 posts |
| `api.fxtwitter.com/2/trends` | 200 | 176 | Zero trends |
| `api.fxtwitter.com/2/typeahead?q=NASA` | 503 | 88 | Explicitly unavailable |
| `api.fxtwitter.com/coreyganim/status/2036070952987988290` | 200 | 26625 | Article B, 98 blocks |
| `api.fxtwitter.com/elonmusk` | 200 | 766 | Profile JSON |
| `api.fxtwitter.com/i/article/2034702043743444992` | 404 | 34 | Unknown API route |
| `api.fxtwitter.com/jack` | 404 | 39 | User not found |
| `api.fxtwitter.com/jack/status/20` | 200 | 1156 | Jack text + author |
| `api.fxtwitter.com/nasa` | 404 | 39 | User not found |
| `api.fxtwitter.com/NASA` | 404 | 39 | User not found |
| `api.fxtwitter.com/NASA/tweets` | 404 | 34 | No such route |
| `api.fxtwitter.com/naval/status/1002103360646823936` | 200 | 1253 | Naval root |
| `api.fxtwitter.com/OpenAI/status/2135017304492564807` | 200 | 18087 | 4,004 chars, author polynoamial |
| `api.fxtwitter.com/search?q=NASA` | 404 | 39 | User not found, wrong route |
| `api.fxtwitter.com/status/20` | 200 | 1156 | Same without handle |
| `api.fxtwitter.com/status/2034702043743444992` | 404 | 47 | Internal ID failed |
| `api.fxtwitter.com/status/2035334040216113631` | 200 | 26604 | Article A, 59 blocks |
| `api.fxtwitter.com/Twitter` | 404 | 39 | User not found |
| `api.vxtwitter.com/0xRicker` | 500 | 26 | Extraction error |
| `api.vxtwitter.com/0xRicker/article/2034702043743444992` | 404 | 207 | No article route |
| `api.vxtwitter.com/0xRicker/status/2035334040216113631` | 200 | 1142 | Title, cover, preview |
| `api.vxtwitter.com/0xRicker/status/2131775609281949913` | 200 | 1373 | Teaser, no blocks |
| `api.vxtwitter.com/coreyganim/status/2036070952987988290` | 200 | 1122 | Article B teaser |
| `api.vxtwitter.com/jack` | 200 | 356 | Profile JSON |
| `api.vxtwitter.com/jack/status/20` | 200 | 722 | Jack text |
| `api.vxtwitter.com/NASA` | 200 | 400 | NASA profile JSON |
| `api.vxtwitter.com/NASA/status/2132163081526493577` | 200 | 1338 | MP4 URL |
| `api.vxtwitter.com/NASA/status/2135098332821311956` | 200 | 1341 | Photo and post JSON |
| `api.vxtwitter.com/NASA/statuses` | 404 | 207 | Missing |
| `api.vxtwitter.com/NASA/tweets` | 404 | 207 | Missing |
| `api.vxtwitter.com/naval/status/1002103360646823936` | 200 | 791 | Naval root |
| `api.vxtwitter.com/OpenAI` | 200 | 480 | Profile JSON |
| `api.vxtwitter.com/OpenAI/status/2135017304492564807` | 200 | 8944 | 3,923 chars |
| `api.vxtwitter.com/OpenAI/status/2135114759423078503` | 200 | 1487 | 449 characters |
| `api.vxtwitter.com/status/20` | 200 | 722 | Jack text |
| `d.fxtwitter.com/jack/status/20` | 200 | 3081 | Jack embed metadata |
| `fixupx.com/i/article/2034702043743444992` | 200 | 1507 | Stub, no body |
| `fixupx.com/jack/status/20` | 200 | 3057 | Jack embed metadata |
| `fxtwitter.com/0xRicker/status/2035334040216113631` | 200 | 3270 | Embed stub, no body |
| `fxtwitter.com/jack/status/20` | 200 | 3081 | Jack embed metadata |
| `i.fxtwitter.com/0xRicker/status/2035334040216113631` | 200 | 3270 | Embed stub |
| `t.fxtwitter.com/0xRicker/status/2035334040216113631` | 200 | 3033 | Embed stub |
| `twitfix.com/jack/status/20` | — | — | Connection failure (ConnectionError) |
| `twittpr.com/jack/status/20` | 200 | 3081 | Jack embed metadata |
| `vxtwitter.com/jack/status/20` | 200 | 343 | HTML redirect stub |
| `www.fxtwitter.com/jack/status/20` | 200 | 3081 | Jack metadata |

### Nitter and redirects

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `nitter.jaydenha.uk/0xRicker/article/2035334040216113631` | 429 | 368 | Rate limited |
| `nitter.jaydenha.uk/i/article/2034702043743444992` | 403 | 789 | Browser check |
| `nitter.jaydenha.uk/jack/status/20` | 429 | 368 | Rate limited |
| `nitter.jaydenha.uk/NASA` | 403 | 760 | Browser check |
| `nitter.jaydenha.uk/NASA/rss` | 403 | 766 | Browser check |
| `nitter.jaydenha.uk/search?f=tweets&q=from%3ANASA` | 403 | 795 | Browser check |
| `nitter.meowing.monster/0xRicker/article/2035334040216113631` | — | — | Connection failure (ConnectionError) |
| `nitter.meowing.monster/i/article/2034702043743444992` | — | — | Connection failure (ConnectionError) |
| `nitter.meowing.monster/jack/status/20` | — | — | Connection failure (ConnectionError) |
| `nitter.meowing.monster/NASA` | — | — | Connection failure (ConnectionError) |
| `nitter.meowing.monster/NASA/rss` | — | — | Connection failure (ConnectionError) |
| `nitter.meowing.monster/search?f=tweets&q=from%3ANASA` | — | — | Connection failure (ConnectionError) |
| `nitter.net/0xRicker/article/2034702043743444992` | 200 | 12341 | Project notice |
| `nitter.net/0xRicker/articles/rss` | 410 | 0 | Gone |
| `nitter.net/i/article/2035334040216113631` | 200 | 12341 | Project notice |
| `nitter.net/i/lists/711104096506216448/rss` | 410 | 0 | Gone |
| `nitter.net/jack/status/20` | 200 | 12341 | Project notice only |
| `nitter.net/NASA` | 200 | 12341 | Project notice only |
| `nitter.net/NASA/rss` | 410 | 0 | Gone |
| `nitter.net/search?f=tweets&q=from%3ANASA` | 200 | 12341 | Project notice only |
| `nitter.net/search/rss?f=tweets&q=NASA` | 410 | 0 | Gone |
| `nitter.netbub.com/0xRicker/article/2035334040216113631` | 403 | 2225 | Gandalf block |
| `nitter.netbub.com/i/article/2034702043743444992` | 403 | 2225 | Gandalf block |
| `nitter.netbub.com/jack/status/20` | 403 | 2225 | Gandalf block |
| `nitter.netbub.com/NASA` | 403 | 2225 | Gandalf block |
| `nitter.netbub.com/NASA/rss` | 403 | 2225 | Gandalf block |
| `nitter.netbub.com/search?f=tweets&q=from%3ANASA` | 403 | 2225 | Gandalf block |
| `nitter.poast.org/jack/status/20` | — | — | Connection failure (ConnectionError) |
| `nitter.poast.org/NASA` | — | — | Connection failure (ConnectionError) |
| `nitter.poast.org/NASA/rss` | — | — | Connection failure (ConnectionError) |
| `nitter.privacyredirect.com/NASA` | — | — | Connection reset (ConnectionError) |
| `nitter.privacyredirect.com/NASA/rss` | — | — | Connection reset (ConnectionError) |
| `nitter.space/NASA` | 403 | 5662 | Cloudflare block |
| `nitter.tiekoetter.com/NASA` | 403 | 2654 | Gandalf block |
| `nitter.tiekoetter.com/NASA/rss` | 403 | 2654 | Gandalf block |
| `rss.xcancel.com/NASA/rss` | — | — | TLS error (SSLError) |
| `shitter.privacy2026.st/NASA/rss` | 403 | 5114 | Challenge |
| `twiiit.com/` | 200 | 5385 | Redirector site |
| `twiiit.com/jack/status/20` | 403 | 5128 | Redirect to challenge |
| `twiiit.com/NASA` | 403 | 105 | Redirect to challenge |
| `xcancel.com/0xRicker/article/2035334040216113631` | 451 | 2122 | Suspended |
| `xcancel.com/0xRicker/articles/rss` | 451 | 2107 | Suspended |
| `xcancel.com/0xRicker/status/2035334040216113631` | 451 | 2121 | Suspended |
| `xcancel.com/i/article/2034702043743444992` | 451 | 2115 | Suspended |
| `xcancel.com/jack/status/20` | 451 | 2100 | Suspended |
| `xcancel.com/NASA` | 451 | 2090 | Suspended |
| `xcancel.com/NASA/media/rss` | 451 | 2100 | Suspended |
| `xcancel.com/NASA/rss` | 451 | 2094 | Suspended |
| `xcancel.com/search?f=tweets&q=from%3ANASA` | 451 | 2092 | Suspended |
| `xcancel.com/search/rss?f=tweets&q=NASA` | 451 | 2096 | Suspended |

### Other front ends and providers

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `api.apidance.pro/graphql/TweetDetail?variables=%7B%22focalTweetId%22%3A%2220%22%7D` | 200 | 95 | JSON code 401, key required |
| `api.apidance.pro/sapi/TweetResultByRestId?tweet_id=20` | 404 | 18 | Undocumented route missing |
| `api.getxapi.com/twitter/tweet/advanced_search?q=from%3ANASA&product=Latest` | 401 | 86 | Key required |
| `api.socialdata.tools/twitter/search?query=NASA` | 401 | 60 | Key required |
| `api.socialdata.tools/twitter/tweets/20` | 401 | 60 | Key required |
| `api.socialdata.tools/twitter/user/NASA` | 401 | 60 | Key required |
| `api.twitterapi.io/twitter/tweets?tweet_ids=20` | 410 | 336 | Permanently discontinued |
| `getdaytrends.com/` | 403 | 4552 | Cloudflare block |
| `socialdata.tools/` | 200 | 231285 | Service homepage |
| `trends24.in/united-states/` | 200 | 265681 | US trends |
| `twitframe.com/show?url=https%3A%2F%2Ftwitter.com%2Fjack%2Fstatus%2F20` | — | — | Unrelated redirect timed out (ReadTimeout) |
| `twitterapi.io/` | 200 | 3373 | Discontinuation notice |
| `twittrend.jp/` | 403 | 486 | Forbidden |
| `twstalker.com/NASA` | 403 | 5041 | Challenge |
| `www.embedtweet.com/jack/status/20` | — | — | TLS error (SSLError) |
| `www.getxapi.com/pricing` | 200 | 421782 | Pricing page |
| `www.getxapi.com/tools/twitter-viewer` | 200 | 178330 | Viewer form only |
| `www.social-searcher.com/twitter-search/` | 200 | 16419 | Google search form |
| `www.sotwe.com/0xRicker` | 403 | 5081 | Challenge |
| `www.sotwe.com/NASA` | 403 | 5055 | Challenge |
| `www.trends24.in/` | 200 | 297020 | Trends by hour |
| `www.trendsmap.com/` | — | — | Connection reset (ConnectionError) |
| `www.trendsmap.com/twitter/user/NASA` | — | — | Connection reset (ConnectionError) |
| `www.tweetbinder.com/` | 200 | 102074 | Analytics homepage |
| `www.tweetpik.com/` | 404 | 79 | Missing |
| `www.twitlonger.com/` | 200 | 7278 | Landing page |
| `www.twitonomy.com/` | 200 | 17960 | Analytics homepage |
| `www.twitterviewer.com/` | 403 | 4986 | Challenge |
| `www.twstalker.com/0xRicker/status/2035334040216113631` | 403 | 5188 | Challenge |
| `www.twstalker.com/jack/status/20` | 403 | 5095 | Challenge |
| `www.twstalker.com/NASA` | 403 | 5056 | Challenge |
| `www.twstalker.com/search?q=NASA` | 403 | 5107 | Challenge |
| `www.twuko.com/NASA` | — | — | TLS error (SSLError) |

### Feed services

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `fetchrss.com/prices` | 200 | 33733 | Pricing page |
| `fetchrss.com/pricing` | 404 | 1906 | Wrong pricing path |
| `fetchrss.com/twitter` | 200 | 18010 | Generic builder |
| `openrss.org/x.com/NASA` | 503 | 65298 | Email token required |
| `politepaul.com/en/prices` | 200 | 15396 | Pricing page |
| `politepol.com/en/` | 200 | 14151 | Redirect to PolitePaul |
| `rss-bridge.org/bridge01/?action=display&bridge=Twitter&context=By+keyword+or+hashtag&q=NASA&format=Atom` | 500 | 4920 | Upstream 404 |
| `rss-bridge.org/bridge01/?action=display&bridge=Twitter&context=By+list+ID&listid=711104096506216448&format=Atom` | 500 | 7444 | Upstream 404 |
| `rss-bridge.org/bridge01/?action=display&bridge=Twitter&context=By+username&u=0xRicker&format=Atom` | 500 | 6309 | Upstream failure |
| `rss-bridge.org/bridge01/?action=display&bridge=Twitter&context=By+username&u=NASA&format=Atom` | 500 | 6294 | Upstream 404 |
| `rss.app/en/twitter-rss-feed` | 404 | 24818 | Missing |
| `rss.app/feeds/twitter/NASA.xml` | 404 | 1275 | No feed |
| `rss.app/pricing` | 200 | 357141 | Pricing only |
| `rss.app/rss-feed/create-twitter-rss-feed` | 404 | 24818 | Page missing |
| `rss.app/rss-feed/create-twitter-rss-feed/` | 404 | 24818 | Page missing |
| `rss.app/rss-feed/twitter-to-rss` | 404 | 24818 | Page missing |
| `rsshub.app/twitter/keyword/from%3ANASA` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/keyword/NASA` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/list/711104096506216448` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/media/NASA` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/spaces/NASA` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/trends` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/trends/1` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/tweet/0xRicker/status/2035334040216113631` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/tweet/20` | 404 | 1564 | Invalid shorthand, Google 404 |
| `rsshub.app/twitter/tweet/jack/status/20` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/user/0xRicker` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/user/NASA` | 404 | 1564 | Google 404 redirect |
| `rsshub.app/twitter/user/OpenAI` | 404 | 1564 | Google 404 redirect |
| `rsshub.feeded.xyz/twitter/user/NASA` | 200 | 2189 | Expired domain |
| `rsshub.isrss.com/twitter/user/NASA` | 403 | 5659 | Cloudflare block |
| `rsshub.pseudoyu.com/twitter/user/NASA` | — | — | Connection failure (ConnectionError) |
| `rsshub.rssforever.com/` | 200 | 11410 | Service homepage |
| `rsshub.rssforever.com/twitter/home` | 503 | 5830 | API unconfigured |
| `rsshub.rssforever.com/twitter/home_latest` | 503 | 5844 | API unconfigured |
| `rsshub.rssforever.com/twitter/keyword/NASA` | 503 | 5850 | API unconfigured |
| `rsshub.rssforever.com/twitter/likes/NASA` | 503 | 5841 | API unconfigured |
| `rsshub.rssforever.com/twitter/list/711104096506216448` | 503 | 5853 | API unconfigured |
| `rsshub.rssforever.com/twitter/media/NASA` | 503 | 5841 | API unconfigured |
| `rsshub.rssforever.com/twitter/search/NASA` | 503 | 5795 | Route missing |
| `rsshub.rssforever.com/twitter/spaces/NASA` | 503 | 5795 | Route missing |
| `rsshub.rssforever.com/twitter/trends/1` | 503 | 5963 | Credentials missing |
| `rsshub.rssforever.com/twitter/tweet/0xRicker/status/2035334040216113631` | 503 | 5884 | API unconfigured |
| `rsshub.rssforever.com/twitter/tweet/0xRicker/status/2035334040216113631` | 503 | 5884 | API unconfigured |
| `rsshub.rssforever.com/twitter/tweet/jack/status/20` | 503 | 5863 | API unconfigured |
| `rsshub.rssforever.com/twitter/tweet/polynoamial/status/2135017304492564807` | 503 | 5887 | API unconfigured |
| `rsshub.rssforever.com/twitter/user/0xRicker` | 503 | 5843 | API unconfigured |
| `rsshub.rssforever.com/twitter/user/NASA` | 503 | 5839 | API unconfigured |
| `rsshub.rssforever.com/twitter/user/NASA/exclude_replies=1` | 503 | 5857 | API unconfigured |
| `rsshub.rssforever.com/twitter/user/NASA/tweet` | 503 | 5845 | Parameter treated as user route |
| `rsshub.rssforever.com/twitter/user/OpenAI` | 503 | 5841 | API unconfigured |
| `weirapp.io/blog/twitter-rss-feed` | 200 | 212666 | Guide only |
| `weirapp.io/pricing` | 200 | 151735 | Pricing page |
| `www.openrss.org/twitter.com/NASA` | 503 | 65298 | Token needed |
| `www.rssbox.us-west1.lb.app/twitter/NASA` | — | — | Connection failure (ConnectionError) |
| `www.rssbridge.org/` | 200 | 135115 | Unrelated redirect |
| `www.rssforever.com/` | 200 | 1161 | Service homepage |

### Indexes, search and archives

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `archive.org/wayback/available?url=twitter.com%2Fjack%2Fstatus%2F20` | 200 | 228 | Snapshot pointer only |
| `archive.org/wayback/available?url=twitter.com%2FNASA` | 200 | 127 | Lookup timeout in JSON |
| `archive.org/wayback/available?url=x.com%2F0xRicker%2Farticle%2F2035334040216113631` | 200 | 79 | Empty snapshot map |
| `archive.org/wayback/available?url=x.com%2F0xRicker%2Fstatus%2F2035334040216113631` | 200 | 78 | Empty snapshot map |
| `archive.org/wayback/available?url=x.com%2Fcoreyganim%2Farticle%2F2036070952987988290` | 200 | 81 | Empty snapshot map |
| `archive.org/wayback/available?url=x.com%2Fi%2Farticle%2F2034702043743444992` | 200 | 72 | Empty snapshot map |
| `archive.ph/https://twitter.com/jack/status/20` | 200 | 59100 | CAPTCHA |
| `archive.today/https://twitter.com/jack/status/20` | 200 | 59099 | CAPTCHA |
| `archive.today/https://x.com/0xRicker/article/2035334040216113631` | 200 | 59099 | CAPTCHA |
| `ghostarchive.org/search?term=https%3A%2F%2Ftwitter.com%2Fjack%2Fstatus%2F20` | 403 | 4552 | Cloudflare block |
| `ghostarchive.org/search?term=https%3A%2F%2Fx.com%2F0xRicker%2Farticle%2F2035334040216113631` | 403 | 4552 | Cloudflare block |
| `html.duckduckgo.com/html/?q=site%3Ax.com%2Fjack%2Fstatus%2F20+%22twttr%22` | 202 | 15185 | Bot challenge |
| `news.google.com/rss/search?q=site%3Ax.com%20%22Mars%22%20when%3A7d&hl=en-US&gl=US&ceid=US%3Aen` | 200 | 114168 | 100 X results, 75 titles mention Mars |
| `news.google.com/rss/search?q=site%3Ax.com%20%22Polymarket%20Seasons%22&hl=en-US&gl=US&ceid=US%3Aen` | 200 | 1161 | Zero items |
| `news.google.com/rss/search?q=site%3Ax.com%2FNASA&hl=en-US&gl=US&ceid=US%3Aen` | 200 | 113206 | 100 X results incl. profile |
| `news.google.com/rss/search?q=site%3Ax.com%2FNASA%2Fstatus%20when%3A7d&hl=en-US&gl=US&ceid=US%3Aen` | 200 | 13823 | 11 items, Google links |
| `search.yahoo.co.jp/realtime/search?p=%E5%AE%87%E5%AE%99` | 403 | 10051 | EEA/UK notice |
| `search.yahoo.co.jp/realtime/search?p=from%3ANASA` | 403 | 10051 | EEA/UK notice |
| `search.yahoo.co.jp/realtime/search?p=from%3AOpenAI` | 403 | 10051 | EEA/UK notice |
| `search.yahoo.co.jp/realtime/search?p=NASA` | 403 | 10051 | EEA/UK notice |
| `search.yahoo.co.jp/realtime/search/tweet/20` | 403 | 10051 | EEA/UK notice |
| `search.yahoo.co.jp/realtime/search/tweet/2035334040216113631` | 403 | 10051 | EEA/UK notice |
| `search.yahoo.co.jp/realtime/search/tweet/2135098332821311956` | 403 | 10051 | EEA/UK notice |
| `web.archive.org/cdx/search/cdx?url=twitter.com%2Fjack%2Fstatus%2F20&limit=1&output=json` | 429 | 162 | CDX throttled |
| `web.archive.org/web/20200101/https://twitter.com/jack/status/20` | 429 | 162 | Replay throttled |
| `webcache.googleusercontent.com/search?q=cache:twitter.com/jack/status/20` | 200 | 93583 | Redirect to Google Search |
| `www.bing.com/search?format=rss&q=site%3Ax.com%2FNASA%2Fstatus%2F+solstice` | 200 | 5335 | 10 results, zero X links |
| `www.bing.com/search?q=site%3Ax.com%2Fjack%2Fstatus%2F20+%22twttr%22` | 200 | 114639 | Unrelated results |
| `www.bing.com/search?q=site%3Ax.com%2FNASA%2Fstatus%2F+solstice` | 200 | 117212 | Irrelevant results |
| `www.google.com/alerts` | 200 | 166743 | Sign-in offered |
| `www.google.com/alerts/feeds/` | 404 | 1574 | No feed |
| `www.google.com/search?q=site%3Ax.com%2Fjack%2Fstatus%2F20+%22twttr%22` | 200 | 93366 | JS/redirect prompt |

### Mirrors, messaging and federation

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `bird.makeup/@0xRicker/2035334040216113631` | 404 | 0 | Not mirrored |
| `bird.makeup/@jack` | 200 | 3959 | Bio only |
| `bird.makeup/@jack/20` | 200 | 4008 | Jack text |
| `bird.makeup/@nasa` | 200 | 3984 | Profile, local follower count |
| `bird.makeup/@NASA.rss` | 404 | 0 | Missing |
| `bird.makeup/@nasa/2135098332821311956` | 200 | 5165 | NASA text + photo |
| `bird.makeup/@OpenAI/2135017304492564807` | 404 | 0 | Not mirrored |
| `bird.makeup/users/jack/statuses/20` | 200 | 4036 | Jack text |
| `bird.makeup/users/nasa` | 200 | 3984 | NASA bio |
| `bird.makeup/users/nasa.rss` | 404 | 0 | No RSS |
| `bird.makeup/users/nasa/outbox` | 404 | 0 | Missing outbox |
| `brid.gy/` | 200 | 5193 | Service homepage |
| `bsky.app/profile/did:plc:ewvi7nxzyoun6zhxrhs64oiz/rss` | 200 | 11462 | Native Bluesky feed control |
| `bsky.app/profile/nasa.bsky.social/rss` | 404 | 31591 | No feed |
| `bsky.app/profile/nasa.gov/rss` | 404 | 31591 | Handle feed absent |
| `bsky.app/profile/nasa.twitter.ap.brid.gy` | 200 | 31636 | JS shell |
| `feedshift.io` | 200 | 65203 | Discord product page |
| `public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=nasa.gov` | 400 | 56 | Profile not found |
| `public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=nasa.twitter.ap.brid.gy` | 400 | 56 | Profile not found |
| `public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=https%3A%2F%2Fx.com%2Fjack%2Fstatus%2F20&limit=5` | 403 | 2334 | Forbidden |
| `public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=NASA&domain=x.com&limit=5` | 403 | 2334 | Forbidden |
| `t.me/s/Elon_Musk` | 200 | 65778 | Public posts and X links |
| `t.me/s/nasa` | 200 | 9545 | Contact page |
| `t.me/s/nasa_news` | 200 | 118250 | Public items, no X status links |
| `www.bluenews.app/` | 521 | 6997 | Host down |

### Readers and unrollers

| Request (HTTPS) | HTTP | Bytes | Content check |
|---|---:|---:|---|
| `api.microlink.io/?url=https%3A%2F%2Fx.com%2F0xRicker%2Farticle%2F2035334040216113631&meta=true` | 200 | 750 | Preview only |
| `api.microlink.io/?url=https%3A%2F%2Fx.com%2F0xRicker%2Fstatus%2F2035334040216113631` | 200 | 750 | Article snippet and canonical link |
| `api.microlink.io/?url=https%3A%2F%2Fx.com%2Fjack%2Fstatus%2F20` | 200 | 414 | Jack description |
| `defuddle.md/https://x.com/0xRicker/article/2034702043743444992` | 200 | 153 | JS shell |
| `defuddle.md/https://x.com/0xRicker/article/2035334040216113631` | 200 | 9766 | Article A body |
| `defuddle.md/https://x.com/0xRicker/articles` | 200 | 134 | JS shell |
| `defuddle.md/https://x.com/0xRicker/status/2035334040216113631` | 200 | 9765 | Article A body |
| `defuddle.md/https://x.com/coreyganim/article/2036070952987988290` | 200 | 12243 | Article B body |
| `defuddle.md/https://x.com/i/article/2034702043743444992` | 200 | 146 | JS shell |
| `defuddle.md/https://x.com/i/article/2035334040216113631` | 200 | 9759 | Article A via post ID |
| `defuddle.md/https://x.com/jack/status/20` | 200 | 243 | Jack text |
| `defuddle.md/https://x.com/NASA` | 200 | 121 | JS shell |
| `defuddle.md/https://x.com/OpenAI/status/2135017304492564807` | 200 | 4456 | Long post body |
| `micropull.com/` | 200 | 114 | Lander redirect script |
| `r.jina.ai/https://twitter.com/jack/status/20` | 200 | 3731 | Jack text |
| `r.jina.ai/https://x.com/0xRicker/article/2034702043743444992` | 200 | 315 | Article not found |
| `r.jina.ai/https://x.com/0xRicker/article/2035334040216113631` | 200 | 10329 | Article A body |
| `r.jina.ai/https://x.com/0xRicker/article/2035334040216113631` | 200 | 10329 | Article A repeat |
| `r.jina.ai/https://x.com/0xRicker/article/2131775609281949913` | 200 | 16865 | Article C body |
| `r.jina.ai/https://x.com/0xRicker/articles` | 200 | 560 | Onboarding |
| `r.jina.ai/https://x.com/0xRicker/status/2035334040216113631` | 200 | 11145 | Article A body |
| `r.jina.ai/https://x.com/0xRicker/status/2035334040216113631` | 200 | 11145 | Article A repeat |
| `r.jina.ai/https://x.com/0xRicker/status/2131775609281949913` | 200 | 17597 | Article C body |
| `r.jina.ai/https://x.com/coreyganim/article/2036070952987988290` | 200 | 11899 | Article B body |
| `r.jina.ai/https://x.com/hashtag/NASA` | 200 | 550 | Onboarding |
| `r.jina.ai/https://x.com/i/article/2010742786430021632` | 200 | 673 | Onboarding |
| `r.jina.ai/https://x.com/i/article/2034702043743444992` | 200 | 586 | Onboarding |
| `r.jina.ai/https://x.com/i/article/2035334040216113631` | 200 | 586 | Onboarding |
| `r.jina.ai/https://x.com/jack/status/20` | 200 | 3684 | Jack text |
| `r.jina.ai/https://x.com/NASA` | 200 | 2762 | Recent post excerpts |
| `r.jina.ai/https://x.com/NASA/status/2132163081526493577` | 200 | 2115 | NASA post text |
| `r.jina.ai/https://x.com/naval/status/1002103360646823936` | 200 | 5047 | Root and conversation text |
| `r.jina.ai/https://x.com/OpenAI` | 200 | 2199 | Recent post excerpts |
| `r.jina.ai/https://x.com/OpenAI/status/2135017304492564807` | 200 | 4239 | Long post body |
| `r.jina.ai/https://x.com/search?q=from%3ANASA` | 200 | 568 | Onboarding |
| `r.jina.ai/https://x.com/search?q=NASA` | 200 | 554 | Onboarding |
| `threadreaderapp.com/` | 200 | 49356 | Landing page |
| `threadreaderapp.com/search?q=NASA` | 200 | 8999 | URL or ID form |
| `threadreaderapp.com/thread/1002103360646823936.html` | 200 | 14996 | Thread unavailable |
| `threadreaderapp.com/thread/1644127596119195649.html` | 200 | 46360 | Pre-existing three-post unroll |
| `threadreaderapp.com/thread/2035334040216113631.html` | 200 | 16725 | Login redirect |
| `threadreaderapp.com/thread/2135114759423078503.html` | 200 | 16725 | Login redirect |
| `threadreaderapp.com/user/naval` | 200 | 29977 | Thread index |
| `threadreaderapp.com/user/threadreaderapp` | 200 | 51717 | Author archive |
| `twtext.com/article/1002103360646823936` | — | — | Connection failure (ConnectionError) |
| `typefully.com/thread/1002103360646823936` | 404 | 59443 | Missing |
| `unrollnow.com/status/1002103360646823936` | 503 | 807 | Unavailable |
| `urltotext.com/` | 200 | 142249 | Landing page only |
| `urltotext.com/documentation/api-docs/url-to-text/` | 200 | 60632 | Token API documentation |
