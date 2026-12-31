# ---------------------------------------------------------------------------
# ■ Twitter V3 engine — Discord Components V2 card (buttons inside container)
# ---------------------------------------------------------------------------
# To use it: change the workflow's run line to:  python "testing area/twitter_v3.py"
#
# The action row is nested inside the type-17 container for an all-in-one card.
#
# ■ What's new in this revision (2026-09-11, round 4):
#   • FIXED Discord 400 {"components": ["0"]} errors — caused by tweets with
#     EMPTY text (quote-posts-of-media, X Articles) producing an invalid empty
#     text component. Text is now chunked (≤1900 chars/component) and empty
#     components are never emitted; long posts are chunked, not rejected.
#   • QUOTED POST support — tweet.quote renders as
#     >>> [Quote](url) from **Name** (@user) + quoted text + quoted media.
#   • X ARTICLES / LINK CARDS — when a tweet has no media, the script fetches
#     the tweet's own x.com page OpenGraph image (article banner / link-card
#     image) into the gallery; falls back to the first external link's OG
#     image (works for hoyo.link etc.). Profile pictures are never used.
#   • GIF support — tweets whose video is type \"gif\" (tweet_video/*.mp4) are
#     re-pointed to an animated image rendition so they play inline as an
#     image, not a video player. Two community converters are PROBED in order
#     (never forced): (1) the official gif.fxtwitter.com .webp (V1's asset,
#     intermittently 530s), then (2) ROUND 6: fastgif (a third-party
#     converter at fastgif-production.up.railway.app — only its .gif
#     extension works, and it 500s on unknown ids so it's safely probeable).
#     If neither answers, the mp4 is kept, which still plays as a video.
#   • PORTRAIT VIDEO fix — vertical videos (h > w) that "load but won't play"
#     in the gallery are re-pointed through FxTwitter's embed proxy
#     (api.fxtwitter.com/2/go?url=...), the exact URL V1 embeds use, which
#     plays them correctly.
#   • /status/:id API path — FxTwitter resolves purely by tweet id and
#     ignores the screen name in the path (re-verified 2026-09-17: even a
#     nonexistent handle returns 200 with the correct payload, so the old
#     "screen-name path 404s for reposts/articles" note no longer holds).
#     Plain-ID is used as the shortest form. Read Post links use the TRUE
#     author from the payload.
#   • "↩️ Replying to @user" line when the tweet is a reply.
#   • Custom animated button emoji (starwardhmm / starward11 / starwardfans).
#   • ROUND 5 (2026-09-11): portrait proxy-wrap retracted to an opt-in
#     toggle (PORTRAIT_PROXY, default False) — follow-up tests proved the
#     'loads but won't play' vertical-video issue was a transient Discord
#     proxy warm-up, not a portrait incompatibility; direct URLs now used
#     for all videos. Ananta_EN added to the default account list.
#   • Everything from round 3 is kept: clickable hashtags/mentions, smart
#     video sizing (probe real bytes; >500 MiB → smaller formats[] rendition or
#     thumbnail+watch link), /en translation, 🕐 timestamps, null-safe color.
#   • ROUND 10 (2026-09-13): FULL X ARTICLE support — FxTwitter's API returns
#     each article as clean JSON (tweet.article: title, cover image, draft.js
#     text blocks, in-article images/GIFs — no x.com scraping, no login).
#     Article tweets now post as: cover image -> **title** + full body text
#     (chunked like tweets) -> in-article media gallery (GIFs go through the
#     same animated gif.fxtwitter/fastgif chain) -> stats -> buttons. Note:
#     FxTwitter does not translate article bodies, so non-English articles
#     post in their original language (normal tweets still get /en).
#   • ROUND 10: GALLERY_VIDEO_LIMIT safety cap (default 0 = OFF, behaviour
#     unchanged). After running "testing area/video_diag.py", set it to the
#     largest size Discord proved plays (e.g. 100 * 1024 * 1024). When set,
#     videos above it auto-downgrade to the largest variant at/below it, or
#     post a "watch on X" note — the gallery never carries a tile Discord's
#     proxy can't play ("image not found").
#   • ROUND 11 (2026-09-17): TWEET-DATA FALLBACK CHAIN (new module
#     testing area/twitter_proxy.py) — FxTwitter (FxEmbed, primary) ->
#     fixupx (same engine, stand-by host) -> vxtwitter (BetterTwitFix API,
#     multi-photo as separate photos) -> twitterez (EmbedEZ bot page, ad
#     lines stripped). Every result is normalized to the FxTwitter shape,
#     so cards are identical no matter which service answered; the winner
#     is logged per tweet (source=...). /en translation only when the data
#     came from FxTwitter. If the module file is missing, the legacy direct
#     FxTwitter call below is used — nothing breaks.
#   • ROUND 11: GIF chain restructured — gif.fxtwitter .webp ->
#     gifconvert.vxtwitter.com .webp -> .gif (browser-Referer probe) ->
#     fastgif (offline since 2026-09-17, last probe only). .avif is never
#     preferred (see round 73).
#   • ROUND 73 (2026-10-13): MIXED-MEDIA ORDER + GIF FALLBACK QUALITY.
#     (a) The gallery now follows the tweet's CANONICAL media order: the
#         API's media.all list (the tweet's own extended_entities order) is
#         read instead of photos-after-videos, so a mixed post keeps the
#         observed source order JPG -> GIF 1 -> GIF 2 -> GIF 3. Photo-only
#         and video-only posts with valid media URLs preserve their previous
#         order and output; malformed entries without a usable URL are
#         omitted instead of becoming empty tiles. Providers that don't
#         return media.all (vxtwitter/twitterez) keep the legacy
#         videos-then-photos order.
#     (b) GIF fallback selection now classes every converter answer by the
#         ACTUAL response content type (never by the URL extension): an
#         animated image/webp or image/gif wins, anything else is not
#         preferred. When no animated image answers, the ORIGINAL MP4 is
#         preferred over an .avif fallback — an avif tile can look static in
#         Discord's gallery preview while still animating once opened, so it
#         is used ONLY as a last resort (a GIF that has no playable mp4
#         rendition at all). The chain is probed ONCE per GIF
#         (probe_gif_candidates) and the remembered AVIF is reused, so the
#         last-resort path adds at most the 2 AVIF-route HEADs. Healthy
#         FxTwitter media costs no extra request and no delay.
#   • ROUND 100 (2026-11-01): MEDIA-HEAL CARRY-OVER. Live #12739: an 813 MB
#     4K clip was correctly downgraded to its 235 MB 1080p rendition, but the
#     four in-run identical edits (~3 min) could not make Discord's proxy
#     resolve the tile — the SAME identical edit, made by hand ~45 min later,
#     made it play. heal_unresolved_media() now returns what it could not
#     heal; carry_over_media_heal() records it in media_heal_carry.json
#     (account + message id + identical payload, never a webhook URL; the
#     workflow commits it beside posted_tweets.json) and every later run
#     gives each carried message one GET and at most ONE identical edit until
#     it resolves or MEDIA_HEAL_CARRY_HOURS (default 6, 0 = off) have passed.
#     Video size caps, the in-run heal bounds and the card are unchanged.
# ---------------------------------------------------------------------------
import os
import re
import json
import time
import calendar
import html as html_lib
import asyncio
import logging
import aiohttp
import feedparser
from email.utils import parsedate_to_datetime
from urllib.parse import quote as url_quote, urlsplit
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
load_dotenv()

# ROUND 11: tweet-data fallback chain (fxtwitter -> fixupx -> vxtwitter ->
# twitterez). Soft import: if the module file is missing, the script logs a
# warning and keeps using the legacy direct FxTwitter call.
try:
    import twitter_proxy
except Exception as e:  # only when the file is absent from the repo
    twitter_proxy = None
    logging.warning(f"twitter_proxy unavailable ({e}) — using direct FxTwitter only.")

# Round 53: empty (an unset-but-wired secret) means "not configured", so the
# documented default list still applies — os.getenv(name, default) would not.
ACCOUNTS_STR = (os.getenv("ACCOUNTS") or "").strip() or "TYPEII_EN,PomPom_HonkaiSR,Wuthering_Waves,HonkaiNA,Ananta_EN,NTE_GL,AKEndfield,SilverPalace_EN,BurnNorBlaze_EN"
ACCOUNTS = [acc.strip() for acc in ACCOUNTS_STR.split(",") if acc.strip()]
# Keep the newly requested game accounts enabled even while the configured
# ACCOUNTS secret is being updated; retain any other configured handles.
_REQUIRED_GAME_ACCOUNTS = ("NTE_GL", "AKEndfield", "SilverPalace_EN", "BurnNorBlaze_EN")
_ACCOUNT_NAMES = {account.casefold() for account in ACCOUNTS}
for _required_account in _REQUIRED_GAME_ACCOUNTS:
    if _required_account.casefold() not in _ACCOUNT_NAMES:
        ACCOUNTS.append(_required_account)
        _ACCOUNT_NAMES.add(_required_account.casefold())

DEFAULT_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

CACHE_FILE = "posted_tweets.json"
# Round 34 (2026-09-28): the old single global cap (a 500-key MAX_CACHE_SIZE)
# was enforced as `sorted(posted_urls)[-MAX_CACHE_SIZE:]` — a LEXICOGRAPHIC
# eviction. The old comment claimed the keys are bare 19-digit tweet ids
# (lexicographic == numeric) — WRONG: the keys are `{account}_{tweet_id}`,
# so at the 500 cap the alphabetically-FIRST account's keys (Ananta_EN sorts
# before HonkaiNA / PomPom_HonkaiSR / TYPEII_EN / Wuthering_Waves) would be
# evicted on every save — the same 2026-09-28 AnantaLeaks re-post loop on
# Reddit, latent here (the cache was at ~143/500 keys when round 34 landed).
# Round 34 replaced that with PER-ACCOUNT retention, newest tweet id first,
# plus a generous global backstop.
#
# Round 132 (2026-12-26): newest-ID retention is itself a re-post loop once an
# account sits at its quota and the fleet hands back OLD status ids. Nitter RSS
# links point at the ORIGINAL author's status (see the round-13 repost note), so
# a repost — or a fallback instance serving an archive window — yields an id
# that is OLDER than everything already cached. Such a key is posted, kept for
# exactly one save by `keep_newest`, then evicted by the next run's trim because
# it sorts below the quota floor. The feed still lists it, so it is "new" again:
# posted, evicted, posted… Production proof (uesu/wvkhabh2s22, 2026-12-25):
# `Wuthering_Waves_1957291419384631565` and 16 siblings were re-added and
# re-evicted on alternating runs between 20:21 and 23:21 UTC (the run log shows
# `posted=17` followed by `evicted 17 oldest key(s)` naming the same keys), and
# Discord showed the same cards every ~10-70 minutes.
#
# Retention is now SEEN-LRU, not id-ordered: every key that is still listed by
# any feed this run is refreshed to today, and eviction always drops the
# least-recently-seen key of the group. A repeatedly re-listed id therefore
# cannot be evicted while it is still reachable — the loop above is
# structurally impossible, not merely rarer. Keys that no longer appear in any
# feed are the only ones that age out. `MAX_CACHE_SIZE_PER_ACCOUNT` and
# `MAX_CACHE_SIZE_TOTAL` stay overridable via repo Variables.
#
# Cache file shape (v2, migrated transparently from the legacy key list):
#   {"version": 2, "seen": {"{account}_{tweet_id}": <UTC day number>}}.
# The day (int(time.time() // 86400)) is deliberately coarse: values change at
# most once per key per day, so a quiet run still rewrites a byte-identical
# file and creates no cache commit (round 30).
# ---------------------------------------------------------------------------
# ■ GHA-SAFE ENV READER (round 49b, 2026-10-01)
# A repository Variable wired as `VAR: ${{ vars.VAR }}` arrives as an EMPTY
# STRING when it is not set, so int("")/float("") raises at import. That is
# exactly what killed the 20:10 UTC production runs:
#   reddit_proxy  -> "reddit_proxy module unavailable - native media only:
#                     could not convert string to float: ''"  (proxy chain OFF)
#   twitter_v3    -> ValueError: invalid literal for int() with base 10: ''
# Round 36 already learned this for reddit_main_v3 (_env_int); this is the
# same guard for this module (every numeric Variable here is an int, so the
# float twin lives only in reddit_proxy). Empty / blank / garbage -> the
# documented default.
# ---------------------------------------------------------------------------
def _env_int(name: str, default: int) -> int:
    try:
        return int((os.getenv(name) or "").strip() or str(default))
    except ValueError:
        return default


MAX_CACHE_SIZE_PER_ACCOUNT = _env_int("MAX_CACHE_SIZE_PER_ACCOUNT", 250)
MAX_CACHE_SIZE_TOTAL = _env_int("MAX_CACHE_SIZE_TOTAL", 10000)
DEDUP_CACHE_VERSION = 2


def _dedup_today() -> int:
    """UTC day number used as the seen-stamp (see the CACHE_FILE note)."""
    return int(time.time() // 86400)


def _dedup_group(key: str) -> str:
    """Account of a `{account}_{tweet_id}` dedup key.

    Tweet ids are bare digits, so the LAST underscore is the only correct
    separator — handles are allowed to contain one (`PomPom_HonkaiSR`,
    `SilverPalace_EN`). Round 132: `partition("_")[0]` grouped those under
    "PomPom"/"SilverPalace", so their quotas and the near-cap warning were
    reported per PREFIX rather than per account.
    """
    group = key.rsplit("_", 1)[0]
    return group or key


def _count_by_group(keys) -> dict:
    """Per-account key counts (near-cap warning + diagnostics)."""
    counts: dict = {}
    for key in keys:
        group = _dedup_group(key)
        counts[group] = counts.get(group, 0) + 1
    return counts

# Entries are not age-filtered: the durable posted_tweets.json cache is the
# duplicate guard, and older unseen feed items remain eligible for delivery.

# ■ X RSS SOURCE FLEET — a SERIAL fallback chain: the first instance that
# answers HTTP 200 with entries wins, so every dead member above it costs a
# full request timeout and nothing below the winner is ever probed.
# Round 39 (2026-09-30): refresh from status.d420.de at 06:06 UTC.
# Round 59 (2026-10-03): tracker method retired; audit RSS response bodies.
# A tracker row (or a clean body read off-runner) is a TRIAL ticket, never
# proof — the production verdict comes from the GitHub Actions runners, and
# Game-Express (the sister monitor on the same runners, probing every seat on
# every run) is where it usually lands first.
# Round 76 (2026-10-15) ranking rule: no member that blocks GitHub Actions /
# Azure datacenter IPs (or datacenter IPs generally) sits above one that
# doesn't. Members are demoted, not deleted — a blocked host moves back up the
# day it answers the runners. tests/test_smoke.py pins the exact order; any
# re-rank updates that guard in the same commit.
RSS_INSTANCES = [
    # Round 40 (2026-09-30): operator decision — nitter.cf + xitter.cf restored as
    # the primary pair after live review (2026-09-30: both confirmed serving, plus
    # a 2-hour 100%-uptime fleet run). Unlisted on the d420 tracker (4cuck/teapot
    # operator; trust warnings on record, risk operator-accepted).
    # DO NOT REMOVE without operator sign-off.
    # Round 76 (2026-10-15): seats 1-2 untouched, as every round.
    "https://nitter.cf",
    "https://xitter.cf",
    # Round 78 (2026-10-22): status.d420.net 2026-10-22 07:55 UTC now lists
    # nitter.gq + xitter.gq as Working, Healthy, 100%, RSS true, All
    # connectivity, same teapawt operator/stack as nitter.cf/xitter.cf
    # (teapawt 0.19.0, 455ms/450ms, 60 pts). Inserted here as the next
    # operator-proven spares — seats 3-4, answering only after 1-2 fail,
    # exactly as the existing Teapawt spares.
    "https://nitter.gq",
    "https://xitter.gq",
    # Round 111 (2026-11-06): OPERATOR-DIRECTED — the whole 4cuck/teapawt family
    # leads the chain. The teapawt README (master, 2026-11-05) lists exactly seven
    # public instances — nitter.cf, nitter.gq, xitter.cf, xitter.gq, teapaw.org,
    # teapawt.net, teapawt.org — with live status on status.d420.net and explicit
    # scraping permission ("ask the operator before scraping any other Nitter
    # instance"). Seats 1-4 untouched; the three remaining siblings move up from
    # 7-9 to 5-7 (Round 77 placed them behind the Round-76 head). Operator
    # screenshots 2026-11-06 06:2x UTC+8: nitter.cf serving honkaistarrail and
    # HonkaiNA with current entries. Same origin as seats 1-4 by design: the
    # serial chain only reaches here when the seats above failed, so an extra
    # sibling domain is a DNS/TLS-level spare, not an origin-level one — the
    # independent spares start at seat 8.
    "https://teapaw.org",
    "https://teapawt.net",
    "https://teapawt.org",
    # Round 111 (2026-11-06): NEW, TRIAL, seat 8 — first independent spare below
    # the teapawt family. nitter.mizuki.st answers /honkaistarrail/rss,
    # /HonkaiNA/rss and /Ananta_EN/rss with current entries (operator screenshots
    # 2026-11-06 06:10 UTC+8, entries through 2026-11-05 10:00 UTC). Its feeds are
    # "Generated by http://nitter.meowing.monster" and every link inside points
    # there: a second domain in front of the meowing.monster backend — so it is
    # the same ORIGIN as the later meowing.monster fallback, reached through
    # a different edge. Zero runner
    # evidence yet (seats 5+ are never probed while the head answers): TRIAL.
    "https://nitter.mizuki.st",
    # Round 112: optional DNS/edge fallback alias suggested from Game-Express.
    # It is not evidence of a separate backend; keep it adjacent to mizuki,
    # and retain the existing serial first-nonempty-feed behavior.
    "https://ruf.st",
    # Round 133 (2026-12-27): OPERATOR-RANKED seat 10, ahead of the meowing
    # trial. NITTER_RSS_TOKEN is configured in the production repository, so this
    # seat is armed rather than gated: the token goes out as an Authorization
    # header, inside the User-Agent and as ?token= (round 14), and the operator
    # who e-mails those tokens confirmed all three are accepted. Its runner
    # record is the strongest independent one in the fleet (6/6 in Game-Express
    # run #2323, 5/6 in #2621); it stays below the teapawt family because the
    # operator-permitted stack is preferred for every request it can satisfy.
    # Demoted-not-deleted history (round 111: seat 6 -> 10) is unchanged.
    "https://nitter.miningtcup.me",
    # Round 111 historical rank: demoted from seat 5 to 9, not deleted; round 133
    # places it at seat 11. Game-Express run #4399 (2026-11-05 21:50 UTC, same
    # runners) measured it HTTP 502 on honkaistarrail and HTTP 429 on HonkaiNA and
    # Ananta_EN while the teapawt hosts answered — the "demote the day a prod log
    # shows it failing where a lower member delivers" clause of its own Round-76
    # note. Round 76 history: operator-directed seat 3 (runner-proven 6/6 in GE run
    # #2323, 5/6 in #2621; d420 lists the host IPv6, runners are IPv4-only). It
    # moves back up the day the runners see it deliver again; it also shares an
    # origin with the mizuki/ruf.st seats above, which is why it sits below them.
    "https://nitter.meowing.monster",
    # Round 76 (2026-10-15): up from 6. The only host in the fleet with FULL
    # union coverage: all five News-Express accounts body-verified 2026-10-14,
    # plus all three Game-Express-exclusive handles probed this round
    # (GenshinImpact, honkaistarrail, ZZZ_EN — identical top ids to the nitter.cf
    # controls, entries current through Oct 14 10:00 UTC) = 8/8, and zero
    # refusals on record anywhere, from any vantage. Not on d420, zero runner
    # evidence: TRIAL — seats 5+ only ever answer when the runner-proven head
    # above has failed, which is exactly when a verified independent spare
    # matters. Round 77: TRIAL seats 8+ (three Teapawt spares inserted above).
    # Round 111 checkpoint: seat 11. The Round 112 ruf.st alias shifts it to
    # current seat 12; its relative position in the tail is unchanged.
    "https://nitter.freedit.eu",
    # Round 76 (2026-10-15): up from 9. 5/8 union coverage: honkaistarrail,
    # ZZZ_EN, TYPEII_EN, PomPom_HonkaiSR and Ananta_EN serve current with
    # identical top ids; `User "GenshinImpact" not found` (first seen this
    # round) plus the known Wuthering_Waves and HonkaiNA gaps — deterministic
    # account-resolution failures, kareem style, not downtime. Together with
    # kareem.one below (covers Wuthering_Waves, HonkaiNA, Ananta_EN) every
    # union handle is covered somewhere in the chain. Zero runner evidence:
    # TRIAL; moves per evidence.
    "https://nitter.gravitywell.xyz",
    # Round 76 (2026-10-15): down from 5. PASSES the no-block rule — it answers
    # the runners HTTP 200 — but carries the fleet's only measured runner
    # non-deliveries: lost the NITTER_GRACE race 2026-10-03, then answered slot
    # 4 with HTTP 200 and 0 entries on all 6 handles (Game-Express rotation #4).
    # This round it 429'd every Game-Exclusive-handle probe, retry included —
    # reachable, throttled, never a hard refusal. Moves up the day a runner log
    # shows a real delivery.
    "https://tw.eir-nya.gay",
    # Round 76 (2026-10-15): down from 7. FLAPPING runner 403: Game-Express's
    # runners measured HTTP 403 on all 6 handles on 2026-10-13 (run #2312) three
    # days after 25 ok / 0 fail on 2026-10-10 (runs #1378/#1386) — blocked as of
    # the freshest measurement, so it sits below every member that has never
    # refused the runners. Clean body off-runner; a 403 is a fast fail in a
    # serial chain; moves back up the day it answers again.
    "https://shitter.thepixora.com",
    # Round 76 (2026-10-15): seat 9 (was 10 — the members above it moved; it did
    # not). HTTP 403 on all 6 handles from Game-Express's runners (2026-10-03
    # 04:25) with a clean feed off-runner — the archetype this round's rule
    # exists for. Deterministic gaps on both News-Express-exclusive accounts
    # (TYPEII_EN, PomPom_HonkaiSR); its passes are exactly gravitywell's gaps.
    # Demoted, not deleted.
    "https://nitter.kareem.one",
    # Round 76 (2026-10-15): THE ROTATION-5 VERDICT — demoted from seat 3 to 10.
    # Game-Express's first four post-merge runs (#2662-#2665, 2026-10-14
    # 17:19-17:30 UTC) measured HTTP 403 on all six handles, every run, across
    # four Azure regions (westus, westus3, eastus2, centralus) — 24/24 fetches
    # refused, the most thoroughly measured hard refusal in this fleet's
    # history. The signature is exactly kareem.one's: a clean body off-runner
    # (8/8 union handles, nitter.cf parity, 2026-10-14) and a flat refusal to
    # GitHub Actions / Azure datacenter IPs. The trial did precisely what it
    # was designed to do — the body evidence bought the seat, the every-run
    # probe cashed it in for a runner verdict, and the quorum never depended
    # on it. Demoted, not deleted; moves back up the day it answers the
    # runners.
    "https://xcopy.uk",
    # Round 77 (2026-10-22): Nitter host from Codeberg shitter wiki (revision
    # history https://codeberg.org/shitter/shitter/wiki/Instances?action=_revision,
    # live list https://codeberg.org/shitter/shitter/wiki/Instances). Working
    # instances table lists https://nitter.mie.foundation/ as Working (not Tor,
    # not Redirector, not Rate-limited, not Formerly-taken-down). fetch_page
    # verified RSS on /nasa/rss returns the same top id as controls
    # (2112959650551173522) with current through Oct 21. Placed above walled
    # tail but below measured runner refusals — next trial per evidence.
    "https://nitter.mie.foundation",
    # Round 59: demoted, not deleted; these serve challenge walls (2026-10-14 probes:
    # netbub fronts a go-away anti-scrape challenge, jaydenha a click-to-enter
    # interstitial; d420 shows jaydenha flapping, 6 blips on the day, on an outdated
    # build -- it stays last). Round 76: unchanged.
    "https://nitter.netbub.com",
    "https://nitter.jaydenha.uk",
]

# round 12 (2026-09-17): token-gated instances. nitter.miningtcup.me hides
# its RSS behind a bot check; the operator emails out RSS tokens (request
# sent to nitter-rss@miningtcup.me). When the token arrives, set it as the
# repo SECRET NITTER_RSS_TOKEN (Settings -> Secrets and variables ->
# Actions -> Variables) — the next run picks it up (read at call time, no
# code change). The token is sent BOTH ways: Authorization: Bearer header
# and ?token= query param, so either convention works. Round 14
# (2026-09-18): the operator (ted@miningtcup.me) confirmed the token is
# accepted anywhere in the User-Agent too, so it now goes out in all three
# places at once.
RSS_TOKEN_ENV = {
    "https://nitter.miningtcup.me": "NITTER_RSS_TOKEN",
}

FXTWITTER_API_BASE = "https://api.fxtwitter.com"
FXTWITTER_VIDEO_PROXY = "https://api.fxtwitter.com/2/go?url="
GIF_WEBP_BASE = "https://gif.fxtwitter.com/tweet_video/"
# ROUND 6: independent third-party converter discovered live (2026-09-12).
# It turns tweet_video mp4s into REAL GIFs — always request the .gif
# extension (its .webp route errors). Unknown ids 500, so it is probeable.
# ROUND 11 (2026-09-17): OFFLINE (404 on every route) — kept as the LAST
# probe of the GIF chain so it is used automatically again if it returns.
GIF_RAILWAY_BASE = "https://fastgif-production.up.railway.app/tweet_video/"
# ROUND 11 (2026-09-17): BetterTwitFix (vxtwitter) converter — the exact
# URL shape vxtwitter's own embeds use (verified live). They serve .avif,
# which Discord's gallery preview MAY paint as a static first frame (round
# 73), so we probe .webp, then .gif, and .avif only as a last resort.
# The endpoint is header-gated (500 to plain clients), so its probes carry a
# browser Referer (see resolve_gif_image below).
GIFCONVERT_BASE = "https://gifconvert.vxtwitter.com/convert."
# ROUND 73 (2026-10-13): GIF answers are classed by their RETURNED content
# type, never by the URL's extension. Animated WebP/GIF is what Discord loops
# inline; an AVIF is treated as a last resort because Discord's gallery
# preview can show it as a static frame even though it animates when opened.
ANIMATED_IMAGE_TYPES = ("image/webp", "image/gif")
AVIF_IMAGE_TYPES = ("image/avif", "image/heic", "image/heif")
IS_COMPONENTS_V2 = 1 << 15  # Flag for rich card layout

# ---------------------------------------------------------------------------
# ■ VIDEO GALLERY LIMIT (round 136 — r119 introduced the fixed cap)
# Round 119: the operator verified that a ~395 MB 1920x1080 X video embeds and
# plays in Discord, and the cap became a fixed constant (no opt-in Variable).
# Round 136 (2026-12-31): raised 400 MiB -> 500 MiB. A live post made the cost
# concrete — AKEndfield 2138590998552887502, a 6:37 4K upload whose renditions
# are 3840x2160 ~1196 MB / 1920x1080 437 MiB / 1280x720 ~102 MB. At 400 MiB
# the card fell to the 720p rendition; the 1080p one sits only ~9% over that
# line, so the operator chose 500 MiB to keep the 1080p class of video.
# 395 MB remains the size the operator actually watched embed; 437 MiB is the
# new empirical edge, and a cold proxy on it is still covered by the bounded
# post-delivery media-heal path (MEDIA_HEAL / media_heal_carry.json). Reverting
# is this one constant — nothing else depends on the number.
# A rendition above the cap is still swapped for the best lower-bitrate MP4
# variant that fits (descending bitrate), and the "smaller version" note links
# to the full-quality original.
# ---------------------------------------------------------------------------
VIDEO_SIZE_LIMIT = 500 * 1024 * 1024
RISKY_DURATION_SECONDS = 300                   # > 5 min ...
RISKY_MIN_PIXELS = 1920 * 1080                 # ... AND >= 1080p = risky when size unknown

# Set True ONLY if portrait videos are PROVEN broken again (see gallery_video_url).
PORTRAIT_PROXY = False

# ROUND 10: optional additional safety cap for gallery tiles. 0 = OFF
# (use the fixed 500 MiB VIDEO_SIZE_LIMIT above). When active, videos above
# this smaller cap are downgraded to the largest variant at or below it, or
# get a "watch on X" note. Keep it off unless a lower ceiling is deliberately
# tested; a 500 MiB external-media cap is the current operator-approved default.
GALLERY_VIDEO_LIMIT = 0

# ---------------------------------------------------------------------------
# ■ TEXT LIMITS — a Discord text display component must be 1..2000 chars;
# we chunk at 1900 for safety and allow up to 4 chunks (7600 chars) of body.
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# ■ ROUND 47 (2026-10-01): MEDIA SELF-HEAL — RE-EDIT A MESSAGE WHOSE VIDEO
#   DID NOT RESOLVE
# LIVE INCIDENT. Wuthering_Waves/2105598609827737874 posted with the gallery
# item showing "Image failed to load". The stored message proved why:
#     "media": {"url": ".../1920x1080/MKcWr_GC5zM6ZGX4.mp4?tag=29",
#               "proxy_url": "https://images-ext-1.discordapp.net/external/...",
#               "width": 0, "height": 0, "content_type": ""}
# Discord had MINTED a proxy url but never finished fetching/probing the
# asset, so it has no dimensions and no content type — the client then has
# nothing to render. This is Discord's media proxy being cold on a URL it has
# never seen (a fresh video.twimg.com rendition behind Cloudflare), not a bad
# link: opening the message in Discohook and pressing EDIT with NO changes
# made the same URL play, because an edit makes Discord re-resolve the media.
#
# So the monitor now does exactly that, by itself: after the run it re-sends
# the IDENTICAL payload as a PATCH to any message whose media came back
# unresolved. Nothing in the message changes — same text, same media, same
# buttons — it only forces a second resolution pass.
#
# COST: zero added latency on the posting path. The heal pass runs AFTER every
# tweet of the run has been posted, and only for messages that actually came
# back unresolved (normally none).
# ---------------------------------------------------------------------------
MEDIA_HEAL = os.getenv("MEDIA_HEAL", "on").strip().lower() not in ("0", "off", "no", "false")
MEDIA_HEAL_DELAY_SECONDS = _env_int("MEDIA_HEAL_DELAY_SECONDS", 10)
# Bounded retry policy: up to ten same-payload re-edits at the 10-second
# delay, giving Discord's external-media proxy up to ~100 seconds to resolve.
# A successful edit exits immediately, so this is a maximum, not a fixed wait.
# The hard cap keeps a mis-set Variable from creating an unbounded workflow run.
MEDIA_HEAL_ATTEMPTS = min(10, max(1, _env_int("MEDIA_HEAL_ATTEMPTS", 10)))
# ---------------------------------------------------------------------------
# ■ ROUND 100 (2026-11-01): MEDIA-HEAL CARRY-OVER — THE HEAL OUTLIVES THE RUN
# Live #12739 (Wuthering_Waves/2116847734669873623, 813 MB 4K clip correctly
# downgraded to its 235 MB 1080p rendition): the four in-run edits (~3 min)
# were not enough — Discord's proxy had still not resolved the tile — yet the
# SAME identical edit, made by hand ~45 min later, made the video play. The
# proxy was merely cold for longer than one run can wait. So a message that
# is still unresolved when the in-run heal gives up is recorded in
# MEDIA_HEAL_PENDING_FILE (media_heal_carry.json — committed with the dedup
# cache; the name deliberately avoids "pending" so merge_monitor_caches.py's
# hygiene rule never drops its keys, which ARE dedup keys) and every later
# run re-checks it: one GET (resolved on its own? dropped), else ONE
# identical edit, until it resolves or MEDIA_HEAL_CARRY_HOURS have passed.
# Later edits now back off 20 -> 40 -> 60 min while each run keeps a cheap
# GET-only check, so long cold periods do not trigger a PATCH every run.
# Only the ACCOUNT is stored (the webhook is re-read from the environment on
# the next run), the message id and the identical payload — never a webhook
# URL. 0 = off (pre-round-100 behaviour: warn and forget).
MEDIA_HEAL_CARRY_HOURS = max(0, _env_int("MEDIA_HEAL_CARRY_HOURS", 6))
MEDIA_HEAL_PENDING_FILE = "media_heal_carry.json"
MEDIA_HEAL_CARRY_MAX_PER_RUN = 20   # sanity bound on carried messages per run
# Once a carried edit still returns unresolved media, keep checking by GET on
# later runs but space subsequent PATCHes at 20, 40, then 60 minutes (capped).
# The GET can observe Discord's proxy resolving the asset without another edit.
MEDIA_HEAL_CARRY_BACKOFF_BASE_MINUTES = 20
MEDIA_HEAL_CARRY_BACKOFF_MAX_MINUTES = 60

_MEDIA_HEAL_STAT_KEYS = (
    "queued", "in_run_patches", "resolved_get", "resolved_patch", "exhausted",
    "terminal_stops", "retryable_edit_errors", "revalidation_errors", "carry_checked", "carry_patches",
    "carry_resolved_get", "carry_resolved_patch", "carry_deferred", "carry_pending",
    "carry_dropped", "carry_expired",
)
MEDIA_HEAL_RUN_STATS: dict[str, int] = {}


def reset_media_heal_run_stats() -> None:
    """Reset the bounded per-run counters used by the Actions summary."""
    MEDIA_HEAL_RUN_STATS.clear()
    MEDIA_HEAL_RUN_STATS.update({key: 0 for key in _MEDIA_HEAL_STAT_KEYS})


def _media_heal_stat(name: str, amount: int = 1) -> None:
    if name in MEDIA_HEAL_RUN_STATS:
        MEDIA_HEAL_RUN_STATS[name] += amount


def media_heal_carry_backoff_seconds(edit_runs: int) -> int:
    """Cooldown after a carried PATCH still fails to resolve media."""
    runs = max(1, int(edit_runs))
    base = max(1, int(MEDIA_HEAL_CARRY_BACKOFF_BASE_MINUTES))
    maximum = max(base, int(MEDIA_HEAL_CARRY_BACKOFF_MAX_MINUTES))
    if base >= maximum:
        return maximum * 60
    max_exponent = 0
    while base * (2 ** max_exponent) < maximum:
        max_exponent += 1
    exponent = min(runs - 1, max_exponent)
    return min(base * (2 ** exponent), maximum) * 60


def _media_heal_retry_after_epoch(headers, now=None) -> int:
    """Translate a numeric Retry-After header to epoch seconds, or return 0."""
    try:
        retry_after = max(0.0, float((headers or {}).get("Retry-After")))
    except (TypeError, ValueError):
        return 0
    return int((time.time() if now is None else now) + retry_after)


reset_media_heal_run_stats()
# ---------------------------------------------------------------------------
# ■ ROUND 56 (2026-10-02): MEDIA-HEAL SCOPE — VIDEOS ONLY BY DEFAULT
# The only confirmed broken tile in production was a VIDEO (round 47,
# Wuthering_Waves/2105598609827737874 — "Image failed to load" on an mp4).
# On 2026-10-02 the heal also re-edited three PHOTO posts (PomPom_HonkaiSR
# 2105885490486427815 + 2105870388106322223, TYPEII_EN 2105870393584074977)
# whose image tiles came back from Discord with width/height 0 and no
# content_type — but the photos rendered FINE in the client before the edit
# (owner-verified on the live messages). An image tile renders from its
# raw/proxy URL even while Discord's probe is still cold; only the mp4
# PLAYER refuses to start without resolved metadata. So the heal pass now
# targets video renditions only (.mp4/.m4v/.mov/.webm/.m3u8 or a
# video.twimg.com host — which keeps X "GIF" tweet_video mp4s covered,
# since they use the same player). Converted GIFs (.gif/.webp image files)
# and photos are left alone — ROUND 128 REVERSED the converted-GIF half
# (is_converted_gif_url: gif.fxtwitter / gifconvert / fastgif and any
# /tweet_video/<id>.webp|gif|avif); photos are still exempt. If an image
# tile is ever SEEN broken in
# production, set the repo Variable MEDIA_HEAL_SCOPE=on (or all) to restore
# the round-47 behaviour for every media type — no code change needed.
# Accepted Variable values (56b): video (default) | on/all | off.
# See docs/history/ROUND_56.md for the full decision record.
# ---------------------------------------------------------------------------


def media_heal_scope(raw) -> str:
    """Round 56b: normalise the MEDIA_HEAL_SCOPE Variable to one of three
    modes. Unset/empty/unknown values fall back to the safe default.

      on / all                       -> "all"   heal every media type (r47)
      off / none / no / 0 / false /
      disable / disabled             -> "off"   never re-edit anything
      video / videos (or anything
      else, incl. unset/empty)       -> "video" heal video renditions only
    """
    v = str(raw or "").strip().lower()
    if v in ("all", "on", "everything", "full"):
        return "all"
    if v in ("off", "none", "no", "0", "false", "disable", "disabled"):
        return "off"
    return "video"


MEDIA_HEAL_SCOPE = media_heal_scope(os.getenv("MEDIA_HEAL_SCOPE"))

TEXT_CHUNK_SIZE = 1900
MAX_TEXT_COMPONENTS = 4
QUOTE_TEXT_BUDGET = 1500  # quote text shares a component with the quote header
MAX_TWEET_MEDIA = 20  # X raised the combined photo/video attachment limit in November 2026.
LEGACY_TWEET_MEDIA_LIMIT = 4  # Keep the old <=4 presentation grouped; split newly supported 5-20 media.
MEDIA_GALLERY_SIZE = 10  # Discord Media Gallery limit per component.


def _twitter_media_gallery_layout_enabled(value: str | None) -> bool:
    """Only explicit `on` forces grouping; otherwise use the count-based default."""
    return isinstance(value, str) and value.strip().lower() == "on"


TWITTER_MEDIA_GALLERY_LAYOUT = _twitter_media_gallery_layout_enabled(
    os.getenv("TWITTER_MEDIA_GALLERY_LAYOUT"))

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
}
DISCORD_BOT_UA = "Discordbot/2.0; +https://discordapp.com"

LANGUAGE_NAMES = {
    "ja": "Japanese", "ko": "Korean", "zh": "Chinese", "fr": "French",
    "de": "German", "es": "Spanish", "pt": "Portuguese", "ru": "Russian",
    "ar": "Arabic", "it": "Italian", "id": "Indonesian", "th": "Thai",
    "vi": "Vietnamese", "tl": "Filipino", "hi": "Hindi", "tr": "Turkish",
    "nl": "Dutch", "pl": "Polish", "uk": "Ukrainian", "sv": "Swedish",
}

# ---------------------------------------------------------------------------
# ■ BUTTON CONFIGURATION (NESTED INSIDE V2 CONTAINER)
# ---------------------------------------------------------------------------
READ_POST_LABEL = "Read Post"
READ_POST_EMOJI = {"id": "1472388018689282261", "name": "starwardhmm", "animated": True}
SUPPORT_FOOTER = ("-# It takes time, tools, hosting and ongoing maintenance to keep the news working. "
                  "If it helps you stay updated, consider supporting so it can keep improving "
                  "<a:starwardlove:1570666942233055312>")
STATIC_BUTTONS = [
    {
        "label": "Citlali News",
        "url": "https://discord.gg/HyrVP9wRXu",
        "emoji": {"id": "1439878792653832253", "name": "starward11", "animated": True},
    },
    {
        "label": "Donate",
        "url": "https://ko-fi.com/jieunlatte",
        "emoji": {"id": "1509026327548657914", "name": "starwardfans", "animated": True},
    },
]


def get_webhook_for_account(account: str) -> str | None:
    sanitized = re.sub(r"[^A-Za-z0-9]", "_", account).upper()
    env_key = f"WEBHOOK_{sanitized}"
    webhook = os.getenv(env_key)
    if webhook:
        return webhook
    if DEFAULT_WEBHOOK_URL:
        return DEFAULT_WEBHOOK_URL
    return None


_SEEN_DAYS: dict = {}


def load_posted_urls() -> set:
    """Load the dedup cache; returns the key SET, keeps seen-stamps in
    `_SEEN_DAYS` (round 132 — see the CACHE_FILE note).

    Accepts the v2 `{"version": 2, "seen": {key: day}}` shape and the legacy
    bare list. Legacy keys are stamped YESTERDAY on migration: they are the
    oldest keys with a known day, so the first pressure evicts them and never
    a key this run actually listed (today) or posted (today). That ordering is
    the whole point — see the CACHE_FILE note.
    """
    global _SEEN_DAYS
    _SEEN_DAYS = {}
    if not os.path.exists(CACHE_FILE):
        return set()
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception as e:
        logging.error(f"dedup cache: could not read {CACHE_FILE} ({e}) — "
                      f"no keys are cached this run; every listed entry is "
                      f"eligible for delivery. Restore the file before rerunning.")
        return set()

    today = _dedup_today()
    if isinstance(raw, dict) and isinstance(raw.get("seen"), dict):
        for key, day in raw["seen"].items():
            if not isinstance(key, str) or not key:
                continue
            try:
                _SEEN_DAYS[key] = int(day)
            except (TypeError, ValueError):
                _SEEN_DAYS[key] = 0
        return set(_SEEN_DAYS)
    if isinstance(raw, dict) and isinstance(raw.get("seen"), list):
        # Half-written v2 shape ({"version": 2, "seen": [...]}) — treat the
        # list as a legacy key list instead of caching "version"/"seen".
        _SEEN_DAYS = {k: today - 1 for k in raw["seen"] if isinstance(k, str) and k}
        logging.warning(f"dedup cache: v2 header with a key list in {CACHE_FILE} "
                        f"— migrated its {len(_SEEN_DAYS)} key(s).")
        return set(_SEEN_DAYS)
    if isinstance(raw, dict):
        # Unknown dict shape (hand-edited / future schema): keep its keys as
        # cache hits at day 0 rather than dropping the guard wholesale.
        logging.warning(f"dedup cache: unrecognised dict shape in {CACHE_FILE} "
                        f"— keeping its {len(raw)} key(s) at day 0.")
        _SEEN_DAYS = {k: 0 for k in raw if isinstance(k, str) and k}
        return set(_SEEN_DAYS)
    if isinstance(raw, list):
        _SEEN_DAYS = {k: today - 1 for k in raw if isinstance(k, str) and k}
        logging.info(f"dedup cache: migrated legacy key list "
                     f"({len(_SEEN_DAYS)} key(s)) to v2 seen-map.")
        return set(_SEEN_DAYS)
    logging.error(f"dedup cache: {CACHE_FILE} is neither a key list nor a v2 "
                  f"seen-map — no keys are cached this run.")
    return set()


def _shrink_posted_urls(posted_urls: set, keep_newest: frozenset = frozenset(),
                        touch: frozenset = frozenset()) -> set:
    """Round 132: SEEN-LRU retention (see the CACHE_FILE note).

    Every key that is posted this run (`keep_newest`) or still listed by a
    feed this run (`touch`) is stamped with today. Each account keeps its
    `MAX_CACHE_SIZE_PER_ACCOUNT` most-recently-seen keys, then the global
    `MAX_CACHE_SIZE_TOTAL` backstop is applied the same way, so an id that a
    fallback instance keeps re-serving can never fall below the quota floor
    while it is still reachable.

    Round 34 (2026-09-28) history: the pre-round-34 `sorted(...)[-N:]` slice
    was a LEXICOGRAPHIC eviction that dropped the alphabetically-first
    account on every save; round 34 replaced it with newest-tweet-id-first,
    which still evicted every freshly posted OLD id (round 132 evidence).
    `keep_newest` keys survive whatever else is trimmed.
    """
    global _SEEN_DAYS
    today = _dedup_today()
    # A key absent from the seen-map was added this run (e.g. posted or
    # recovered from posted_messages) — it is fresh by definition.
    days = {key: _SEEN_DAYS.get(key, today) for key in posted_urls}
    for key in (frozenset(keep_newest) | frozenset(touch)):
        if key in days:
            days[key] = today

    by_acc: dict = {}
    for key in posted_urls:
        by_acc.setdefault(_dedup_group(key), []).append(key)

    def _order(keys) -> list:
        # Least-recently-seen first; the key is only a deterministic tiebreak
        # (it no longer decides WHAT gets dropped, only the order within a day).
        return sorted(keys, key=lambda k: (days[k], k))

    kept: set = set()
    evicted: set = set()
    for keys in by_acc.values():
        ordered = _order(keys)
        kept.update(ordered[-MAX_CACHE_SIZE_PER_ACCOUNT:])
        if len(ordered) > MAX_CACHE_SIZE_PER_ACCOUNT:
            evicted.update(ordered[:-MAX_CACHE_SIZE_PER_ACCOUNT])
    # Global backstop (never expected to trigger: 9 accounts x 250 << 10000).
    if len(kept) > MAX_CACHE_SIZE_TOTAL:
        ordered = _order(kept)
        kept = set(ordered[-MAX_CACHE_SIZE_TOTAL:])
        evicted.update(ordered[:-MAX_CACHE_SIZE_TOTAL])
    # Belt and braces: keys posted THIS run always survive.
    kept |= frozenset(keep_newest) & posted_urls
    evicted -= kept
    _SEEN_DAYS = {key: days[key] for key in kept}
    if evicted:
        logging.warning(f"dedup cache: evicted {len(evicted)} least-recently-seen "
                        f"key(s) (per-account cap {MAX_CACHE_SIZE_PER_ACCOUNT}): "
                        f"{sorted(evicted)[:10]}")
    # Hard capacity limit: if one run LISTS more keys than the quota, some of
    # them cannot be kept and will be re-posted when the fleet serves them
    # again. No retention policy can prevent that; surface it for tuning.
    forced_out = ((frozenset(touch) & posted_urls) - kept)
    if forced_out:
        logging.warning(f"dedup cache: {len(forced_out)} key(s) listed THIS RUN "
                        f"could not be kept — a listing window larger than the "
                        f"per-account cap of {MAX_CACHE_SIZE_PER_ACCOUNT}; raise that Variable. "
                        f"They will be re-posted if a listing serves them again: "
                        f"{sorted(forced_out)[:10]}")
    return kept


def save_posted_urls(posted_urls: set, keep_newest: frozenset = frozenset(),
                     touch: frozenset = frozenset()) -> set:
    """Save the dedup cache and return the set actually written ({} on a
    failed write).

    Round 132: writes the v2 seen-map (JSON object, keys sorted, 2-space
    indent) so retention survives across runs and quiet runs stay
    byte-identical (no cache commit). Round 34's per-account trim lives in
    `_shrink_posted_urls`.
    """
    try:
        kept = _shrink_posted_urls(posted_urls, keep_newest, touch)
        payload = {"version": DEDUP_CACHE_VERSION,
                   "seen": {key: _SEEN_DAYS[key] for key in sorted(kept)}}
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, sort_keys=True)
        return kept
    except Exception as e:
        logging.error(f"Error saving cache: {e}")
        return set()


def accent_from_color(color) -> int:
    """Null-safe hex color -> int (tweet color can legitimately be null)."""
    try:
        if not color:
            return 0x1DA1F2
        return int(str(color).lstrip("#"), 16)
    except (ValueError, TypeError):
        return 0x1DA1F2


def linkify_text(text: str) -> str:
    """
    Makes #hashtags and @mentions clickable inside tweet text, exactly like
    FxTwitter's own auto-embeds do:
        #zzzero   -> [#zzzero](https://x.com/hashtag/zzzero)
        @user     -> [@user](https://x.com/user)
    Lookbehinds protect URLs (example.com/path#anchor) and emails (a@b.com).
    Bare http(s) links in the text are already auto-linked by Discord.
    Round 28 (2026-09-18): the hashtag is percent-encoded in the link
    target — some artists put non-ASCII characters inside tags (live case:
    #zzzero + U+3164 HANGUL FILLER, zzzeroㅤ), and the raw character made
    Discord's markdown parser reject the link (literal [#tag ](...) text
    printed). The URL now matches exactly what X itself links to
    (x.com/hashtag/zzzero%E3%85%A4): pure ASCII, always clickable.
    """
    if not text:
        return ""
    def _link_hashtag(match: "re.Match") -> str:
        tag = match.group(1)
        return f"[#{tag}](https://x.com/hashtag/{url_quote(tag, safe='')})"

    text = re.sub(r"(?<![\w/])#(\w+)", _link_hashtag, text)
    text = re.sub(r"(?<![\w@/])@([A-Za-z0-9_]{1,15})", r"[@\1](https://x.com/\1)", text)
    return text


def translation_is_identical(original: str, translated: str) -> bool:
    """round 28 (2026-09-18): X's per-tweet `lang` is an automatic language
    GUESS, and it misfires on short/ambiguous text — e.g. 'Maintenance 🩸
    #zzzero #Claret #Roxy' (one word that exists in several languages +
    hashtags) came back as lang=fr. The /en call still answers with a
    `translation` object, but its text is the SAME as the original (the
    translator had nothing to change), so posting it as 'Translated from
    French' is wrong. This compares the two texts case/whitespace/
    punctuation/emoji-insensitively: if they are the same, the card is
    posted as-is (no translation block). A real translation always differs."""
    def _norm(s: str) -> str:
        s = (s or "").lower()
        s = re.sub(r"[^\w]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()
    return _norm(original) == _norm(translated)


def chunk_text(text: str, max_components: int = MAX_TEXT_COMPONENTS) -> list:
    """
    Splits body text into <= max_components chunks, each <= TEXT_CHUNK_SIZE
    (an EMPTY string yields ZERO chunks — a 0-length text component is what
    caused Discord's 400 {"components": ["0"]} errors). Prefers cutting at
    newlines. Over-long text is cut off with an explicit truncation note.
    """
    text = (text or "").strip()
    if not text:
        return []
    cap = TEXT_CHUNK_SIZE * max_components
    truncated = len(text) > cap
    if truncated:
        text = text[:cap]
    chunks = []
    i = 0
    while i < len(text) and len(chunks) < max_components:
        end = min(i + TEXT_CHUNK_SIZE, len(text))
        if end < len(text):
            newline_cut = text.rfind("\n", i, end)
            if newline_cut > i + TEXT_CHUNK_SIZE // 2:
                end = newline_cut + 1
        part = text[i:end].strip()
        if part:
            chunks.append(part)
        i = end
    if truncated or i < len(text):
        marker = "\n… *(open the post for the full text)*"
        chunks[-1] = chunks[-1][:TEXT_CHUNK_SIZE - len(marker)] + marker
    return chunks


def resolve_tweet_ts(tweet: dict, fallback_ts: float) -> int:
    """Best-effort tweet creation time for the Discord <t:...> timestamp."""
    stamp = tweet.get("created_timestamp")
    if isinstance(stamp, (int, float)) and stamp > 0:
        return int(stamp)
    created_at = tweet.get("created_at")
    if created_at:
        try:
            return int(parsedate_to_datetime(str(created_at)).timestamp())
        except Exception:
            pass
    return int(fallback_ts)


# ---------------------------------------------------------------------------
# ■ SMART MEDIA HANDLING (videos, GIFs, portraits, card images)
# ---------------------------------------------------------------------------
def ranked_mp4_variants(video: dict) -> list:
    """FxTwitter's formats[] list, mp4s only, highest bitrate first."""
    formats = [f for f in (video.get("formats") or []) if isinstance(f, dict)]
    mp4s = [f for f in formats if f.get("container") == "mp4" and f.get("url")]
    mp4s.sort(key=lambda f: f.get("bitrate") or 0, reverse=True)
    return [f["url"] for f in mp4s]


def is_risky_unknown_video(video: dict) -> bool:
    """Only used when size can't be probed: > 5 min AND >= 1080p = risky."""
    duration = video.get("duration") or 0
    pixels = (video.get("width") or 0) * (video.get("height") or 0)
    return duration > RISKY_DURATION_SECONDS and pixels >= RISKY_MIN_PIXELS


def is_gif_video(video: dict) -> bool:
    """True for X "GIFs" — they arrive as tiny looping tweet_video mp4s."""
    url = video.get("url") or ""
    return video.get("type") == "gif" or "tweet_video" in url


def media_entry_is_video(entry: dict) -> bool:
    """ROUND 73: True when a media entry is a video/GIF (vs a photo).

    Used for the canonical `media.all` list, whose entries carry the API's
    own `type` ("photo" | "video" | "gif"). A missing/unknown type falls back
    to the video-only keys, so a stripped-down provider payload is still
    classified correctly instead of being emitted as a photo tile.
    """
    entry = entry if isinstance(entry, dict) else {}
    kind = str(entry.get("type") or "").strip().lower()
    if kind in ("video", "gif", "animated_gif"):
        return True
    if kind == "photo":
        return False
    return bool(entry.get("formats") or entry.get("thumbnail_url")
                or entry.get("duration"))


def canonical_media_entries(media: dict | None) -> list:
    """ROUND 73: one tweet's media in the tweet's OWN (canonical) order.

    FxEmbed/FxTwitter returns `media.all` — every photo and video/GIF in the
    tweet's extended_entities order — alongside the per-type `photos` and
    `videos` subsets. Reading the subsets separately reordered mixed posts
    (the observed live case: the source order JPG -> GIF 1 -> GIF 2 -> GIF 3
    reached Discord as GIF, GIF, GIF, JPG).

    `all` wins when the API returns it; otherwise the legacy videos-then-
    photos order is preserved verbatim, so providers that do not return it
    (vxtwitter, twitterez) and photo-only / video-only posts are unchanged.
    Entries without a usable URL are dropped, and the input is never mutated.
    """
    media = media if isinstance(media, dict) else {}
    entries = [e for e in (media.get("all") or []) if isinstance(e, dict) and e.get("url")]
    if entries:
        return entries[:MAX_TWEET_MEDIA]
    ordered = [v for v in (media.get("videos") or []) if isinstance(v, dict) and v.get("url")]
    ordered += [p for p in (media.get("photos") or []) if isinstance(p, dict) and p.get("url")]
    return ordered[:MAX_TWEET_MEDIA]


def gallery_video_url(video: dict, raw_url: str) -> str:
    """
    Gallery URL for a video. Portrait/vertical videos (h > w) were once
    observed to "load but not play" right after posting, but follow-up tests
    showed the SAME direct URLs playing fine in Components V2 shortly after
    (even media that had failed earlier) — a transient Discord proxy warm-up
    issue, not a real incompatibility. So direct URLs are used for everything
    (same as every other embed service, and no extra load on FxTwitter).
    If genuine portrait breakage is ever confirmed again, set
    PORTRAIT_PROXY = True to re-route vertical videos through FxTwitter's
    embed proxy (/2/go?url=), which historically played them.
    """
    if PORTRAIT_PROXY:
        width = video.get("width") or 0
        height = video.get("height") or 0
        if height > width > 0:
            return FXTWITTER_VIDEO_PROXY + url_quote(raw_url, safe="")
    return raw_url


async def probe_video_size(session: aiohttp.ClientSession, url: str,
                           timeout: int = 8) -> int | None:
    """
    Returns the video's real byte size, or None if it can't be determined.
    Probes the DIRECT twimg URL (never the proxy wrapper).
    HEAD first; falls back to a 1-byte Range GET + Content-Range.
    """
    try:
        async with session.head(url, headers=BROWSER_HEADERS, allow_redirects=True,
                                timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) > 0:
                return int(cl)
    except Exception:
        pass
    try:
        headers = {**BROWSER_HEADERS, "Range": "bytes=0-0"}
        async with session.get(url, headers=headers, allow_redirects=True,
                               timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            content_range = resp.headers.get("Content-Range")  # "bytes 0-0/949197256"
            if content_range and "/" in content_range:
                total = content_range.rsplit("/", 1)[1].strip()
                if total.isdigit() and int(total) > 0:
                    return int(total)
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit() and int(cl) > 0:
                return int(cl)
    except Exception:
        pass
    return None


async def _probe_media_content_type(session: aiohttp.ClientSession, url: str,
                                    referer: str | None = None) -> str:
    """ROUND 73: HEAD-checks a URL and returns its ACTUAL, lowercased
    Content-Type when it answers 200 with an image type — "" otherwise.

    The returned type is what the caller trusts, never the URL extension:
    a converter may answer a `.webp` URL with an AVIF (or the other way
    round), and the live round-11 chain assumed the extension was honest.
    ROUND 11: optional referer for header-gated converters (gifconvert).
    """
    try:
        headers = dict(BROWSER_HEADERS)
        if referer:
            headers["Referer"] = referer
        async with session.head(url, headers=headers, allow_redirects=True,
                                timeout=aiohttp.ClientTimeout(total=8)) as resp:
            content_type = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            return content_type if resp.status == 200 and content_type.startswith("image/") else ""
    except Exception:
        return ""


def image_format_tier(content_type: str) -> str:
    """ROUND 73: class a converter answer by its real content type.

      "animated" — image/webp or image/gif: Discord loops these inline, the
                   behaviour a re-rendered X "GIF" is supposed to have.
      "avif"     — the AVIF family: possibly a static first frame in
                   Discord's gallery preview, so usable only as a last
                   resort (see resolve_gif_image).
      "other"    — any other image type (png/jpeg/…): a static picture.
      ""         — not an image answer at all (or no answer).
    """
    ct = str(content_type or "").split(";")[0].strip().lower()
    if not ct.startswith("image/"):
        return ""
    if ct in ANIMATED_IMAGE_TYPES:
        return "animated"
    if ct in AVIF_IMAGE_TYPES:
        return "avif"
    return "other"


async def _probe_image_url(session: aiohttp.ClientSession, url: str,
                           referer: str | None = None) -> bool:
    """HEAD-checks that a URL answers 200 with an image content type.
    ROUND 11: optional referer for header-gated converters (gifconvert).
    ROUND 73: thin wrapper over _probe_media_content_type."""
    return bool(await _probe_media_content_type(session, url, referer=referer))


# ROUND 73: the GIF converter chain, as (url, source, referer) triples in
# probe order (round 11 — unchanged URLs and order). Empty for anything that
# is not a tweet_video mp4: no converter can re-encode it.
_GIF_MP4_RE = re.compile(r"tweet_video/([^./]+)\.mp4")


def gif_converter_candidates(video_url: str) -> tuple:
    """ROUND 73: the animated-rendition candidates to probe, in order:

      1. gif.fxtwitter.com/tweet_video/<id>.webp — the official FxTwitter
         asset that V1 embeds use. Verified INTERMITTENTLY DOWN (Cloudflare
         530/1033), so it's only used when the probe succeeds.
      2. gifconvert.vxtwitter.com/convert.webp?url=<mp4> — BetterTwitFix's
         converter (round 11; the exact URL shape vxtwitter's own embeds
         use). Header-gated: probed with a browser Referer.
      3. gifconvert.vxtwitter.com/convert.gif?url=<mp4>
      4. fastgif-production.up.railway.app/tweet_video/<id>.gif — independent
         third-party converter (round 6; OFFLINE since 2026-09-17 — last
         probe only, auto-revives if it returns).
    """
    match = _GIF_MP4_RE.search(str(video_url or ""))
    if not match:
        return ()
    key = match.group(1)
    vc_quoted = url_quote(video_url, safe="")
    referer = "https://vxtwitter.com"
    return (
        (GIF_WEBP_BASE + key + ".webp", "gif.fxtwitter", None),
        (GIFCONVERT_BASE + "webp?url=" + vc_quoted, "gifconvert", referer),
        (GIFCONVERT_BASE + "gif?url=" + vc_quoted, "gifconvert", referer),
        (GIF_RAILWAY_BASE + key + ".gif", "fastgif", None),
    )


def gif_avif_candidates(video_url: str) -> tuple:
    """ROUND 73: the two known AVIF routes, as (url, source, referer) triples
    — the same shape as gif_converter_candidates(), for the same reason.

    Only the last-resort path probes these (see probe_gif_avif_routes): an
    AVIF can preview as a static frame in Discord's gallery, so it must never
    win over an animated WebP/GIF or over a playable mp4.

    gifconvert is HEADER-GATED (500 to plain clients), so its AVIF route
    carries the same browser Referer as its .webp/.gif probes — without it
    the route would look dead in production even when it is serving.
    """
    match = _GIF_MP4_RE.search(str(video_url or ""))
    if not match:
        return ()
    key = match.group(1)
    vc_quoted = url_quote(video_url, safe="")
    return (
        (GIF_WEBP_BASE + key + ".avif", "gif.fxtwitter-avif", None),
        (GIFCONVERT_BASE + "avif?url=" + vc_quoted, "gifconvert-avif",
         "https://vxtwitter.com"),
    )


async def probe_gif_candidates(session: aiohttp.ClientSession,
                               video_url: str) -> tuple:
    """ROUND 73: ONE probe pass over the animated converter chain.

    Returns (url, source, avif_url, avif_source) — empty strings for the
    parts that did not answer:

      • url / source            — the first candidate whose RETURNED content
                                  type really is an animated image
                                  (image/webp | image/gif). A static picture
                                  or a video answer is ignored: the extension
                                  is never trusted.
      • avif_url / avif_source  — the first candidate that answered with an
                                  AVIF (source suffixed "-avif"). Remembered,
                                  never preferred.

    The AVIF *routes* are deliberately NOT probed here: probe_gif_avif_routes()
    asks them, and only when a caller has decided the mp4 is unusable. That
    keeps this pass to at most 4 HEADs for a GIF — the caller reuses the
    remembered AVIF instead of running the chain a second time.
    """
    url, source, avif_url, avif_source = "", "", "", ""
    for candidate, candidate_source, referer in gif_converter_candidates(video_url):
        content_type = await _probe_media_content_type(session, candidate,
                                                      referer=referer)
        tier = image_format_tier(content_type)
        if tier == "animated":
            return candidate, candidate_source, avif_url, avif_source
        if tier == "avif" and not avif_url:
            # Remember the URL that ANSWERED — an extension is not evidence.
            avif_url, avif_source = candidate, candidate_source + "-avif"
    return url, source, avif_url, avif_source


async def probe_gif_avif_routes(session: aiohttp.ClientSession,
                                video_url: str) -> tuple[str, str]:
    """ROUND 73: the AVIF last resort — at most 2 HEADs, one per known route.

    Called only when a GIF has no animated rendition AND no playable mp4, so
    a healthy card (or one the mp4 can cover) never pays for these probes.
    Each route is probed with the headers it needs: gifconvert is
    header-gated, so its AVIF probe carries the browser Referer exactly like
    its .webp/.gif probes (a Referer-less probe would 500 and make a working
    route look dead).
    """
    for candidate, source, referer in gif_avif_candidates(video_url):
        if image_format_tier(await _probe_media_content_type(
                session, candidate, referer=referer)) == "avif":
            return candidate, source
    return "", ""


async def resolve_gif_image(session: aiohttp.ClientSession,
                            video_url: str,
                            allow_avif: bool = False) -> tuple[str | None, str]:
    """
    X GIFs ship as tweet_video/*.mp4. Community converters re-encode them
    into REAL animated images that Discord renders inline (better than an mp4
    player for tiny loops). The chain is probed in the round-11 order — never
    forced (gif_converter_candidates) — and this is the single-GIF API:

      resolve_gif_image(...)                    -> the animated rendition, or
                                                   (None, "") — the caller then
                                                   keeps the mp4 (it still
                                                   plays, just as a video)
      resolve_gif_image(..., allow_avif=True)   -> the same, but when nothing
                                                   animated answers the AVIF
                                                   remembered from the SAME
                                                   single pass is returned
                                                   (source "<source>-avif"),
                                                   else the AVIF routes are
                                                   probed (2 extra HEADs).

    ROUND 73: an answer only WINS when its returned content type really is an
    animated image (image/webp | image/gif) — the extension is not trusted,
    and a static picture is never preferred over the mp4. An AVIF is a LAST
    RESORT only (Discord's gallery preview can paint one as a static first
    frame while it still animates when opened), which is why
    collect_media() keeps the mp4 — and reuses the remembered AVIF from
    probe_gif_candidates() — instead of calling this twice.
    """
    url, source, avif_url, avif_source = await probe_gif_candidates(session, video_url)
    if url:
        return url, source
    if not allow_avif:
        return None, ""
    if not avif_url:
        avif_url, avif_source = await probe_gif_avif_routes(session, video_url)
    return (avif_url, avif_source) if avif_url else (None, "")


def unresolved_media_items(message: dict | None) -> list:
    """Round 47: the media items Discord did NOT finish resolving.

    Walks a created/edited message's components tree and returns every media
    gallery item whose `media` has no dimensions or no content type — the
    exact shape of a tile that renders as "Image failed to load". An item
    Discord resolved carries width/height > 0 and a content_type.
    """
    if not isinstance(message, dict):
        return []
    bad = []

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
            return
        if not isinstance(node, dict):
            return
        def check_media(media):
            media = media or {}
            if not isinstance(media, dict) or not media.get("url"):
                return
            if (not media.get("content_type")
                    or not media.get("width") or not media.get("height")):
                bad.append(media.get("url"))

        for item in node.get("items") or []:
            check_media((item or {}).get("media"))
        # Round 49: a SECTION ACCESSORY (type 11 thumbnail) keeps its media
        # outside items[], so round 47 never saw a thumbnail Discord failed
        # to resolve. Same failure shape, same cure.
        check_media(node.get("media"))
        accessory = node.get("accessory")
        if isinstance(accessory, dict):
            check_media(accessory.get("media"))
        walk(node.get("components") or [])

    walk(message.get("components") or [])
    return bad


# Round 56: video renditions are the media that NEEDS the heal — the player
# will not start on a tile Discord left unresolved, while image tiles render
# from their raw/proxy URL regardless. tweet_video mp4s (X "GIFs") count as
# video; converted .gif/.webp image files do not.
_VIDEO_URL_RE = re.compile(r"\.(?:mp4|m4v|mov|webm|m3u8)(?:[?#]|$)", re.I)


def is_video_media_url(url) -> bool:
    """Round 56: True when a media URL is a video rendition (player-rendered)."""
    u = str(url or "")
    return bool(_VIDEO_URL_RE.search(u)) or "video.twimg.com" in u.lower()


# ---------------------------------------------------------------------------
# ROUND 128 (2026-12-24): a CONVERTED GIF is not a photo — it is heal-eligible.
# Production card Wuthering_Waves/2136024079828463675 ("Post-Lament
# Anthropocene") posted three gallery tiles as
# `gif.fxtwitter.com/tweet_video/<id>.webp`. Discord's own POST echo carried a
# proxy_url for them but NO width/height/content_type (the pbs photo in the SAME
# gallery carried all three), and the three tiles still read "Image not found"
# hours later — so the round-56 assumption ("an image tile renders from its raw
# URL even while Discord's probe is cold") does NOT hold for a third-party
# conversion. The same server unfurled those very webp URLs fine minutes later,
# which is the round-47 cold-proxy shape, and the proven cure is a same-payload
# re-edit. Photos and tweet_video_thumb still require MEDIA_HEAL_SCOPE=all.
# Classified by HOST/PATH, never by a response header: the header is empty
# exactly when the tile is unresolved.
# ---------------------------------------------------------------------------
_CONVERTED_GIF_HOSTS = (
    "gif.fxtwitter.com",
    "gifconvert.vxtwitter.com",
    "fastgif-production.up.railway.app",
)
_CONVERTED_GIF_SUFFIXES = (".webp", ".gif", ".avif")


def is_converted_gif_url(url) -> bool:
    """Round 128: True for a community GIF-conversion rendition.

    The host is PARSED, not substring-searched: `gif.fxtwitter.com.evil.test`
    is not a converter, and a `/tweet_video/...webp` inside a query string is
    not a path. An unparseable URL is simply not eligible.
    """
    u = str(url or "").strip()
    if not u:
        return False
    try:
        parts = urlsplit(u)
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in _CONVERTED_GIF_HOSTS):
        return True
    path = (parts.path or "").lower()
    return "/tweet_video/" in path and path.endswith(_CONVERTED_GIF_SUFFIXES)


def heal_eligible_items(message: dict | None) -> list:
    """Round 56 (+128): the unresolved media items the heal pass acts on.

    Default scope ('video'): video renditions (round 47 — a cold mp4 player
    never starts) **and** converted GIF renditions (round 128 — Discord left
    three of them unresolved for hours on a live card). Cold first-party PHOTO
    tiles stay exempt, because they were observed rendering fine without an
    edit (2026-10-02). MEDIA_HEAL_SCOPE=all restores round-47 behaviour for
    every media type; MEDIA_HEAL_SCOPE=off disables the pass entirely (56b).
    """
    if MEDIA_HEAL_SCOPE == "off":
        return []
    items = unresolved_media_items(message)
    if MEDIA_HEAL_SCOPE == "all":
        return items
    return [u for u in items if is_video_media_url(u) or is_converted_gif_url(u)]


async def heal_unresolved_media(session: aiohttp.ClientSession, pending: list) -> list:
    """Round 47: re-edit messages whose media Discord left unresolved.

    `pending` is a list of (webhook_url, message_id, payload, key) tuples
    collected during the run. Each one is PATCHed with the IDENTICAL payload
    after MEDIA_HEAL_DELAY_SECONDS — the same thing as opening the message in
    Discohook and pressing Edit without changing anything, which is what was
    proven to make a cold video.twimg.com rendition play.

    Every message is healed CONCURRENTLY and only after the posting loop has
    finished, so this never delays a post.

    ROUND 100: returns the tuples whose media was STILL unresolved when the
    bounded edits ran out (empty when everything resolved, was skipped or
    stopped for a terminal reason) — carry_over_media_heal() records them so
    the next runs keep trying.
    """
    if not (MEDIA_HEAL and MEDIA_HEAL_SCOPE != "off" and pending):
        return []
    _media_heal_stat("queued", len(pending))

    async def heal_one(webhook_url, message_id, payload, key):
        url = f"{webhook_url}/messages/{message_id}?with_components=true"
        for attempt in range(1, max(1, MEDIA_HEAL_ATTEMPTS) + 1):
            await asyncio.sleep(MEDIA_HEAL_DELAY_SECONDS)
            # Discord may finish proxying during the wait. Revalidate before editing
            # so a healthy video is not repeatedly PATCHed based on stale POST metadata.
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as current:
                    if current.status == 200:
                        message = await current.json()
                        if (isinstance(message, dict) and isinstance(message.get("components"), list)
                                and not heal_eligible_items(message)):
                            logging.info(f"MEDIA-HEAL {key}: skipped after revalidation — "
                                         "no unresolved eligible media remains.")
                            _media_heal_stat("resolved_get")
                            return
                    elif current.status in (401, 403, 404):
                        logging.info(f"MEDIA-HEAL {key}: revalidation HTTP {current.status}; stopped.")
                        _media_heal_stat("terminal_stops")
                        return
                    else:
                        _media_heal_stat("revalidation_errors")
                        logging.info(f"MEDIA-HEAL {key}: revalidation HTTP {current.status}; "
                                     "retaining bounded edit policy.")
            except Exception:
                # A transient GET failure does not disable the existing bounded heal.
                _media_heal_stat("revalidation_errors")
                logging.info(f"MEDIA-HEAL {key}: revalidation unavailable; retaining bounded edit.")
            try:
                _media_heal_stat("in_run_patches")
                async with session.patch(url, json=payload) as resp:
                    if resp.status != 200:
                        logging.error(f"MEDIA-HEAL {key}: edit HTTP {resp.status}.")
                        if resp.status == 429 or 500 <= resp.status <= 599:
                            _media_heal_stat("retryable_edit_errors")
                            retry_at = int(time.time()) + media_heal_carry_backoff_seconds(1)
                            retry_after_epoch = _media_heal_retry_after_epoch(resp.headers)
                            if retry_after_epoch:
                                retry_at = max(retry_at, retry_after_epoch)
                            # Defer transient failures to carry-over; honor
                            # Discord's Retry-After when it exceeds the baseline.
                            return (webhook_url, message_id, payload, key, retry_at)
                        _media_heal_stat("terminal_stops")
                        return
                    edited = await resp.json()
            except Exception as e:
                _media_heal_stat("retryable_edit_errors")
                logging.error(f"MEDIA-HEAL {key}: edit error ({type(e).__name__}); carrying to a later run.")
                retry_at = int(time.time()) + media_heal_carry_backoff_seconds(1)
                return (webhook_url, message_id, payload, key, retry_at)
            still_bad = heal_eligible_items(edited)
            if not still_bad:
                _media_heal_stat("resolved_patch")
                logging.info(f"MEDIA-HEAL {key}: media resolved after edit "
                             f"#{attempt} — the media now renders.")
                return
            logging.info(f"MEDIA-HEAL {key}: still unresolved after edit "
                         f"#{attempt} ({len(still_bad)} item(s)).")
        _media_heal_stat("exhausted")
        logging.warning(f"MEDIA-HEAL {key}: media still unresolved after "
                        f"{MEDIA_HEAL_ATTEMPTS} edit(s); playback remains unverified"
                        + (" — carried over to the next runs." if MEDIA_HEAL_CARRY_HOURS
                           else "."))
        return (webhook_url, message_id, payload, key)

    logging.info(f"MEDIA-HEAL: {len(pending)} message(s) posted with unresolved "
                 f"media — re-editing each in {MEDIA_HEAL_DELAY_SECONDS}s.")
    results = await asyncio.gather(*[heal_one(*item) for item in pending],
                                   return_exceptions=True)
    leftovers = []
    for item, result in zip(pending, results):
        if isinstance(result, tuple):
            leftovers.append(result)
        elif isinstance(result, BaseException):
            _media_heal_stat("retryable_edit_errors")
            logging.error(f"MEDIA-HEAL {item[3]}: unexpected heal error "
                          f"({type(result).__name__}); carrying to a later run.")
            leftovers.append(item)
    return leftovers


# ---------------------------------------------------------------------------
# ■ ROUND 100: MEDIA-HEAL CARRY-OVER (state file + per-run pass)
# ---------------------------------------------------------------------------
def load_media_heal_pending(path: str | None = None) -> dict:
    """The carried-over heal records: {key: record}. {} when absent/invalid."""
    path = path or MEDIA_HEAL_PENDING_FILE
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        logging.warning(f"MEDIA-HEAL CARRY: {path} unreadable ({e}); starting empty.")
        return {}


def save_media_heal_pending(records: dict, path: str | None = None) -> bool:
    """Write the records sorted and indented (byte-stable: a quiet run creates
    no cache commit). The file is written even when empty so the workflow's
    `git add` always finds it."""
    path = path or MEDIA_HEAL_PENDING_FILE
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2, sort_keys=True, ensure_ascii=False)
            f.write("\n")
        return True
    except Exception as e:
        logging.error(f"MEDIA-HEAL CARRY: could not save {path}: {e}")
        return False


def media_heal_record(message_id, payload, key: str, now: int,
                      next_edit_at: int | None = None) -> dict:
    """A carry-over record; stores an account, never its webhook URL.

    `first_seen`/`last_checked` are merge keys. `next_edit_at` is optional so
    older records remain immediately eligible for their next carried edit.
    """
    record = {"account": _dedup_group(key), "message_id": str(message_id), "payload": payload,
              "first_seen": int(now), "last_checked": int(now), "runs": 0}
    if next_edit_at and int(next_edit_at) > int(now):
        record["next_edit_at"] = int(next_edit_at)
    return record


def _record_is_sane(record) -> bool:
    return (isinstance(record, dict) and isinstance(record.get("payload"), dict)
            and bool(record.get("message_id")) and bool(record.get("account")))


async def carry_over_media_heal(session: aiohttp.ClientSession, records: dict,
                                leftovers: list, now: int | None = None) -> dict:
    """ROUND 100: one carry-over pass. Returns the records to persist.

    For every record from EARLIER runs (oldest first, at most
    MEDIA_HEAL_CARRY_MAX_PER_RUN):
      • older than MEDIA_HEAL_CARRY_HOURS          -> dropped (warning)
      • no webhook for its account any more        -> dropped
      • GET 200 and no unresolved eligible media   -> resolved on its own, dropped
      • GET 401/403/404 (deleted, token changed)   -> dropped
      • otherwise ONE identical edit when its persisted backoff is due
      • unresolved/transient edit error              -> kept with 20/40/60 min backoff
      • before the next edit is due                  -> GET-only check; no cache churn
    Then this run's `leftovers` (from heal_unresolved_media) are added as new
    records. With MEDIA_HEAL_CARRY_HOURS=0 nothing is added or processed and
    the existing records are returned untouched. `records` is not mutated.
    """
    now = int(now if now is not None else time.time())
    kept = {k: v for k, v in (records or {}).items() if _record_is_sane(v)}
    if MEDIA_HEAL_CARRY_HOURS <= 0 or not (MEDIA_HEAL and MEDIA_HEAL_SCOPE != "off"):
        return kept
    window = MEDIA_HEAL_CARRY_HOURS * 3600
    queue = sorted(kept.items(), key=lambda kv: kv[1].get("first_seen", 0))
    outcome: dict = {"resolved": 0, "healed": 0, "gave_up": 0, "dropped": 0,
                     "kept": 0, "deferred": 0}

    async def carry_one(key, record):
        age_min = (now - int(record.get("first_seen") or now)) / 60
        if now - int(record.get("first_seen") or now) > window:
            logging.warning(f"MEDIA-HEAL CARRY {key}: still unresolved after "
                            f"{record.get('runs', 0)} carried run(s) / {age_min:.0f} min — "
                            f"giving up (MEDIA_HEAL_CARRY_HOURS={MEDIA_HEAL_CARRY_HOURS}).")
            outcome["gave_up"] += 1
            _media_heal_stat("carry_expired")
            return None
        webhook_url = get_webhook_for_account(record["account"])
        if not webhook_url:
            logging.warning(f"MEDIA-HEAL CARRY {key}: no webhook for {record['account']} — dropped.")
            outcome["dropped"] += 1
            _media_heal_stat("carry_dropped")
            return None
        _media_heal_stat("carry_checked")
        url = f"{webhook_url}/messages/{record['message_id']}?with_components=true"
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as current:
                if current.status == 200:
                    message = await current.json()
                    if (isinstance(message, dict) and isinstance(message.get("components"), list)
                            and not heal_eligible_items(message)):
                        logging.info(f"MEDIA-HEAL CARRY {key}: resolved on its own "
                                     f"({age_min:.0f} min after posting) — done.")
                        outcome["resolved"] += 1
                        _media_heal_stat("carry_resolved_get")
                        return None
                elif current.status in (401, 403, 404):
                    logging.info(f"MEDIA-HEAL CARRY {key}: message GET HTTP {current.status} "
                                 f"(deleted or webhook changed) — dropped.")
                    outcome["dropped"] += 1
                    _media_heal_stat("carry_dropped")
                    return None
                else:
                    _media_heal_stat("revalidation_errors")
                    logging.info(f"MEDIA-HEAL CARRY {key}: message GET HTTP {current.status}; "
                                 "continuing with its scheduled recovery.")
        except Exception as e:
            _media_heal_stat("revalidation_errors")
            logging.info(f"MEDIA-HEAL CARRY {key}: revalidation unavailable ({type(e).__name__}).")

        try:
            next_edit_at = int(record.get("next_edit_at") or 0)
        except (TypeError, ValueError):
            next_edit_at = 0
        if next_edit_at > now:
            minutes = max(1, round((next_edit_at - now) / 60))
            logging.info(f"MEDIA-HEAL CARRY {key}: still unresolved ({age_min:.0f} min); "
                         f"GET checked, identical edit deferred for {minutes} min.")
            outcome["kept"] += 1
            outcome["deferred"] += 1
            _media_heal_stat("carry_deferred")
            _media_heal_stat("carry_pending")
            return record  # no cache churn on a GET-only backoff run

        updated = dict(record, last_checked=now, runs=int(record.get("runs") or 0) + 1)
        _media_heal_stat("carry_patches")
        try:
            async with session.patch(url, json=record["payload"]) as resp:
                if resp.status in (401, 403, 404) or (400 <= resp.status < 500 and resp.status != 429):
                    logging.info(f"MEDIA-HEAL CARRY {key}: edit HTTP {resp.status}; terminal — dropped.")
                    outcome["dropped"] += 1
                    _media_heal_stat("terminal_stops")
                    _media_heal_stat("carry_dropped")
                    return None
                if resp.status != 200:
                    _media_heal_stat("retryable_edit_errors")
                    delay = media_heal_carry_backoff_seconds(updated["runs"])
                    if resp.status == 429:
                        retry_after_epoch = _media_heal_retry_after_epoch(resp.headers, now=now)
                        if retry_after_epoch:
                            delay = max(delay, retry_after_epoch - now)
                    updated["next_edit_at"] = now + delay
                    logging.error(f"MEDIA-HEAL CARRY {key}: edit HTTP {resp.status}; "
                                  f"next edit after {delay // 60} min.")
                    outcome["kept"] += 1
                    _media_heal_stat("carry_pending")
                    return updated
                edited = await resp.json()
        except Exception as e:
            _media_heal_stat("retryable_edit_errors")
            delay = media_heal_carry_backoff_seconds(updated["runs"])
            updated["next_edit_at"] = now + delay
            logging.error(f"MEDIA-HEAL CARRY {key}: edit error ({type(e).__name__}); "
                          f"next edit after {delay // 60} min.")
            outcome["kept"] += 1
            _media_heal_stat("carry_pending")
            return updated
        if not heal_eligible_items(edited):
            logging.info(f"MEDIA-HEAL CARRY {key}: media resolved after carried edit "
                         f"#{updated['runs']} ({age_min:.0f} min after posting) — the media now renders.")
            outcome["healed"] += 1
            _media_heal_stat("carry_resolved_patch")
            return None
        delay = media_heal_carry_backoff_seconds(updated["runs"])
        updated["next_edit_at"] = now + delay
        logging.info(f"MEDIA-HEAL CARRY {key}: still unresolved after carried edit "
                     f"#{updated['runs']} ({age_min:.0f} min); next edit after {delay // 60} min.")
        outcome["kept"] += 1
        _media_heal_stat("carry_pending")
        return updated

    result: dict = {}
    if queue:
        active = queue[:MEDIA_HEAL_CARRY_MAX_PER_RUN]
        for key, record in queue[MEDIA_HEAL_CARRY_MAX_PER_RUN:]:
            result[key] = record  # beyond this run's bound: untouched, next run
            _media_heal_stat("carry_pending")
        answers = await asyncio.gather(*[carry_one(k, r) for k, r in active],
                                       return_exceptions=True)
        for (key, record), answer in zip(active, answers):
            if isinstance(answer, dict):
                result[key] = answer
            elif isinstance(answer, BaseException):
                _media_heal_stat("revalidation_errors")
                _media_heal_stat("carry_pending")
                logging.error(f"MEDIA-HEAL CARRY {key}: unexpected error "
                              f"({type(answer).__name__}); kept for the next run.")
                result[key] = record
        logging.info(f"MEDIA-HEAL CARRY: {len(active)} carried message(s) checked — "
                     f"{outcome['resolved']} resolved on their own, {outcome['healed']} healed "
                     f"by this run's edit, {outcome['kept']} still pending "
                     f"({outcome['deferred']} edit(s) deferred by backoff), "
                     f"{outcome['gave_up']} given up, {outcome['dropped']} dropped.")
    for leftover in leftovers or []:
        if not isinstance(leftover, tuple) or len(leftover) < 4:
            logging.error("MEDIA-HEAL CARRY: malformed in-run leftover; skipped.")
            continue
        webhook_url, message_id, payload, key = leftover[:4]
        if key in result:
            continue
        retry_after_epoch = leftover[4] if len(leftover) > 4 else None
        result[key] = media_heal_record(message_id, payload, key, now,
                                        next_edit_at=retry_after_epoch)
        _media_heal_stat("carry_pending")
        logging.info(f"MEDIA-HEAL CARRY {key}: recorded for the next runs "
                     f"(up to {MEDIA_HEAL_CARRY_HOURS} h).")
    return result


async def collect_media(session: aiohttp.ClientSession, tweet_like: dict) -> tuple[list, list]:
    """
    Returns (gallery_items, notes) for any tweet-shaped object (works for
    quoted tweets too — they use the same media shape).

    ROUND 73: the gallery is built in the tweet's CANONICAL media order —
    photos and videos/GIFs interleaved exactly as the tweet posted them
    (media.all), not photos-after-videos. Photo-only and video-only posts
    with valid media URLs keep their previous order and output, and providers
    without media.all keep the legacy videos-then-photos order (see
    canonical_media_entries — an entry with no usable URL is omitted instead
    of becoming an empty tile).

    Order of decisions per video:
      • GIF (type=gif / tweet_video)  -> animated image if a converter answers
                                         (gif.fxtwitter .webp -> gifconvert
                                         .webp/.gif -> fastgif .gif, each
                                         trusted only for a really animated
                                         content type), otherwise mp4 handling
      • size <= VIDEO_SIZE_LIMIT      -> playable in gallery (portraits proxied)
      • size >  limit, variant fits   -> smaller mp4 + downgrade note
      • size >  limit, nothing fits   -> GIF: AVIF last resort, else thumbnail
                                         + "watch on X" note
      • size unknown                  -> untouched unless clearly risky
    """
    gallery_items = []
    notes = []
    media = tweet_like.get("media", {}) or {}

    for v in canonical_media_entries(media):
        if not media_entry_is_video(v):
            # a photo — emitted in place, exactly where the tweet put it
            gallery_items.append({"media": {"url": v["url"]}})
            continue
        video_url = v.get("url")
        if not video_url:
            continue
        # ROUND 73: the AVIF remembered by this item's single converter pass
        # (empty until a candidate really answered with one).
        avif_url, avif_src = "", ""

        # --- GIFs: prefer an animated image rendition (image, not video) ---
        if is_gif_video(v):
            gif_url, gif_src, avif_url, avif_src = await probe_gif_candidates(
                session, video_url)
            if gif_url:
                if gif_src != "gif.fxtwitter":
                    logging.info(f"gif.fxtwitter.com down; using {gif_src} for {video_url}")
                gallery_items.append({"media": {"url": gif_url}})
                continue
            logging.info(f"No GIF converter answered for {video_url} — keeping mp4 player.")

        size = await probe_video_size(session, video_url)

        # ROUND 10: optional gallery safety cap (GALLERY_VIDEO_LIMIT, 0 = off)
        effective_limit = GALLERY_VIDEO_LIMIT or VIDEO_SIZE_LIMIT

        if size is None:  # can't detect -> don't force a change (safe default)
            if is_risky_unknown_video(v):
                thumbnail = v.get("thumbnail_url")
                if thumbnail:
                    gallery_items.append({"media": {"url": thumbnail}})
                minutes = round((v.get("duration") or 0) / 60)
                notes.append(f"⚠️ Long high-res video (~{minutes} min) likely won't play in this "
                             f"card — [▶️ Watch it on X]({video_url})")
            else:
                gallery_items.append({"media": {"url": gallery_video_url(v, video_url)}})
            continue

        if size <= effective_limit:
            gallery_items.append({"media": {"url": gallery_video_url(v, video_url)}})
            continue

        # --- too big for Discord's gallery ---
        mb = size / (1024 * 1024)
        _variants = ranked_mp4_variants(v)
        # Probe all known MP4 renditions in descending bitrate: if the 4K
        # and 1080p files exceed the gallery cap, a 720p file can still fit.
        _candidates = _variants
        swapped = False
        for variant_url in _candidates:
            if variant_url == video_url:
                continue
            variant_size = await probe_video_size(session, variant_url)
            if variant_size is not None and variant_size <= effective_limit:
                vmb = variant_size / (1024 * 1024)
                gallery_items.append({"media": {"url": gallery_video_url(v, variant_url)}})
                notes.append(f"🔽 Original video is ~{mb:.0f} MB — showing a smaller version "
                             f"(~{vmb:.0f} MB) so it plays in Discord. "
                             f"[▶️ Watch full quality on X]({video_url})")
                logging.info(f"Video downgraded: {mb:.0f}MB -> {vmb:.0f}MB variant")
                swapped = True
                break
        if not swapped:
            # ROUND 73: a GIF whose mp4 cannot play here gets ONE last look
            # for an AVIF conversion before the static thumbnail — an AVIF
            # may preview as a still frame in Discord's gallery, but it
            # animates when opened, which beats a poster image for a loop.
            # It is reached ONLY when no animated WebP/GIF answered AND no
            # playable mp4 rendition exists, so the original video always
            # outranks it. The converter chain is NEVER re-probed: an AVIF
            # already remembered by this item's single pass is reused, and
            # only when that pass found none are the AVIF routes asked
            # (2 HEADs at most).
            if is_gif_video(v):
                if not avif_url:
                    avif_url, avif_src = await probe_gif_avif_routes(session, video_url)
                if avif_url:
                    gallery_items.append({"media": {"url": avif_url}})
                    logging.warning(f"GIF {video_url}: no animated WebP/GIF and no "
                                    f"playable mp4 — using the {avif_src} AVIF "
                                    f"(last resort; it may preview as a static "
                                    f"frame and animate once opened).")
                    continue
            thumbnail = v.get("thumbnail_url")
            if thumbnail:
                gallery_items.append({"media": {"url": thumbnail}})
            notes.append(f"⚠️ Video is ~{mb:.0f} MB — too large for this card. "
                         f"[▶️ Watch it on X]({video_url})")

    return gallery_items, notes


# ---------------------------------------------------------------------------
# ■ X ARTICLES (round 10, 2026-09-13)
# FxTwitter's API returns the full article as JSON (tweet.article):
#   title, preview_text, cover_media, media_entities,
#   content = draft.js {blocks: [...], entityMap: [...]}
# 'unstyled' blocks are paragraphs, 'atomic' blocks are media slots whose
# entityRanges[0].key indexes entityMap -> data.mediaItems[].mediaId ->
# media_entities[] (ApiImage / ApiGif / ApiVideo). No x.com scraping needed.
# ---------------------------------------------------------------------------
def article_body_text(article: dict) -> str:
    """Joins the article's text blocks into readable paragraphs."""
    paragraphs = []
    list_buf = []
    for block in (article.get("content", {}) or {}).get("blocks", []) or []:
        btype = block.get("type") or "unstyled"
        text = (block.get("text") or "").strip()
        if not text:
            continue
        if btype == "unordered-list-item":
            list_buf.append(f"• {text}")
            continue
        if list_buf:
            paragraphs.append("\n".join(list_buf))
            list_buf = []
        if btype in ("header-one", "header-two", "header-three"):
            text = f"**{text}**"
        paragraphs.append(text)
    if list_buf:
        paragraphs.append("\n".join(list_buf))
    return "\n\n".join(paragraphs)


def article_cover_item(article: dict) -> dict | None:
    """The article's banner/cover image as a gallery item (or None)."""
    info = (article.get("cover_media") or {}).get("media_info") or {}
    url = info.get("original_img_url")
    if url:
        return {"media": {"url": url}}
    return None


async def article_media_items(session: aiohttp.ClientSession,
                              article: dict) -> tuple[list, list]:
    """
    Gallery items for media embedded INSIDE the article, in document order.
    Images (ApiImage) are used as-is; GIFs (ApiGif) and videos (ApiVideo) are
    fed through collect_media() as a tweet-shaped object so they get EXACTLY
    the same handling as tweet media: the animated gif.fxtwitter/fastgif
    chain for GIFs, and size probe + downgrade notes for videos.
    """
    items = []
    notes = []
    by_id = {str(e.get("media_id")): e for e in article.get("media_entities") or []}
    entity_map = (article.get("content", {}) or {}).get("entityMap") or []
    for block in (article.get("content", {}) or {}).get("blocks", []) or []:
        if block.get("type") != "atomic":
            continue
        for er in block.get("entityRanges", []) or []:
            entry = next((em for em in entity_map
                          if str(em.get("key")) == str(er.get("key"))), None)
            if not entry:
                continue
            media_items_data = ((entry.get("value") or {}).get("data") or {}).get("mediaItems") or []
            for mi in media_items_data:
                ent = by_id.get(str(mi.get("mediaId")))
                if not ent:
                    continue
                info = ent.get("media_info") or {}
                typename = info.get("__typename")
                if typename == "ApiImage":
                    url = info.get("original_img_url")
                    if url:
                        items.append({"media": {"url": url}})
                elif typename in ("ApiGif", "ApiVideo"):
                    variants = [v for v in (info.get("variants") or [])
                                if v.get("url") and v.get("content_type") == "video/mp4"]
                    if not variants:
                        continue
                    fake_video = {
                        "url": variants[0]["url"],
                        "type": "gif" if typename == "ApiGif" else "video",
                        "formats": [{"container": "mp4", "url": v["url"],
                                     "bitrate": v.get("bitrate")} for v in variants],
                    }
                    v_items, v_notes = await collect_media(session, {"media": {"videos": [fake_video]}})
                    items.extend(v_items)
                    notes.extend(v_notes)
    return items, notes


# ---------------------------------------------------------------------------
# ■ OPENGRAPH CARD IMAGES (X Articles, link cards)
# ---------------------------------------------------------------------------
OG_IMAGE_RE = re.compile(r'<meta[^>]+(?:property|name)=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                         re.IGNORECASE)
OG_IMAGE_RE_ALT = re.compile(r'<meta[^>]+content=[\']([^"\']+)["\'][^>]+(?:property|name)=["\']og:image["\']',
                             re.IGNORECASE)
OG_IMAGE_RE_ALT2 = re.compile(r'<meta[^>]+content="([^"]+)"[^>]+(?:property|name)=["\']og:image["\']',
                              re.IGNORECASE)


async def fetch_og_image(session: aiohttp.ClientSession, url: str) -> str | None:
    """
    Fetches a page's OpenGraph image (og:image). x.com serves proper meta tags
    to crawlers — for X Articles this is the article's banner image, and for
    tweets containing a link card it's the card image. Profile pictures are
    rejected (a plain text tweet must not sprout the author's avatar).
    """
    for attempt in range(3):  # x.com rate-limits erratically -> retry with backoff
        for ua in (DISCORD_BOT_UA, BROWSER_HEADERS["User-Agent"]):
            try:
                async with session.get(url, headers={"User-Agent": ua, "Accept": "text/html"},
                                       allow_redirects=True,
                                       timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status != 200:
                        continue
                    body = await resp.content.read(512 * 1024)
                page = body.decode("utf-8", errors="ignore")
                match = (OG_IMAGE_RE.search(page) or OG_IMAGE_RE_ALT.search(page)
                         or OG_IMAGE_RE_ALT2.search(page))
                if match:
                    img = html_lib.unescape(match.group(1)).strip()
                    if img.startswith("//"):
                        img = "https:" + img
                    if img.startswith("http") and "profile_images" not in img:
                        return img
            except Exception:
                continue
        if attempt < 2:
            await asyncio.sleep(1.5)
    return None


def first_external_link(text: str) -> str | None:
    """First http(s) link in the text that isn't an X/Twitter internal URL."""
    for match in re.finditer(r"https?://[^\s]+", text or ""):
        url = match.group(0)
        if not re.search(r"//(www\.)?(x\.com|twitter\.com|t\.co|pic\.x\.com|pic\.twitter\.com)", url):
            return url
    return None


# ---------------------------------------------------------------------------
# ■ QUOTED TWEETS
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# ROUND 110 (2026-11-05): LINK / APP CARD ARTWORK AS A THUMBNAIL
# Live HonkaiNA 2118221775108771936 (photo) and 2118191579307381245 (video):
# both tweets carry an App Store app card ("Honkai: Nexus Anima · Adventure ·
# Open") under their media, and FxTwitter folds that card's artwork into the
# tweet's media list as one more photo (`pbs.twimg.com/card_img/…`, the 512 px
# app icon). It rode along as a full gallery tile next to the real media.
# A card image that accompanies NATIVE media is now the card's Section
# thumbnail (type 9 + accessory type 11) beside the header and the opening
# text — the shape Discord gives a link preview — and the gallery keeps the
# tweet's own photos/videos only. A tweet whose only picture is the card
# image is unchanged (it stays the gallery tile, as before).
# ---------------------------------------------------------------------------
_CARD_IMAGE_URL_RE = re.compile(r"^https?://pbs\.twimg\.com/card_img/", re.IGNORECASE)


def is_card_image_url(url) -> bool:
    """True for X card artwork (link / app / unified cards): only ever
    `pbs.twimg.com/card_img/…` — native tweet photos live under `/media/`."""
    return bool(_CARD_IMAGE_URL_RE.match(str(url or "")))


def split_card_thumbnail(items: list | None) -> tuple:
    """(thumbnail_item | None, gallery_items): the first card-image item
    becomes the thumbnail ONLY when native media is present; otherwise the
    list is returned unchanged (card-only tweets keep their gallery tile).
    Extra card images beyond the first stay in the gallery, never dropped."""
    items = [i for i in (items or []) if isinstance(i, dict)
             and isinstance(i.get("media"), dict) and i["media"].get("url")]
    cards = [i for i in items if is_card_image_url(i["media"]["url"])]
    native = [i for i in items if not is_card_image_url(i["media"]["url"])]
    if not cards or not native:
        return None, items
    thumb = cards[0]
    return thumb, [i for i in items if i is not thumb]


def thumbnail_section(texts: list, thumb_item: dict) -> dict:
    """A Components v2 Section: up to three text displays with the card
    artwork as its thumbnail accessory."""
    return {
        "type": 9,
        "components": [t for t in texts if t and t.get("content")][:3],
        "accessory": {"type": 11, "media": {"url": thumb_item["media"]["url"]}},
    }


def media_gallery_components(items: list, *, grouped: bool | None = None) -> list:
    """Build ordered galleries, preserving legacy grouping for up to four items.

    By default, 1–4 attachments stay together in one gallery, matching the old
    X limit; newly supported posts with 5–20 attachments use one gallery per
    attachment. `TWITTER_MEDIA_GALLERY_LAYOUT=on` opts into grouping up to ten
    items per gallery at any count. The explicit `grouped` argument is used by
    the component-limit fallback and tests.
    """
    items = (items or [])[:MAX_TWEET_MEDIA]
    if grouped is None:
        grouped = (TWITTER_MEDIA_GALLERY_LAYOUT
                   or len(items) <= LEGACY_TWEET_MEDIA_LIMIT)
    if not grouped:
        return [{"type": 12, "items": [item]} for item in items]
    return [{"type": 12, "items": items[i:i + MEDIA_GALLERY_SIZE]}
            for i in range(0, len(items), MEDIA_GALLERY_SIZE)]


def _fit_media_notes(notes: list, budget: int) -> str:
    """Keep whole diagnostic notes that fit; never exceed Discord's text budget."""
    if budget <= 0:
        return ""
    notes = [str(note).strip() for note in notes or [] if str(note).strip()]
    joined = "\n".join(notes)
    if len(joined) <= budget:
        return joined
    omitted = "-# Additional media details omitted; open the original post."
    kept = []
    for note in notes:
        candidate = "\n".join(kept + [note])
        if len(candidate) + (1 + len(omitted) if len(kept) < len(notes) else 0) > budget:
            break
        kept.append(note)
    if not kept:
        return omitted if len(omitted) <= budget else ""
    result = "\n".join(kept)
    if len(kept) < len(notes) and len(result) + 1 + len(omitted) <= budget:
        result += "\n" + omitted
    return result


def _text_chars(component: dict) -> int:
    total = len(component.get("content") or "") if component.get("type") == 10 else 0
    return total + sum(_text_chars(child) for child in component.get("components", [])
                       if isinstance(child, dict))


def _pack_twitter_components(components: list, accent: int) -> list:
    """Use one container when the complete card fits; chunk only as overflow fallback."""
    total_components = 1 + sum(_twitter_component_count(component)
                               for component in components)
    total_text = sum(_text_chars(component) for component in components)
    if total_components <= 40 and total_text <= 4000:
        return [{"type": 17, "accent_color": accent, "components": components}]
    return [{"type": 17, "accent_color": accent,
             "components": components[i:i + 10]}
            for i in range(0, len(components), 10)]


def _twitter_component_count(component: dict) -> int:
    """Count all components recursively, including Container parents and buttons."""
    return 1 + sum(_twitter_component_count(child)
                   for child in component.get("components", [])
                   if isinstance(child, dict))


def _group_selected_galleries(components: list, gallery_ids: set) -> list:
    """Compact a chosen run of galleries to stay below Discord's 40-component cap."""
    selected = [c for c in components if id(c) in gallery_ids]
    if not selected:
        return components
    first_id = id(selected[0])
    items = [item for gallery in selected for item in gallery.get("items", [])]
    grouped = media_gallery_components(items, grouped=True)
    out = []
    for component in components:
        if id(component) == first_id:
            out.extend(grouped)
        elif id(component) not in gallery_ids:
            out.append(component)
    return out


def build_quote_components(quote: dict, q_gallery: list, q_notes: list) -> list:
    """
    Renders the quoted tweet like the better embed services do:
        >>> [Quote](url) from **Name** ([@user](x.com/user))
        <quoted text>
    followed by its own media gallery.
    """
    author = quote.get("author", {}) or {}
    q_name = (author.get("name") or "").strip() or (author.get("screen_name") or "Unknown")
    q_screen = author.get("screen_name") or ""
    q_url = quote.get("url") or (f"https://x.com/{q_screen}/status/{quote.get('id')}"
                                 if q_screen else "https://x.com")
    head = (f">>> [**Quote**]({q_url}) from **{q_name}** "
            f"([**@{q_screen}**](https://x.com/{q_screen}))" if q_screen
            else f">>> [**Quote**]({q_url}) from **{q_name}**")

    q_text = (quote.get("text") or "").strip()
    if q_text:
        budget = QUOTE_TEXT_BUDGET
        if len(q_text) > budget:
            q_text = q_text[:budget].rstrip() + " …"
        head = f"{head}\n\n{linkify_text(q_text)}"

    # ROUND 110: the quoted post's link/app card artwork sits beside its
    # text when the quote also has native media.
    q_thumb, q_gallery = split_card_thumbnail(q_gallery)
    components = [{"type": 14, "divider": True, "spacing": 2}]
    if q_thumb:
        components.append(thumbnail_section([{"type": 10, "content": head}], q_thumb))
    else:
        components.append({"type": 10, "content": head})
    if q_gallery:
        components.extend(media_gallery_components(q_gallery))
    q_note_text = _fit_media_notes(q_notes, 1200)
    if q_note_text:
        components.append({"type": 10, "content": q_note_text})
    return components


def parse_test_tweet_id(value: str) -> tuple:
    """round 12 (2026-09-17): TEST_TWEET_ID recovery helper.

    Accepts 'screen_name/tweet_id' or a full x.com/twitter.com status URL
    and returns (screen_name, tweet_id), or (None, None) when unparseable.
    """
    value = (value or "").strip()
    if not value:
        return None, None
    if "status/" in value:
        match = re.search(r"status/(\d+)", value)
        if not match:
            return None, None
        tweet_id = match.group(1)
        before = value.split("/status/", 1)[0].rstrip("/")
        account = before.rsplit("/", 1)[-1]
        return (account or None), tweet_id
    # bare screen_name/tweet_id form
    account, _, tweet_id = value.partition("/")
    account, tweet_id = account.strip(), tweet_id.strip()
    if account and re.fullmatch(r"\d+", tweet_id):
        return account, tweet_id
    return None, None


class _TestFeedEntry:
    """A feedparser-shaped entry for ONE specific tweet (test-tweet mode)."""

    def __init__(self, link):
        self.link = link

    def get(self, key, default=None):
        return default


def should_force_cached_test_tweet(*, enabled: bool, entry, account: str,
                                   tweet_id: str, target_account: str | None,
                                   target_id: str | None,
                                   cached_at_start: set[str]) -> bool:
    """Only force the explicitly injected manual-test entry, and only if cached.

    Normal RSS entries keep ordinary deduplication. Restricting the override to
    the synthetic test entry prevents a naturally discovered copy of the same
    tweet from being delivered twice in one run.
    """
    return bool(
        enabled and isinstance(entry, _TestFeedEntry)
        and target_account and target_id
        and account.casefold() == target_account.casefold()
        and str(tweet_id) == str(target_id)
        and f"{account}_{tweet_id}" in cached_at_start
    )


class _TestFeed:
    """A feedparser-shaped feed with a single (test) entry."""

    def __init__(self, entries):
        self.entries = entries


async def fetch_working_feed(session: aiohttp.ClientSession, account: str):
    # round 12 (2026-09-17): every attempt is logged. Before this, a dead
    # nitter fleet made the whole monitor a silent no-op (zero log lines —
    # the missed 2026-09-17 Wuthering_Waves/2100555373073797461 tweet).
    headers = {"User-Agent": "Mozilla/5.0"}
    for instance in RSS_INSTANCES:
        feed_url = f"{instance}/{account}/rss"
        req_headers = headers
        token_env = RSS_TOKEN_ENV.get(instance)
        token = os.getenv(token_env, "").strip() if token_env else ""
        if token:
            # Token-gated instance (bot check): send the RSS token as a
            # Bearer header, inside the User-Agent (round 14, 2026-09-18 —
            # the operator confirmed the token is accepted anywhere in the
            # UA) and as a ?token= query param. A wrong/missing token just
            # gets a challenge/403 answer, which is logged below and the
            # chain moves on.
            req_headers = {**headers,
                           "Authorization": f"Bearer {token}",
                           "User-Agent": f"Mozilla/5.0 {token}"}
            feed_url = f"{feed_url}?token={url_quote(token, safe='')}"
        try:
            async with session.get(feed_url, headers=req_headers,
                                   timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    content = await response.text()
                    feed = await asyncio.to_thread(feedparser.parse, content)
                    if feed.entries:
                        logging.info(f"[{account}] feed OK via {instance} — "
                                     f"{len(feed.entries)} entries.")
                        return feed
                    logging.info(f"[{account}] {instance}: HTTP 200 but 0 entries "
                                 f"(bot check / stale instance?) — trying next.")
                else:
                    logging.info(f"[{account}] {instance}: HTTP {response.status} — "
                                 f"trying next.")
        except Exception as e:
            logging.info(f"[{account}] {instance}: {type(e).__name__}: {e} — "
                         f"trying next.")
    logging.warning(f"[{account}] NO working nitter instance this run — "
                    f"account skipped (see TEST_TWEET_ID to rebuild one tweet).")
    return None


async def fetch_tweet_details(session: aiohttp.ClientSession, account: str, tweet_id: str,
                              lang_suffix: str = "") -> dict | None:
    """
    Fetches tweet data from FxTwitter's API using the PLAIN-ID path
    (/status/:id). The true author is read from the payload afterwards
    (which is what round-13 repost detection relies on), so a REPOST
    resolves to the ORIGINAL author, never the feed account.
    lang_suffix: '/en' etc.

    CORRECTED 2026-09-17: an earlier version of this comment claimed the
    screen-name path (/<name>/status/:id) returns 404 for reposts of other
    authors' tweets, X Articles and some newer tweets. Re-verified live on
    2026-09-17 — that is NO LONGER TRUE. FxTwitter resolves purely by tweet
    id and ignores the screen name in the path: api.fxtwitter.com/<anything>
    /status/2099456877558202445 returns HTTP 200 with the correct @zeroartwo
    payload, even for a screen name that does not exist. The plain-id path
    is kept because it is the shortest form and cannot drift out of sync
    with the payload's author — NOT because the other path 404s.

    ROUND 11: normally the round-11 fallback chain
    (twitter_proxy.fetch_tweet_details_any) is used instead; this legacy
    direct call is the path taken when twitter_proxy.py is missing.
    """
    url = f"{FXTWITTER_API_BASE}/status/{tweet_id}{lang_suffix}"
    headers = {"User-Agent": "NewsFlashBot/3.0"}
    try:
        async with session.get(url, headers=headers,
                               timeout=aiohttp.ClientTimeout(total=10)) as response:
            if response.status == 200:
                data = await response.json()
                return data.get("tweet") or data.get("status")
    except Exception as e:
        logging.error(f"Error fetching FxTwitter data ({lang_suffix or 'original'}) for {tweet_id}: {e}")
    return None


def build_reply_line(tweet: dict) -> str | None:
    """'↩️ Replying to @user' small line when the tweet is a reply."""
    replying_to = tweet.get("replying_to")
    if not replying_to:
        return None
    reply_status = tweet.get("replying_to_status")
    href = (f"https://x.com/{replying_to}/status/{reply_status}" if reply_status
            else f"https://x.com/{replying_to}")
    return f"-# ↩️ Replying to [@{replying_to}]({href})"


def _is_emoji_base(char: str) -> bool:
    """Recognize common Unicode emoji bases without a third-party emoji package."""
    codepoint = ord(char)
    return (
        0x1F000 <= codepoint <= 0x1FAFF
        or 0x2600 <= codepoint <= 0x27BF
        or 0x2300 <= codepoint <= 0x23FF
        or 0x2B00 <= codepoint <= 0x2BFF
        or codepoint in {0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139}
    )


def space_after_leading_emoji(label: str) -> str:
    """Separate a leading emoji grapheme from the poll option's title text."""
    if not isinstance(label, str) or not label:
        return label

    # Keycap emoji start with an ASCII digit / # / * rather than an emoji codepoint.
    end = 0
    if label[0] in "#*0123456789":
        end = 1
        if end < len(label) and label[end] == "\ufe0f":
            end += 1
        if end < len(label) and label[end] == "\u20e3":
            end += 1
        else:
            end = 0
    elif _is_emoji_base(label[0]):
        end = 1
        # A flag is a pair of regional-indicator symbols.
        if (0x1F1E6 <= ord(label[0]) <= 0x1F1FF and end < len(label)
                and 0x1F1E6 <= ord(label[end]) <= 0x1F1FF):
            end += 1

    if not end:
        return label

    # Keep variation selectors, skin-tone modifiers, tag flags and ZWJ-linked
    # emoji together; insert the space only after the complete leading cluster.
    while end < len(label):
        codepoint = ord(label[end])
        if (0xFE00 <= codepoint <= 0xFE0F
                or 0xE0100 <= codepoint <= 0xE01EF
                or 0x1F3FB <= codepoint <= 0x1F3FF
                or 0xE0020 <= codepoint <= 0xE007F
                or codepoint == 0x20E3):
            end += 1
        elif label[end] == "\u200d" and end + 1 < len(label) \
                and _is_emoji_base(label[end + 1]):
            end += 2
        else:
            break

    if end < len(label) and not label[end].isspace():
        return label[:end] + " " + label[end:]
    return label


def poll_choice_image_url(choice: dict) -> str | None:
    """Return a choice's already-supplied image URL, if present."""
    image = (choice.get("image_url") or choice.get("imageUrl")
             or choice.get("thumbnail_url") or choice.get("image"))
    if isinstance(image, dict):
        image = image.get("url") or image.get("src")
    media = choice.get("media")
    if not image and isinstance(media, dict):
        image = media.get("url") or media.get("thumbnail_url")
    return image if isinstance(image, str) and image.startswith(("https://", "http://")) else None


def poll_display_data(poll: dict | None, *, max_choices: int = 10) -> tuple[str | None, list]:
    """Return poll text and image gallery items using only URLs in tweet data.

    No poll-specific request is made. FxTwitter's documented poll schema has
    labels/counts/percentages and poll totals/timing; image URLs are included
    only when a provider actually supplies them on a choice.
    """
    if not isinstance(poll, dict):
        return None, []
    choices = poll.get("choices") or poll.get("options") or []
    if not isinstance(choices, list) or not choices:
        return None, []

    lines = []
    image_items = []
    total_votes = poll.get("total_votes")
    try:
        total_votes = int(total_votes) if total_votes is not None else None
    except (TypeError, ValueError):
        total_votes = None

    for choice in choices[:max_choices]:
        if not isinstance(choice, dict):
            continue
        label = str(choice.get("label") or choice.get("name") or choice.get("text") or "").strip()
        label = space_after_leading_emoji(label)
        if not label:
            continue
        percentage = choice.get("percentage")
        try:
            percentage = float(percentage) if percentage is not None else None
        except (TypeError, ValueError):
            percentage = None
        count = choice.get("count", choice.get("votes"))
        if percentage is None and total_votes and count is not None:
            try:
                percentage = 100 * int(count) / total_votes
            except (TypeError, ValueError):
                percentage = None
        if percentage is not None:
            pct = f"{percentage:.1f}".rstrip("0").rstrip(".")
            lines.append(f"{pct}% — {label}")
        elif count is not None:
            lines.append(f"{count} votes — {label}")
        else:
            lines.append(f"• {label}")

        image = poll_choice_image_url(choice)
        if image:
            image_items.append({"media": {"url": image}})

    if not lines:
        return None, []
    footer = []
    if total_votes is not None:
        footer.append(f"📜 {total_votes:,} votes")
    time_left = poll.get("time_left_en") or poll.get("time_left")
    if isinstance(time_left, str) and time_left.strip():
        footer.append(time_left.strip())
    elif poll.get("ends_at"):
        footer.append(f"Ends {poll['ends_at']}")
    if footer:
        lines.extend(("", "-# " + " · ".join(footer)))
    return "\n".join(lines), image_items


def format_account_summary(account_stats: dict) -> str:
    """Compact, deterministic per-account counts for the run summary log."""
    return ",".join(
        f"{account}:new={counts.get('new', 0)}/cached={counts.get('cached', 0)}"
        f"/delivered={counts.get('delivered', 0)}"
        for account, counts in sorted(account_stats.items())
    )


async def enrich_poll_with_syndication_images(session, tweet_id: str, tweet: dict,
                                             label: str = "") -> dict:
    """Use one poll-only syndication call to fill missing choice thumbnails."""
    poll = tweet.get("poll") if isinstance(tweet, dict) else None
    choices = (poll.get("choices") or poll.get("options") or []) if isinstance(poll, dict) else []
    if (not choices or not isinstance(choices, list) or twitter_proxy is None
            or not hasattr(twitter_proxy, "fetch_syndication_poll_images")):
        return tweet

    labeled = [choice for choice in choices if isinstance(choice, dict)
               and str(choice.get("label") or choice.get("name") or choice.get("text") or "").strip()]
    if not labeled:
        return tweet
    _, existing_images = poll_display_data(poll)
    if len(existing_images) >= len(labeled):
        return tweet

    # The X poll card is not represented in ordinary media arrays. Do one
    # lookup only when a real poll lacks its per-choice image URLs. Syndication
    # returns URLs in card bindings; we never download/probe those assets here.
    image_urls = await twitter_proxy.fetch_syndication_poll_images(
        session, tweet_id, choice_count=len(choices), label=label)
    if not image_urls or not any(image_urls):
        return tweet

    updated_choices = []
    for index, choice in enumerate(choices):
        if not isinstance(choice, dict):
            updated_choices.append(choice)
            continue
        current = poll_choice_image_url(choice)
        candidate = image_urls[index] if index < len(image_urls) else None
        if not current and candidate:
            choice = dict(choice, image_url=candidate)
        updated_choices.append(choice)
    updated_poll = dict(poll, choices=updated_choices)
    updated_tweet = dict(tweet)
    updated_tweet["poll"] = updated_poll
    found = sum(1 for choice in updated_choices
                if isinstance(choice, dict) and poll_choice_image_url(choice))
    logging.info(f"[{label or tweet_id}] syndication poll card supplied {found}/"
                 f"{len(labeled)} choice image URL(s).")
    return updated_tweet


def build_nested_action_row(read_post_url: str) -> dict:
    """Creates the button components list to be placed INSIDE the container."""
    read_button = {
        "type": 2, "style": 5, "label": READ_POST_LABEL,
        "url": read_post_url, "emoji": READ_POST_EMOJI,
    }
    buttons = [read_button]
    for btn in STATIC_BUTTONS:
        b = {"type": 2, "style": 5, "label": btn["label"], "url": btn["url"]}
        if btn.get("emoji"):
            b["emoji"] = btn["emoji"]
        buttons.append(b)
    return {"type": 1, "components": buttons[:5]}


def build_v3_payload(account: str, tweet: dict, read_post_url: str,
                     display_text: str | None = None, posted_ts: int | None = None,
                     gallery_items: list | None = None, media_notes: list | None = None,
                     quote_components: list | None = None, reply_line: str | None = None,
                     lead_gallery_items: list | None = None,
                     repost_account: str | None = None) -> dict:
    """Constructs the V3 layout with buttons nested inside the type 17 container."""
    author = tweet.get("author", {}) or {}
    author_name = (author.get("name") or "").strip() or account
    screen_name = author.get("screen_name") or account

    # chunk FIRST, then linkify each chunk (so markdown links never straddle
    # a component boundary). Empty text -> zero text components (no 400s).
    text_source = display_text if display_text is not None else tweet.get("text", "")
    chunks = [linkify_text(c) for c in chunk_text(text_source)]

    if gallery_items is None:
        gallery_items, media_notes = [], []
        media = tweet.get("media", {}) or {}
        for v in media.get("videos", []) or []:
            if v.get("url"):
                gallery_items.append({"media": {"url": v["url"]}})
        for p in media.get("photos", []) or []:
            if p.get("url"):
                gallery_items.append({"media": {"url": p["url"]}})

    replies = tweet.get("replies", 0)
    retweets = tweet.get("retweets", 0)
    likes = tweet.get("likes", 0)
    views = tweet.get("views", "N/A")

    if repost_account:
        # round 13 (2026-09-17): repost — attribute the account that reposted
        # it (screen name as the label, per 2026-09-17), and keep the true
        # author visible on the line below.
        inner_components = [
            {"type": 10,
             "content": (f"### [{repost_account} reposted]"
                         f"(https://x.com/{repost_account})")},
            {"type": 10,
             "content": (f"-# 📌 Original: [{author_name} "
                         f"(@{screen_name})](https://x.com/{screen_name})")},
        ]
    else:
        inner_components = [
            {"type": 10, "content": f"### [{author_name}](https://x.com/{screen_name}) just tweeted:"},
        ]
    if reply_line:
        inner_components.append({"type": 10, "content": reply_line})
    # ROUND 110: link/app card artwork served next to native media becomes the
    # thumbnail of a Section holding the header line(s) and the opening text
    # (≤3 text displays); the gallery keeps the tweet's own media only.
    thumb_item, gallery_items = split_card_thumbnail(gallery_items)
    if thumb_item and not lead_gallery_items:
        section_texts = inner_components[:3]
        if len(section_texts) < 3 and chunks:
            section_texts = section_texts + [{"type": 10, "content": chunks[0]}]
            chunks = chunks[1:]
        inner_components = inner_components[len(section_texts):]
        inner_components.insert(0, thumbnail_section(section_texts, thumb_item))
    elif thumb_item:
        # an article card already leads with its cover; keep the card tile
        gallery_items = [thumb_item] + list(gallery_items)
    gallery_items = gallery_items[:MAX_TWEET_MEDIA]
    if lead_gallery_items:  # ROUND 10: article cover, shown right under the header
        inner_components.extend(media_gallery_components(lead_gallery_items))
    for chunk in chunks:
        inner_components.append({"type": 10, "content": chunk})
    poll_text, poll_images = poll_display_data(tweet.get("poll"))
    if poll_text:
        inner_components.append({"type": 10, "content": poll_text})
    # Poll-option artwork is kept distinct from ordinary tweet card artwork:
    # appending after split_card_thumbnail prevents poll images being mistaken
    # for a single link-card thumbnail. Regular media order remains untouched.
    if poll_images:
        gallery_items = list(gallery_items) + poll_images
    main_gallery_ids = set()
    if gallery_items:
        inner_components.append({"type": 14, "divider": True, "spacing": 1})
        main_galleries = media_gallery_components(gallery_items)
        main_gallery_ids = {id(c) for c in main_galleries}
        inner_components.extend(main_galleries)
    media_notes_component = None
    if media_notes:
        media_notes_component = {"type": 10, "content": ""}
        inner_components.append(media_notes_component)
    quote_gallery_ids = set()
    if quote_components:
        quote_gallery_ids = {id(c) for c in quote_components if c.get("type") == 12}
        inner_components.extend(quote_components)

    if not chunks and not gallery_items and not quote_components:
        inner_components.append({
            "type": 10,
            "content": "-# 📄 This opens a long-form page on X — tap *Read Post* to view it.",
        })

    ts_suffix = f"   •   🕐 <t:{posted_ts}:f>" if posted_ts else ""
    inner_components.append({
        "type": 10,
        "content": f"-# 💬 {replies} 🔁 {retweets} ❤️ {likes} 👁️ {views}{ts_suffix}",
    })

    # --- NESTED BUTTONS START HERE ---
    inner_components.append({"type": 14, "divider": True, "spacing": 1})
    inner_components.append(build_nested_action_row(read_post_url))
    inner_components.append({"type": 10, "content": SUPPORT_FOOTER})

    if media_notes_component:
        notes_budget = 4000 - sum(_text_chars(c) for c in inner_components
                                  if c is not media_notes_component)
        media_notes_component["content"] = _fit_media_notes(media_notes, notes_budget)
        if not media_notes_component["content"]:
            inner_components.remove(media_notes_component)

    accent = accent_from_color(tweet.get("color"))
    containers = _pack_twitter_components(inner_components, accent)
    total_components = sum(_twitter_component_count(c) for c in containers)
    if total_components > 40 and quote_gallery_ids:
        inner_components = _group_selected_galleries(inner_components, quote_gallery_ids)
        containers = _pack_twitter_components(inner_components, accent)
        total_components = sum(_twitter_component_count(c) for c in containers)
    if total_components > 40 and main_gallery_ids:
        # Keep every attachment and prioritize validity. In the rare case of a
        # maxed-out post plus a maxed-out quoted post, grouping the main media
        # is the final fallback after quote galleries have already been compacted.
        inner_components = _group_selected_galleries(inner_components, main_gallery_ids)
        containers = _pack_twitter_components(inner_components, accent)
    return {"flags": IS_COMPONENTS_V2, "components": containers}


async def main():
    if not ACCOUNTS:
        return
    reset_media_heal_run_stats()
    posted_urls = load_posted_urls()
    is_first_run = len(posted_urls) == 0
    now = time.time()
    # Round 34: remember the pre-run cache so the save can be verified
    # (a just-posted key missing from the saved file = it WILL re-post).
    posted_urls_at_start = set(posted_urls)
    # Round 95c: per-run counters for the machine-readable summary line at the
    # end. Counting only — no control flow depends on them.
    dedup_skipped = 0
    new_candidates = 0
    forced_test_reposts = 0
    account_stats: dict[str, dict[str, int]] = {}
    # Round 132: every key a feed still lists this run gets its seen-stamp
    # refreshed, so retention cannot evict an id the fleet keeps re-serving
    # (see the CACHE_FILE note). Collected up front so an account whose
    # webhook is missing still refreshes its own keys.
    seen_this_run: set = set()

    def _collect_seen(account: str, feed) -> None:
        for entry in (feed.entries if feed and feed.entries else []):
            match = re.search(r"/status/(\d+)", getattr(entry, "link", "") or "")
            if match:
                seen_this_run.add(f"{account}_{match.group(1)}")

    # Round 34: saturation warning — the pre-round-34 cap failure was silent
    # (lexicographic eviction logged nothing). Warn when an account is within
    # 10 keys of its per-account quota or the total is within 10% of the
    # backstop, so the next eviction burst is visible in the log.
    _acc_counts = _count_by_group(posted_urls)
    _hot = {a: n for a, n in _acc_counts.items() if n >= MAX_CACHE_SIZE_PER_ACCOUNT - 10}
    if _hot or len(posted_urls) >= MAX_CACHE_SIZE_TOTAL * 9 // 10:
        logging.warning(f"dedup cache near cap: {len(posted_urls)} key(s) "
                        f"(per-account quota {MAX_CACHE_SIZE_PER_ACCOUNT}, "
                        f"backstop {MAX_CACHE_SIZE_TOTAL})"
                        + ("; hot: " + ", ".join(f"{a}={n}" for a, n in sorted(_hot.items()))
                           if _hot else ""))

    # Round 47: messages whose media Discord left unresolved; healed with an
    # identical re-edit after the posting loop (see heal_unresolved_media).
    heal_queue: list = []

    async with aiohttp.ClientSession() as session:
        feeds_tasks = [fetch_working_feed(session, acc) for acc in ACCOUNTS]
        feeds = await asyncio.gather(*feeds_tasks)

        feed_pairs = list(zip(ACCOUNTS, feeds))

        # round 12 (2026-09-17): TEST_TWEET_ID — rebuild ONE specific tweet
        # WITHOUT the nitter feed (the nitter fleet was down/stale on
        # 2026-09-17 and the monitor silently no-oped — see
        # Wuthering_Waves/2100555373073797461). Format: screen_name/tweet_id
        # (a full x.com status URL also works). It flows through the SAME
        # pipeline below (data fallback chain, media, card, webhook) and the
        # SAME cache. By default, already-posted IDs are skipped; the explicit
        # FORCE_TEST_TWEET manual input can opt to repost only this injected
        # test entry, while leaving its cache key recorded.
        test_tweet_id = os.getenv("TEST_TWEET_ID", "").strip()
        force_test_tweet = os.getenv("FORCE_TEST_TWEET", "").strip().lower() \
            in {"1", "true", "yes", "on"}
        t_account, t_id = None, None
        if test_tweet_id:
            t_account, t_id = parse_test_tweet_id(test_tweet_id)
            if not t_account or not t_id:
                logging.error(f"TEST_TWEET_ID malformed ({test_tweet_id!r}) — "
                              f"expected screen_name/tweet_id or a full status "
                              f"URL — ignored.")
            else:
                # Use configured casing for exact posted-cache keys when the
                # manually typed screen name differs only by letter case.
                t_account = next((configured for configured in ACCOUNTS
                                  if configured.casefold() == t_account.casefold()),
                                 t_account)
                feed_pairs.append((t_account, _TestFeed([_TestFeedEntry(
                    f"https://x.com/{t_account}/status/{t_id}")])))
                logging.info(f"TEST TWEET: {t_account}/{t_id} — nitter feed "
                             f"bypassed for this one tweet.")
                if force_test_tweet:
                    logging.info("FORCE_TEST_TWEET is enabled for this one "
                                 "manual test target only; any existing cache "
                                 "entry will be retained.")
        elif force_test_tweet:
            logging.warning("FORCE_TEST_TWEET ignored because TEST_TWEET_ID "
                            "is empty.")

        if not any(feed and feed.entries for _, feed in feed_pairs):
            logging.error("ALL FEEDS FAILED this run — no nitter instance "
                          "answered for ANY account (per-instance lines "
                          "above). Nothing to check — use TEST_TWEET_ID to "
                          "rebuild a specific tweet.")

        for account, feed in feed_pairs:
            if not feed or not feed.entries:
                logging.info(f"[{account}] skipping — no feed / 0 entries.")
                continue
            _collect_seen(account, feed)
            webhook_url = get_webhook_for_account(account)
            if not webhook_url:
                logging.warning(f"[{account}] skipping — no webhook configured "
                                f"(set WEBHOOK_{re.sub(r'[^A-Za-z0-9]', '_', account).upper()}"
                                f" or DISCORD_WEBHOOK_URL).")
                continue
            entries = [feed.entries[0]] if is_first_run else feed.entries
            for entry in entries:
                match = re.search(r"/status/(\d+)", getattr(entry, "link", ""))
                if not match:
                    continue
                tweet_id = match.group(1)
                unique_key = f"{account}_{tweet_id}"
                account_counts = account_stats.setdefault(
                    account, {"new": 0, "cached": 0, "delivered": 0})
                force_cached_test = should_force_cached_test_tweet(
                    enabled=force_test_tweet, entry=entry, account=account,
                    tweet_id=tweet_id, target_account=t_account, target_id=t_id,
                    cached_at_start=posted_urls_at_start)
                if unique_key in posted_urls:
                    if force_cached_test:
                        logging.info(f"[{unique_key}] FORCE_TEST_TWEET: reposting "
                                     "the explicitly selected manual test despite "
                                     "the cache; the cache entry is retained.")
                    else:
                        dedup_skipped += 1
                        account_counts["cached"] += 1
                        if (test_tweet_id and t_account and t_id
                                and account.lower() == t_account.lower()
                                and tweet_id == t_id):
                            logging.info(f"[{unique_key}] TEST_TWEET_ID is already in the "
                                         f"posted cache — skipping by design.")
                            if force_test_tweet:
                                logging.info(f"[{unique_key}] cached natural-feed copy "
                                             "remains deduplicated; only the injected "
                                             "manual test entry may force a repost.")
                        continue

                published_parsed = entry.get("published_parsed")
                # RSS dates are GMT; timegm reads the struct_time as UTC.
                # (time.mktime would read it as the runner's LOCAL time — a
                # silent whole-hour skew on a non-UTC host, and the value is a
                # timestamp fallback for the card and the media-heal clock.)
                rss_ts = calendar.timegm(published_parsed) if published_parsed else now

                # An uncached entry is eligible regardless of age. This is a
                # counting-only metric; provider failures still count as a
                # candidate considered by this run.
                if not force_cached_test:
                    new_candidates += 1
                    account_counts["new"] += 1

                # ROUND 11: 4-step tweet-data fallback chain — every result
                # is normalized to the FxTwitter shape, so the card pipeline
                # below is unchanged no matter which service answered
                # (winner is logged: source=...).
                if twitter_proxy is not None:
                    tweet_data, tweet_source = await twitter_proxy.fetch_tweet_details_any(
                        session, account, tweet_id, label=unique_key)
                else:
                    # legacy direct FxTwitter call (module file missing)
                    tweet_data = await fetch_tweet_details(session, account, tweet_id)
                    tweet_source = "fxtwitter"
                if not tweet_data:
                    continue

                # --- canonical author/read-post URL from the payload ---
                author_data = tweet_data.get("author", {}) or {}
                author_screen = author_data.get("screen_name") or account
                read_post_url = f"https://fxtwitter.com/{author_screen}/status/{tweet_id}"

                # round 13 (2026-09-17): repost detection. A nitter feed for
                # an account contains only that account's own tweets and its
                # reposts — so when the TRUE author from the payload differs
                # from the feed account, this entry is a REPOST by the feed
                # account. (FxEmbed's payload does carry a `reposted_by` field,
                # but it is only populated when the RETWEET's own status id is
                # queried — the nitter RSS links point at the ORIGINAL
                # author's status, so the feed itself is the signal.)
                repost_account = (account
                                  if author_screen.lower() != account.lower()
                                  else None)
                status_page_url = f"https://x.com/{author_screen}/status/{tweet_id}"
                display_text = None

                # --- X ARTICLE detection (round 10) ---
                # The full article arrives as clean JSON in tweet.article;
                # tweet.text is empty for article tweets.
                article_data = (tweet_data.get("article")
                                if isinstance(tweet_data.get("article"), dict) else None)
                is_article = bool(article_data and (article_data.get("content") or {}).get("blocks"))

                # --- auto-translation for non-English tweets ---
                # (articles: FxTwitter doesn't translate article bodies -> skip /en)
                lang = (tweet_data.get("lang") or "").lower()
                # ROUND 11: /en is a FxTwitter feature — attempted only when
                # the data really came from FxTwitter (backup services in the
                # chain don't offer the /en endpoint).
                if lang and lang != "en" and not is_article and tweet_source == "fxtwitter":
                    translated_data = await fetch_tweet_details(session, account, tweet_id,
                                                                lang_suffix="/en")
                    if translated_data and translated_data.get("translation"):
                        translation = translated_data["translation"]
                        translated_text = translation.get("text", tweet_data.get("text", ""))
                        original_text = tweet_data.get("text", "")
                        # round 28 (2026-09-18): X's per-tweet `lang` is an
                        # automatic GUESS and it misfires (live case
                        # 2100794014630846965: "Maintenance 🩸" + hashtags
                        # from an ESP/ENG artist tagged lang=fr). When /en
                        # returns a translation IDENTICAL to the original,
                        # post as-is instead of a bogus "Translated from X"
                        # block. Real translations always differ -> unchanged.
                        if translation_is_identical(original_text, translated_text):
                            logging.info(f"[{unique_key}] /en translation is identical to the original — X language mis-detection (lang={lang}), posting as-is.")
                        else:
                            lang_name = LANGUAGE_NAMES.get(lang, lang.upper())
                            display_text = (
                                f"🌐 Translated from {lang_name}\n\n"
                                f"{translated_text}\n\n"
                                f"**Original text**\n{original_text}"
                            )
                            tweet_data = translated_data
                            read_post_url += "/en"
                # ------------------------------------------------

                # Poll choice images live in X's card bindings, outside normal
                # tweet.media. Fill them from one public syndication response
                # only when a poll is present and its choices lack image URLs.
                tweet_data = await enrich_poll_with_syndication_images(
                    session, tweet_id, tweet_data, label=unique_key)

                # --- media gallery (videos probed/ported/GIF'd) ---
                lead_gallery = None
                if is_article:
                    # ROUND 10: full article — cover + **title** + body text,
                    # in-article media gets the same GIF/video handling.
                    title = (article_data.get("title") or "").strip()
                    article_text = article_body_text(article_data)
                    if not article_text:
                        article_text = (article_data.get("preview_text") or "").strip()
                    display_text = (f"**{title}**\n\n{article_text}"
                                    if title and article_text else (title or article_text))
                    cover = article_cover_item(article_data)
                    lead_gallery = [cover] if cover else None
                    a_items, a_notes = await article_media_items(session, article_data)
                    overflow = len(a_items) - 10
                    if overflow > 0:
                        a_items = a_items[:10]
                        a_notes = list(a_notes) + [
                            f"-# 📄 …and {overflow} more image(s) inside the article — tap *Read Post*."
                        ]
                    gallery_items = a_items
                    media_notes = a_notes
                else:
                    gallery_items, media_notes = await collect_media(session, tweet_data)

                # --- quoted tweet ---
                quote_components = None
                quote_data = tweet_data.get("quote")
                if isinstance(quote_data, dict) and quote_data.get("id"):
                    q_gallery, q_notes = await collect_media(session, quote_data)
                    quote_components = build_quote_components(quote_data, q_gallery, q_notes)

                # --- card image fallback (link cards) — articles already get
                #     their cover from the article JSON, so skip the OG fetch ---
                plain_text = (display_text if display_text is not None
                              else (tweet_data.get("text") or "")).strip()
                if not is_article and not gallery_items and not quote_components:
                    card_image = None
                    if not plain_text or first_external_link(plain_text):
                        card_image = await fetch_og_image(session, status_page_url)
                        if not card_image:
                            link = first_external_link(plain_text)
                            if link:
                                card_image = await fetch_og_image(session, link)
                    if card_image:
                        gallery_items.append({"media": {"url": card_image}})
                        media_notes = list(media_notes) + ["-# 🖼 Card image (from the post's page)"]

                reply_line = build_reply_line(tweet_data)
                posted_ts = resolve_tweet_ts(tweet_data, rss_ts)
                payload = build_v3_payload(account, tweet_data, read_post_url,
                                           display_text=display_text, posted_ts=posted_ts,
                                           gallery_items=gallery_items, media_notes=media_notes,
                                           quote_components=quote_components, reply_line=reply_line,
                                           lead_gallery_items=lead_gallery,
                                           repost_account=repost_account)
                # Round 47: `wait=true` makes Discord return the CREATED
                # message instead of 204. It costs no extra request and no
                # measurable time (the webhook already round-trips), and it
                # is the only way to see whether Discord's media proxy
                # actually resolved the video — see unresolved_media_items.
                target_url = f"{webhook_url}?with_components=true&wait=true"
                async with session.post(target_url, json=payload,
                                        timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status in (200, 204):
                        posted_urls.add(unique_key)
                        account_counts["delivered"] += 1
                        if force_cached_test:
                            forced_test_reposts += 1
                        logging.info(f"V3 Posted: {unique_key} (lang={lang or 'en'}{' | article' if is_article else ''} | source={tweet_source})")
                        created = None
                        if resp.status == 200:
                            try:
                                created = await resp.json()
                            except Exception:
                                created = None
                        unresolved = heal_eligible_items(created)
                        # Round 56: only heal-eligible media (videos by
                        # default) queue an edit — cold image tiles render
                        # fine on their own and are left untouched.
                        if unresolved and created and created.get("id"):
                            heal_queue.append((webhook_url, created["id"],
                                               payload, unique_key))
                            logging.info(f"MEDIA-HEAL queued for {unique_key}: "
                                         f"Discord returned {len(unresolved)} "
                                         f"heal-eligible media item(s) with no "
                                         f"dimensions/content-type (cold media "
                                         f"proxy; scope={MEDIA_HEAL_SCOPE}); "
                                         f"first={unresolved[:3]}")
                        await asyncio.sleep(1.5)
                    else:
                        body = await resp.text()
                        logging.error(f"Discord error {resp.status} for {unique_key}: {body}")

        # Round 47: self-heal AFTER every post of this run — never before.
        heal_leftovers = await heal_unresolved_media(session, heal_queue)
        # Round 100: messages still unresolved are carried to the next runs
        # (and messages carried from earlier runs get their one edit now).
        carried = load_media_heal_pending()
        if carried or heal_leftovers:
            carried = await carry_over_media_heal(session, carried, heal_leftovers)
        save_media_heal_pending(carried)

    new_keys = posted_urls - posted_urls_at_start
    saved = save_posted_urls(posted_urls, frozenset(new_keys),
                             touch=frozenset(seen_this_run))
    save_failed = bool(posted_urls) and not saved
    evicted = 0 if save_failed else max(0, len(posted_urls) - len(saved))
    # Round 132: two separate guarantees, both loud. (a) A key posted this run
    # must be on disk — otherwise the NEXT run re-posts it. (b) A key the fleet
    # still lists must survive the trim — otherwise it is re-posted the moment
    # the instance re-serves that archive window (the 2026-12-25 loop).
    missing = new_keys - saved
    if missing:
        logging.error(f"DEDUP GUARD: {len(missing)} key(s) posted this run are "
                      f"MISSING from the saved dedup cache — they WILL be "
                      f"re-posted next run: {sorted(missing)[:10]}")
    re_listed_dropped = (seen_this_run & posted_urls) - saved
    if re_listed_dropped:
        logging.error(f"DEDUP GUARD: {len(re_listed_dropped)} key(s) still listed "
                      f"by this run's feeds are MISSING from the saved dedup cache "
                      f"— they WILL be re-posted when a feed serves them again: "
                      f"{sorted(re_listed_dropped)[:10]}")
    # Machine-readable healing outcome counters for the workflow summary.
    # Counts describe API metadata observations/requests, not actual playback.
    _heal_stats = " ".join(f"{key}={MEDIA_HEAL_RUN_STATS[key]}"
                            for key in _MEDIA_HEAL_STAT_KEYS)
    logging.info("MEDIA-HEAL SUMMARY: "
                 f"enabled={int(MEDIA_HEAL)} scope={MEDIA_HEAL_SCOPE} "
                 f"delay_s={MEDIA_HEAL_DELAY_SECONDS} attempts={MEDIA_HEAL_ATTEMPTS} "
                 f"carry_hours={MEDIA_HEAL_CARRY_HOURS} {_heal_stats}")
    # Round 119: ONE machine-readable cache/delivery state line. Workflow logs
    # are not readable by later agents; the step summary greps this line, so
    # dedup state survives without the raw log (there is no age-based skip).
    logging.info(f"V3 SUMMARY: posted={len(new_keys)} "
                 f"forced_test_reposts={forced_test_reposts} "
                 f"dedup_skipped={dedup_skipped} "
                 f"new_candidates={new_candidates} "
                 f"accounts={format_account_summary(account_stats)} "
                 f"cache_missing={len(missing)} "
                 f"cache_relisted_dropped={len(re_listed_dropped)} "
                 f"cache_evicted={evicted} "
                 f"cache_seen={len(seen_this_run)} "
                 f"cache_keys={len(posted_urls)} cache_saved={len(saved)}")
    logging.info("Twitter V3 Monitor execution finished.")


if __name__ == "__main__":
    asyncio.run(main())
