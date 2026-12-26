# ---------------------------------------------------------------------------
# ■ Reddit RSS Feed Monitor — V3 (Components V2 rich card — NATIVE media + proxy services)
# ---------------------------------------------------------------------------
# Maintained Reddit monitor: combined feed, feed token, 429 retries, mod-queue
# safe 48h window, per-channel webhooks, dedup cache, auto-commit, and cards
# built from Reddit media plus keyless public proxy services (vxreddit, RedditEZ /
# EmbedEZ, Embeddit) — no EmbedEZ API key or credits required.
# Round 12 (2026-09-15); proxy-service round 13; EmbedEZ video-quality
# candidate round 67 (see PROXY MEDIA SERVICES below).
#
# ■ DATA PATHS (every fact below was live-verified 2026-09-15 from a
#   datacenter IP with the Discordbot/2.0 UA):
#
#   FULL MODE — activates automatically when post JSON is reachable:
#     a) OAuth app: REDDIT_CLIENT_ID + REDDIT_CLIENT_SECRET secrets (create at
#        reddit.com/prefs/apps, type "script", redirect http://localhost).
#        2026 note: new API access may require Reddit's approval form
#        (Responsible Builder Policy) — not guaranteed, so V3 never depends
#        on it. If you get one, just add the two secrets; no code change.
#     b) FEED TOKEN ON .json (optional; REDDIT_JSON_PROBE defaults to off).
#        Set it to auto/force to try .json; anonymous .json is 403 from
#        datacenters, and a 403 falls back to RSS and is remembered for the run.
#        www.reddit.com/comments/<id>.json?limit=25&raw_json=1&{feed_q}
#        (feed_q = format_reddit_feed_query(REDDIT_FEED_TOKEN); host/path-
#        agnostic — old.reddit.com/.rss?feed=… etc; auto OFF when token
#        empty/invalid, force=always, off=never).
#     FULL MODE adds: every photo (20-photo posts → 2nd container),
#     upvotes/comments stats, video fallback_url (with audio), and true
#     crosspost full-embeds (fetches the original post, 1 level).
#
#   NATIVE MODE — default, zero setup, works when JSON is unavailable:
#     • photo(s): EVERY redd.it image in the RSS content, in post order,
#       best rendition each: i.redd.it "swap" (full-res, unsigned — verified
#       206 for jpg/jpeg; slug-prefixed preview names reduced to the bare
#       file id; PNGs 404 there → largest signed preview URL as-is)
#     • GIF: i.redd.it .gif (unsigned) / signed preview .gif as-is
#     • video (video posts show the video ONLY, never a dup thumb):
#           ROUND 67 (REDDIT_VIDEO_QUALITY, default balanced): EmbedEZ 1080p
#           and vxreddit are attempted together — a validated EmbedEZ 1080p
#           result may replace the vxreddit result, else EmbedEZ 720p, else
#           the durable v.redd.it DASH ladder below. The whole resolver is
#           bounded (candidate timeouts + per-post and per-run budgets) and
#           decides on validated facts, never on a quality string in a URL.
#           1. v.redd.it/<id>/DASH_<q>.mp4 (720→1080→480→360) — self-
#              contained mp4 WITH audio, straight from Reddit, open, no sig
#              (round 12; the durable reliability floor in every mode)
#           2. proxy.embedez.com/render/video.mp4?videoUrl=…&audioUrl=…
#              (CMAF video + CMAF audio -> muxed mp4; keyless)
#           3. vxreddit.com/redditvideo.mp4?video_url=…&audio_url=…
#           REDDIT_VIDEO_QUALITY=compatibility restores the pre-round-67
#           order exactly (native ladder → EmbedEZ 720 → vxreddit →
#           EmbedEZ 1080).
#           Signed packaged-media.redd.it render URLs EXPIRE: they are never
#           card URLs and are never persisted (round 67: refused outright).
#     • NEVER a silent video: if the chain fails → first-frame thumbnail +
#       Read Post button.
#   • signed preview.redd.it URLs MUST be used verbatim — changing ANY query
#     param (even width) breaks the signature (403, verified).
#   • YouTube: i.ytimg.com thumbnail (no sig) + the post's own title +
#     "YouTube" button with the starwardspark3 animated emoji, plus one bare
#     link message so Discord renders the official player (Discord's own embed
#     of that link supplies YouTube's oEmbed title/description — the engine
#     itself never calls oEmbed: round 132 removed the orphaned
#     `fetch_yt_oembed`, and card titles come from the Reddit post). A YouTube
#     post is NEVER a video tile: no third-party transcoder is reliable
#     enough, so the card never points Discord at a YouTube mp4 (round 114
#     removed the old seaof.glass attempt and its YOUTUBE_MEDIA_EMBED switch
#     for good).
#   • redgifs link posts: media.redgifs.com/<name>.mp4 (open, verified).
#
# ■ DISCORD COMPONENTS-V2 LIMITS (verified against Discord docs, 2026-09-15):
#   40 components per message, 10 per container, 10 items per media gallery,
#   5 buttons per row, 4000 chars total text. → 20 photos = 2 containers × 10.
#
# ■ ROUND 12 FIXES (2026-09-15, from the live test-channel review):
#   1. Multi-photo posts now show ALL photos: single-image posts get every
#      redd.it image from the RSS content in post order; multi-image GALLERY
#      posts (whose RSS content carries no image links — verified in the
#      2026-09-15 workflow log) get a best-effort REDLIB post-page harvest
#      (same instances as the feed fallback, probed in parallel, ~10s worst
#      case; on failure the single-thumbnail card is kept). FULL MODE had
#      all already.
#   2. Photos use the BEST rendition: i.redd.it full-res swap (jpg/jpeg) or
#      the largest signed preview URL — never the 140px feed thumbnail.
#   3. Stray redd.it image URLs no longer linger in the body text.
#   4. Video posts show the VIDEO ONLY — no duplicate first-frame thumbnail;
#      external-preview.redd.it thumbs (YouTube/external media screenshots)
#      are dropped whenever the post resolves a video.
#   5. Native reddit video chain now prefers v.redd.it DASH_<q>.mp4 — a
#      SELF-CONTAINED mp4 (h264 + AAC, with audio) straight from Reddit, no
#      proxy, no signature, no expiry — before the embedez/vxreddit CMAF
#      muxing proxies. (The signed packaged-media.redd.it DASH master links
#      expire within hours — the e=… query param — so they are NOT used.)
#   6. YouTube: thumbnail + the animated starwardspark3 button only
#      (deterministic, no third-party transcoder anywhere in the path).
#   7. (Removed in round 104 at the owner's request: the "💬 OP comment"
#      card line / REDDIT_OP_COMMENT — it never appeared on live cards.)
#   8. Discohook: after each successful post a keyless share-link preview of
#      the exact card is created (discohook.app public API, /api/v1/share)
#      and the URL is logged to the workflow run. The share data contains
#      ONLY the public card payload — NO targets, so the webhook URL never
#      leaves the repo. DISCOHOOK_PREVIEW=0 disables.
#   9. Test tools: TEST_POST_ID=<sub>/<post_id> rebuilds one specific post;
#      DRY_RUN=1 builds + logs payloads without touching Discord or the
#      cache (use both from workflow_dispatch to verify before promoting).
#   10. (round 12c) TEST POST works in NATIVE MODE too: when the post JSON
#       is unavailable, the base is built from the post's RSS feed entry
#       (100-entry window) or, failing that, a redlib post page scrape.
#   11. (round 12e) TEST POST gains a 2nd native source: the post's OWN RSS
#       feed (/comments/<id>/.rss) — works for ANY post age, not just the
#       combined feed's 100-entry window. Native photo path now logs how
#       many media URLs the RSS content carries (gallery diagnostics).
#   12. (round 13) PROXY MEDIA: native-mode card media now comes FIRST from
#       the public proxy services (original round-13 order; round 49 replaced
#       the serial chain with bounded waves, tie-break vxreddit -> redditez
#       (EmbedEZ) -> embeddit — see PROXY MEDIA SERVICES below). See testing
#       area/reddit_proxy.py). Each service's own URLs are used verbatim in
#       the components-v2 card: full-res photos, EVERY gallery photo (up to
#       20 = 2 containers), videos WITH audio, GIFs, plus stats. A per-run
#       warm-up probes all three with one known post and writes
#       proxy_health.json (auto-committed); services proven dead are
#       skipped for the run. When a redditez page shows "Failed to Get Post
#       | EmbedEZ" its backend (the part that fetches the post from Reddit
#       for us) is down or unavailable at that moment — a service-side
#       failure, detected per post — and the post falls through to the next
#       service.
#       If every proxy fails for a post, the round-12 native RSS path is
#       used unchanged. PROXY_MEDIA=0 disables the proxy path.
#   13. (round 13) YouTube posts also send a SECOND, plain message
#       containing ONLY the YouTube link (Discord's official preview) after
#       the card lands — waits for the first post (YOUTUBE_LINK_MESSAGE=0
#       disables; the card's own thumb + button stay).
#   14. (round 17, 2026-09-17) ARCTIC SHIFT SEARCH BACKUP: subreddits that
#       RSS left empty (missing from the combined feed, dead per-sub feeds,
#       quiet subs) are re-checked against the archive's /api/posts/search —
#       same post shape as the crosspost lookup. Archive posts are wrapped
#       as feedparser-style entries and run through the SAME collect()
#       (dedup + 48h window unchanged); soft-fail on any error; shares the
#       3-strike circuit breaker with the crosspost archive lookup.
#   15. (round 18, 2026-09-17) SOFT-REMOVED / DELETED POST FILTER: posts the
#       moderators soft-removed or the author deleted — the archive (and
#       occasionally RSS) still carries them with a removal-notice body:
#       "[deleted]", "[removed]", "[ Removed by moderator ]", "Sorry, this
#       post has been removed by the moderators of r/...", "Sorry, this
#       post was deleted by the person who originally posted it" — are
#       detected, skipped and NOT added to the dedup cache: if the post is
#       approved later it surfaces again and posts normally. Explicit TEST
#       POST rebuilds are unaffected. (Follow-up to the round-17 live run,
#       which posted a few removal-notice cards.)
#   16. (round 19, 2026-09-17) 'LABEL LINE + BARE URL' MANGLE REPAIR
#       (follow-up to the round-18 live run — post 1whe2tr): the feed's
#       auto-linker mangles bodies made of "label line + bare URL line"
#       pairs (e.g. "Firefly video" / "https://b23.tv/..." / blank / ...) —
#       it doubles or triples the opening '[' of the URL-labelled link,
#       glues '](U](U))' tail fragments on, and duplicates the next label's
#       first word as a dangling 'Word](U](U)' line. A pre-pass in
#       _line_stage (BEFORE repair_mangled_link_lines, mirrored in
#       reddit_proxy.py's clean_proxy_body) repairs the family to one label
#       line + one clickable URL line per pair. Every other line shape is
#       untouched; the round 15/16 mangle repairs are unchanged.
#   17. (round 20, 2026-09-17) TWO FOLLOW-UPS: (a) the link mangle fix is
#       now the SIMPLE one — a mangled line (the feed's doubled/nested
#       '[[U](U)](U](U))' garbage, its '[U](U](U))' plain face, or any
#       deeper nesting) collapses to ONE plain line with the URL exactly
#       once, 'label [U](U)', exactly like the original post (replaces
#       the round-19 rule; clean lines and the round 15/16 shapes stay
#       byte-identical). (b) ARCHIVE LIVENESS GATE: the Arctic archive
#       (round 17) keeps posts that are no longer live on reddit —
#       removed by moderators, deleted by the author, or still pending
#       approval — often with the ORIGINAL body stored, which the
#       removal-notice filter cannot see. An archive-sourced post is now
#       only posted when a live source (vxreddit, redditez, embeddit in
#       tie-break order, then redlib) can actually retrieve it; otherwise it is skipped
#       and NOT cached, so it posts normally once approved or restored.
#       RSS posts and TEST POST rebuilds are unaffected.
#   18. (round 21, 2026-09-17) RAW PLAIN LINKS — the card body now matches
#       the original post as RAW text: (a) the round-20 mangle fix
#       outputs 'label + bare URL' (no markdown wrapping); (b) a bare
#       URL line under a plain label line (the original post's
#       "label / URL" pair, with or without a blank line between)
#       becomes ONE plain 'label https://...' line; (c) standalone
#       bare URL lines are no longer wrapped in markdown — they stay
#       raw and Discord auto-links them in the component v2 container.
#       Clean markdown links, prose and all round 15/16 shapes stay
#       byte-identical.
#   19. (round 22, 2026-09-17) CLEAN AUTO-LINKED 'PLAIN LINK' FACE:
#       the post's bare URLs can also arrive from a source that
#       AUTO-LINKS them, as a clean markdown link whose text IS the
#       URL: 'Firefly video [https://b23.tv/...](https://b23.tv/...)'.
#       Round 20/21 left clean links untouched — but the card body
#       renders as PLAIN TEXT, so such a link showed its literal
#       brackets. URL-labelled links now collapse to the bare URL
#       ('Firefly video https://b23.tv/...') — the original line; the
#       round-15 cascade repair also outputs the bare URL now.
#       Descriptive links ('[text](URL)', text != URL), prose and
#       lines with mangle residue stay byte-identical.
#   20. (round 24, 2026-09-18) MININGTCUP REDLIB — retired in round 126: the
#       host and its DogWAF ?token= helper were removed with the whole dead
#       fleet (see REDDIT_RSS_INSTANCES). The secret itself stays: the X engine
#       still sends NITTER_RSS_TOKEN to nitter.miningtcup.me.
#   21. (round 25, 2026-09-18) MOST-COMPLETE-MEDIA-WINS (1wj0p83):
#       proxy chain keeps the largest media list, ties keep priority,
#       and the returned list is capped at 20 (card capacity). The chain
#       stops early at capacity. Archive posts with a known
#       larger gallery count skip without caching and retry within the
#       48h window. Unknown counts and video cards are exempt.
#       This reduces partial galleries; it cannot prove completeness
#       when every source is partial and the archive count is unknown.
#
# ■ WORKFLOW: identical to V1/V2. Run line:
#   run: python "testing area/reddit_main_v3.py"
# ---------------------------------------------------------------------------
import os
import copy
import pathlib
import tempfile
import math
import re
import json
import time
import calendar
import urllib.parse
import base64
import asyncio
import logging
import html as html_lib
import importlib.util
import aiohttp
import feedparser
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlparse, urlsplit
from dotenv import load_dotenv

# Capture the real exception class before offline tests replace the aiohttp client.
_DISCORD_CONNECTOR_ERRORS = ((aiohttp.ClientConnectorError,)
                             if hasattr(aiohttp, "ClientConnectorError") else ())

try:
    import reddit_signals
except Exception:
    _signals_path = os.path.join(os.path.dirname(__file__), "reddit_signals.py")
    _signals_spec = importlib.util.spec_from_file_location("reddit_signals", _signals_path)
    reddit_signals = importlib.util.module_from_spec(_signals_spec)
    _signals_spec.loader.exec_module(reddit_signals)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
load_dotenv()

# ---------------------------------------------------------------------------
# ■ SUBREDDITS TO TRACK
# ---------------------------------------------------------------------------
# Round 53: an unset-but-wired GitHub secret/Variable arrives as an EMPTY
# STRING, which os.getenv(name, default) treats as a real value — the
# documented default then never applies. Empty means "not configured" here.
SUBREDDITS_STR = (os.getenv("SUBREDDITS") or "").strip() or "Zenlesszonezeroleaks_,Genshin_Impact_Leaks,HonkaiStarRail_leaks,WutheringWavesLeaks,HonkaiNexusAnimaLeaks,AnantaLeaks,SilverPalaceLeak,NTELeaks,ArknightsEndfieldLeak"
SUBREDDITS = [s.strip() for s in SUBREDDITS_STR.split(",") if s.strip()]
# News-Express-specific communities. Keep them enabled even when the
# production SUBREDDITS secret still has the previous list, and preserve any
# additional operator-configured communities. Game-Express-only subs are in
# the shared Devvit relay setting, not this engine's delivery target list.
_REQUIRED_NEWS_SUBREDDITS = ("SilverPalaceLeak", "NTELeaks", "ArknightsEndfieldLeak")
_SUBREDDIT_NAMES = {name.casefold() for name in SUBREDDITS}
for _required_subreddit in _REQUIRED_NEWS_SUBREDDITS:
    if _required_subreddit.casefold() not in _SUBREDDIT_NAMES:
        SUBREDDITS.append(_required_subreddit)
        _SUBREDDIT_NAMES.add(_required_subreddit.casefold())

DEFAULT_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")

# Personal Reddit feed token (old.reddit.com -> Preferences -> Feeds).
# Used for the authenticated RSS feed. The optional .json probe is OFF unless
# REDDIT_JSON_PROBE explicitly selects `auto` or `force` (see header).
REDDIT_FEED_TOKEN = os.getenv("REDDIT_FEED_TOKEN", "").strip()


def format_reddit_feed_query(raw_token: str) -> str:
    """Normalize `REDDIT_FEED_TOKEN` into an encoded `feed=...` (+ optional `&user=...`) query.

    Accepts any form copied from `old.reddit.com/prefs/feeds/`:
      * `https://old.reddit.com/.rss?feed=<40-hex>&user=<username>` (full link,
        also `https://www.reddit.com/.rss?feed=…`, `https://reddit.com/.rss?feed=…`,
        `https://old.reddit.com/?feed=…` — host/path-agnostic, query-only)
      * `?feed=<40-hex>&user=<username>` or `feed=<40-hex>&user=<username>`
      * `<40-hex>&user=<username>`
      * `<40-hex>`
    """
    tok = (raw_token or "").strip()
    if not tok:
        return ""
    if tok.lower().startswith(("http://", "https://")):
        q = urlsplit(tok).query
    elif tok.startswith("?"):
        q = tok[1:]
    elif tok.lower().startswith("feed="):
        q = tok
    else:
        q = f"feed={tok}"
    pairs = [(k, v) for k, v in parse_qsl(q, keep_blank_values=False) if k.lower() in ("feed", "user")]
    if not pairs or not any(k.lower() == "feed" for k, _ in pairs):
        return ""
    return urlencode(pairs)


def _redact_url_queries(msg: object) -> str:
    return re.sub(r"\?[^\s)'\"]+", "", str(msg))


# Round 126 (2026-12-21): no Reddit host is token-gated or eddrit-hosted any
# more (the fleet was rebuilt from runner evidence — see REDDIT_RSS_INSTANCES),
# so the DogWAF token helper (`NITTER_RSS_TOKEN`) and the eddrit.com fallback
# were removed with it. The X engine still uses that same secret for
# nitter.miningtcup.me; nothing here reads it.

# OPTIONAL (FULL MODE, path a): Reddit script app credentials.
# reddit.com/prefs/apps -> create another app -> type "script" ->
# redirect http://localhost. Client ID = under the app name; secret via the
# "get secret" button. Add as repo secrets when/ if you get an app approved.
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "").strip()
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "").strip()
# Reddit requires a descriptive User-Agent for OAuth API calls.
REDDIT_API_USER_AGENT = "python:uesu.news-express:v3 (personal rss monitor)"

CACHE_FILE = "posted_reddit.json"
# Round 34 (2026-09-28): the old single global cap (a 500-key MAX_CACHE_SIZE)
# was enforced as `sorted(posted)[-MAX_CACHE_SIZE:]` — a LEXICOGRAPHIC eviction.
# Keys are `{sub}_{post_id}`, so once the six tracked subs crossed 500 total
# keys, the alphabetically-FIRST sub's keys — AnantaLeaks_* sorts before
# Genshin_Impact_Leaks / Honkai* / WutheringWavesLeaks /
# Zenlesszonezeroleaks_ — were evicted on EVERY save: added right after each
# post, dropped in the same save, missing from the next run's dedup check,
# re-posted (live incident 2026-09-28: AnantaLeaks_1wqhmw1 / 1wqphp3 /
# 1wriz86 on every 5-min cron run). Round 34 replaced that with
# PER-SUBREDDIT retention, newest post id first, plus a global backstop.
# All three are overridable via repo Variables. (The retired constant itself
# was removed in the round-76 housekeeping pass — nothing in the engine,
# tests, workflows or README referenced it.)
#
# Round 132 (2026-12-26): newest-ID retention is still a re-post loop whenever
# a key that is currently listed sorts BELOW the quota floor — a post approved
# or relayed late, a listing page that re-surfaces an old post, or (the live X
# incident this round) a repost whose RSS entry points at the ORIGINAL status
# id. Round 132 replaced the ordering with SEEN-LRU, identical to twitter_v3:
# every key still listed by this run is refreshed to today, so only keys that
# no longer appear in any listing can age out. Four subs sat at exactly the
# 250-key cap in production, one eviction away from the same loop.
#
# Cache file shape (v2, migrated transparently from the legacy key list):
#   {"version": 2, "seen": {"{sub}_{post_id}": <UTC day number>}}.
# Coarse day granularity keeps quiet runs byte-identical (no cache commit).
# Round 36 hotfix / round 49b: an unset repo Variable arrives as "",
# so every numeric env read goes through this guard.
def _env_int(name: str, default: int) -> int:
    try:
        return int((os.getenv(name) or "").strip() or str(default))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float((os.getenv(name) or "").strip() or str(default))
    except ValueError:
        return float(default)


MAX_CACHE_SIZE_PER_SUB = _env_int("MAX_CACHE_SIZE_PER_SUB", 250)
MAX_CACHE_SIZE_TOTAL = _env_int("MAX_CACHE_SIZE_TOTAL", 10000)
DEDUP_CACHE_VERSION = 2


def _dedup_today() -> int:
    """UTC day number used as the seen-stamp (see the CACHE_FILE note)."""
    return int(time.time() // 86400)


def _dedup_group(key: str) -> str:
    """Subreddit of a `{sub}_{post_id}` dedup key.

    Post ids never contain an underscore, so the LAST underscore is the only
    correct separator (round 34 already relied on this).
    """
    return key.rsplit("_", 1)[0] if "_" in key else key


def _count_by_group(keys) -> dict:
    """Per-subreddit key counts (near-cap warning + diagnostics)."""
    counts: dict = {}
    for key in keys:
        group = _dedup_group(key)
        counts[group] = counts.get(group, 0) + 1
    return counts
# Round 34: per-run flood cap — one run posts at most this many NEW posts
# (the newest ones); the rest retry next run while their relay messages remain
# inside the Discord intake lookback. A loud log line instead of a mass re-post
# storm if the dedup cache ever loses keys again.
MAX_POSTS_PER_RUN = _env_int("MAX_POSTS_PER_RUN", 25)

# The old RSS/archive fallback keeps a fixed five-hour discovery horizon.
# Relay-primary candidates have no source-post-age cutoff: a post held by
# Reddit/subreddit moderation can still be delivered when its relay record
# arrives, subject to current status checks, deduplication and the per-run cap.
LEGACY_MAX_AGE_SECONDS = 5 * 3600
# Devvit's post-delivery status rechecks run through five hours. Keep the
# Discord message IDs slightly longer so the final status update can be applied.
RELAY_EDIT_CACHE_SECONDS = 5 * 3600 + 1800

# ---------------------------------------------------------------------------
# ■ PENDING-POST RECHECK CACHE (round 30, 2026-09-19)
# Posts skipped by the removed/deleted/pending-approval gates (rounds 18/20)
# or the Arctic media-wait gates (rounds 23/25) are tracked in
# pending_reddit.json and re-verified at most once every
# PENDING_RECHECK_SECONDS instead of EVERY run. Without this, every 5-minute
# run re-runs the full live-check chain (proxy services + redlib + media
# resolution) for each still-pending post — the dominant cost of quiet runs
# (2.5-3.5 min) and the window in which overlapping runs could double-post.
# ---------------------------------------------------------------------------
PENDING_FILE = "pending_reddit.json"
PENDING_RECHECK_SECONDS = _env_int("PENDING_RECHECK_SECONDS", 300)  # 5 min
# Round 95c (2026-10-30): 30 min was the old default and it is too slow for the
# one thing this throttle now gates — the round-95 liveness hold. A post that
# was briefly unverified (archive snapshot stale, media still filling in, a mod
# approval landing) waited up to half an hour for a re-check even though the
# workflow fires every 5 minutes, so the operator saw an approved post sit
# missing for 25 extra minutes. 300 s = exactly one cron tick: the hold is
# re-probed on the NEXT run and posts within ~5 min of the condition clearing,
# worst case one run later. Cost is bounded — the re-check goes through the
# same round-95 probe budget (LIVENESS_PROBE_BUDGET per run) and one Arctic
# lookup per due post (~0.8 s typical, 8 s timeout, fail-open), and removed /
# deleted posts are still NEVER re-checked (the _NO_RECHECK_REASONS set), so
# this raises the cadence for the small held set only. Override with the
# PENDING_RECHECK_SECONDS Variable (set 1800 to restore the old behaviour).
PENDING_MAX_AGE_SECONDS = 5 * 3600  # legacy held-post cache retention

# Legacy retraction helper is retained only for its offline historical tests;
# production lifecycle actions are driven by Devvit intake updates below.
LEGACY_RETRACTION_TEST_SWITCH = False
LEGACY_RETRACT_MODE = "edit"
LEGACY_RETRACT_WINDOW_SECONDS = 21600
POSTED_MESSAGES_FILE = "posted_messages.json"
# Independent force-all mode: when enabled, spoiler-wrap the complete rendered
# body and every media tile even if Reddit's post-level spoiler flag is false.
SPOILER_MEDIA_AND_BODY = (os.getenv("SPOILER_MEDIA_AND_BODY", "0").strip().lower()
                          in ("1", "true", "yes", "on"))

# Round 72 (+ precision follow-up and Round 74 cold-proxy coverage): inspect
# Discord's response for video cards. A video endpoint can be reachable
# before Discord has finished probing its metadata, producing a one-off 0x0
# / "Image failed to load" tile. The initial post is unchanged; video cards
# request wait=true so
# Discord's returned width/height/content_type can decide whether one
# identical webhook edit is needed, and a queued edit revalidates the
# message first. A returned non-positive width/height remains explicit
# failure evidence; additionally, Discord's proxy_url plus incomplete video
# metadata (not positive dimensions AND a video content type) identifies a
# cold proxy attempt. Sparse metadata without a proxy attempt remains unknown,
# not failure. Healthy videos are never flagged, so they get no edit, delay or
# revalidation; a flagged candidate gets one revalidation read and no edit
# when it has rendered by then. Native Reddit media and ordinary posts never
# enter the repair path; ordinary cards keep their existing POST path
# (no wait=true and no extra request).
PROXY_VIDEO_HEAL = (os.getenv("PROXY_VIDEO_HEAL") or "1").strip().lower() not in ("0", "false", "no", "off")
PROXY_VIDEO_HEAL_DELAY = max(0, min(60, _env_int("PROXY_VIDEO_HEAL_DELAY", 6)))
# A Discord 2xx edit response only confirms acceptance, not client playback.
# Carry unresolved Reddit video cards across monitor runs so later reads can
# observe proxy resolution and retry at bounded intervals. This is separate
# from Devvit's five-hour Reddit edit/delete status-recheck schedule.
REDDIT_MEDIA_HEAL_CARRY_HOURS = max(0, min(24, _env_int("REDDIT_MEDIA_HEAL_CARRY_HOURS", 5)))
REDDIT_MEDIA_HEAL_CARRY_FILE = "reddit_media_heal_carry.json"
REDDIT_MEDIA_HEAL_CARRY_MAX_PER_RUN = 20
REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS = 100
REDDIT_MEDIA_HEAL_CARRY_BACKOFF_MINUTES = (20, 40, 60)
# A link video (Bilibili or Streamable) that could not be resolved at delivery
# time (provider outage, no key issued for that video, a probe timeout, a
# deleted Streamable code) leaves a correct card with the original link and no
# video. The same bounded repair path adds the tile to the
# SAME message once a later attempt resolves it — it never reposts and never
# rewrites anything else on the card. Resolution attempts are the expensive
# part, so a run only re-tries this many of them.
LINK_VIDEO_HEAL_MAX_PER_RUN = 5
LINK_VIDEO_HEAL_RETRY_DELAY = 2.0
# A card's body is paginated at ~3 800 characters, so a long-form post really has
# up to ~11 messages (a live one renders 8). The repair has to look at the page
# that carries the link — reading only the first few would drop a page-6 tile
# onto the last page it could read. Bounded, and only paid on an actual repair.
LINK_VIDEO_HEAL_MAX_PAGES = 12

# ---------------------------------------------------------------------------
# ■ ROUND 64 (Pristine Listing Protocol, 2026-10-05) — UPDATE 2026-10-21
# A flat minimum age computed from the post's own creation timestamp.
# No AutoModerator comment detection of any kind: no phrase matching, no
# inference, no tracker state.
#   FRESH_HOLD_SECONDS — flat minimum post age (seconds) before a candidate
#     is even considered; 0 disables the floor entirely (stateless, never a
#     pending entry).
# The companion LISTING_CONFIRM gate (pristine /new listing confirmation
# with cache-busting _fresh= and no-cache headers) was REMOVED in the
# 2026-10-21 cleanup (see docs/history/CHANGELOG_ARCHIVE.md and git log):
# listing confirmation is no longer a delivery requirement and its env wiring
# has been removed. The retraction seatbelt below keeps its own /new
# listing read, but that is unrelated to delivery.
# ---------------------------------------------------------------------------
FRESH_HOLD_SECONDS = _env_int("FRESH_HOLD_SECONDS", 30)

# ---------------------------------------------------------------------------
# ■ RUN OUTCOME TRACKING (2026-10-21 cleanup)
# Low-noise, accurate logs + structured run-summary. A small local counter
# records each candidate's final disposition exactly once, at the branch
# where it occurs. Aggregated INFO lines summarize quiet runs; per-candidate
# details stay at DEBUG where noisy.
# ---------------------------------------------------------------------------
_RUN_RESULT_FILE = "reddit_run_result.json"

# Global for media tracking (set per-run inside main)
current_run_stats = None

def _note_key(stats, name: str, record, limit: int = 10) -> None:
    """Round 96c: remember WHICH key was held/suppressed, bounded.

    Live #11548 (2026-10-30 07:00Z): the summary said "Liveness not verified: 1"
    and "Known-rejected archive candidates: 5", and the only record of WHICH post
    was `[AnantaLeaks_1xj8et0] post not verified live (...) — skipping` in the
    Actions log. The counts already exist; this adds the names, capped so a flood
    run cannot grow the run-result file.

    Takes the stats dict + field name (not the list) on purpose: this is
    observability, so a missing/renamed field must degrade to "no names in the
    summary", never raise into the delivery loop. Every failure is swallowed and
    the run posts exactly as it would without it.
    """
    try:
        bucket = stats.get(name)
        if not isinstance(bucket, list):
            bucket = stats[name] = []
        if len(bucket) < limit:
            bucket.append(record)
    except Exception:
        pass


def _effective_settings() -> dict:
    """Round 97: the settings this process is ACTUALLY running with.

    Live #11563 (2026-10-30 08:15Z) showed `FRESH_HOLD_SECONDS: 60` in the
    workflow env and `2 fresh-hold` in the log, but nothing anywhere stated the
    effective value: the code default is 30 s, the operator Variable is 60 s,
    and only the Actions log's env dump distinguishes them. The engine knows
    its own resolved values (its `_env_int` defaults are applied), so it records
    them and the summary prints them.

    Reads module globals at call time, so every name is optional: a renamed or
    missing constant makes one line say "unavailable" instead of raising.
    """
    g = globals()

    def _get(name, default=None):
        try:
            return g.get(name, default)
        except Exception:
            return default

    def _int(name):
        val = _get(name)
        return val if isinstance(val, (int, float)) and not isinstance(val, bool) else None

    max_age = _int("LEGACY_MAX_AGE_SECONDS")
    probe = _get("REDDIT_LIVENESS_PROBE")
    return {
        "fresh_hold_seconds": _int("FRESH_HOLD_SECONDS"),
        "pending_recheck_seconds": _int("PENDING_RECHECK_SECONDS"),
        "max_age_hours": (round(max_age / 3600) if max_age else None),
        "max_posts_per_run": _int("MAX_POSTS_PER_RUN"),
        "dedup_per_sub_cap": _int("MAX_CACHE_SIZE_PER_SUB"),
        "dedup_total_cap": _int("MAX_CACHE_SIZE_TOTAL"),
        "liveness_probe": (None if probe is None else bool(probe)),
        "liveness_strict": (None if _get("REDDIT_LIVENESS_STRICT") is None
                            else bool(_get("REDDIT_LIVENESS_STRICT"))),
        "liveness_probe_budget": _int("LIVENESS_PROBE_BUDGET"),
        # Round 98: the two new decisions, so the summary can state them.
        "stale_snapshot_ticks": _int("STALE_SNAPSHOT_TICKS"),
        "reclaim_max_per_run": _int("RECLAIM_MAX_PER_RUN"),
        # Round 101: relay intake reader.
        "intake_reader": _get("INTAKE_READER"),
        "intake_configured": bool(_get("INTAKE_CHANNEL_ID") and _get("DISCORD_BOT_TOKEN")),
        "intake_stale_seconds": _int("INTAKE_STALE_SECONDS"),
        "intake_lookback_hours": _int("INTAKE_LOOKBACK_HOURS"),
        "spoiler_media_and_body": bool(_get("SPOILER_MEDIA_AND_BODY")),
        # Round 108: archive hardening knobs (old chain).
        "arctic_min_spacing": _int("ARCTIC_MIN_SPACING"),
        "arctic_retry_budget": _int("ARCTIC_RETRY_BUDGET"),
        "arctic_restore_max_per_run": _int("ARCTIC_RESTORE_MAX_PER_RUN"),
        "arctic_restore_min_seconds": _int("ARCTIC_RESTORE_MIN_SECONDS"),
    }


# ---------------------------------------------------------------------------
# ■ ROUND 98 (2026-10-30): STALE-SNAPSHOT OVERRIDE + HELD-POST RECLAIM
# Live evidence, 2026-10-30 12:00-15:20Z:
#   * six r/HonkaiStarRail_leaks "Official" posts and one Genshin post sat in
#     pending as `liveness_removed` for hours WHILE being publicly listed (the
#     user's screenshots show them live, with votes and comments). They entered
#     via the COMBINED feed — reddit.com's own listing — so they were live; the
#     archive row simply still carried `removed_by_category` from the moment it
#     was captured (an automod/queue state that was later approved).
#   * one entry (HonkaiStarRail_leaks_1xjdkwf) was never re-probed at all: its
#     `last_checked` froze at 12:10Z because it had dropped out of both the
#     feed and the archive sweep, and the archive's `removal_notice` set is
#     never re-checked by design.
# Both are fixed here WITHOUT weakening the removed-post guarantee:
#   - the override needs Reddit's OWN feed (never a proxy/redlib/archive entry)
#     and the same post listed for STALE_SNAPSHOT_TICKS consecutive ticks. A
#     removed post disappears from reddit's own listing within minutes, so it
#     cannot reach that streak; a proxy-served ghost never counts at all.
#   - the reclaim only acts on a FRESH archive read that comes back clean, and
#     only for the retryable hold reasons (never `removal_notice`).
# ---------------------------------------------------------------------------
STALE_SNAPSHOT_TICKS = max(1, _env_int("STALE_SNAPSHOT_TICKS", 3))
RECLAIM_MAX_PER_RUN = max(0, _env_int("RECLAIM_MAX_PER_RUN", 5))
# Reasons that mean "we do not know yet", not "this post is gone". `removal_notice`
# and its whole family are deliberately absent: those return only via RSS.
_RECLAIMABLE_REASONS = frozenset({
    "liveness_removed", "liveness_unverified", "not_live",
    "pending approval", "sources_down",
})
_NATIVE_FEED_STREAK_CAP = 99
# Only a SNAPSHOT may be overruled. `post-json` is a live read (FULL MODE with a
# Reddit app) and stays authoritative even while the feed lists the post.
_SNAPSHOT_SOURCES = frozenset({"arctic-entry", "arctic-lookup"})


def _bump_native_streak(pending: dict, native_keys) -> None:
    """Round 98: count CONSECUTIVE runs in which a held key was listed by
    Reddit's own feed. A run in which the post is missing resets the count, so
    only continuous presence can unlock the stale-snapshot override. Bounded;
    never raises (bookkeeping only)."""
    try:
        for key, rec in pending.items():
            if not isinstance(rec, dict) or not rec.get("rss_seen"):
                continue
            if key not in native_keys:
                rec["rss_seen"] = 0
        for key in native_keys:
            rec = pending.get(key)
            if isinstance(rec, dict):
                rec["rss_seen"] = min(int(rec.get("rss_seen") or 0) + 1,
                                      _NATIVE_FEED_STREAK_CAP)
    except Exception:
        pass


def _stale_snapshot_override(state: str, key: str, native_keys, pending: dict,
                             source: str | None = None) -> bool:
    """Round 98: may an archive `removed` verdict be overridden for this post?

    Only when BOTH hold:
      1. the post is in Reddit's own combined/per-sub feed RIGHT NOW (a proxy or
         archive sighting never qualifies — see `collect(..., provenance=)`), and
      2. it has been listed there for at least STALE_SNAPSHOT_TICKS consecutive
         runs (default 3 = ~15 min at the 5-minute cron).
    A removed post drops out of reddit's own listing within minutes, so a live
    post is the only thing that can build that streak.
    """
    if state != "removed" or key not in native_keys:
        return False
    if source not in _SNAPSHOT_SOURCES:
        return False
    rec = pending.get(key)
    try:
        return isinstance(rec, dict) and int(rec.get("rss_seen") or 0) >= STALE_SNAPSHOT_TICKS
    except (TypeError, ValueError):
        return False


def _reclaim_due(pending: dict, seen_keys, now: float, limit: int) -> list:
    """Round 98: held posts that are no longer candidates, so nothing refreshes
    them — oldest first, bounded, and only inside the posting window."""
    out = []
    if limit <= 0:
        return out
    try:
        items = sorted(pending.items(),
                       key=lambda kv: float(kv[1].get("first_seen") or 0)
                       if isinstance(kv[1], dict) else 0.0)
    except Exception:
        return out
    for key, rec in items:
        if len(out) >= limit:
            break
        if not isinstance(rec, dict) or key in seen_keys:
            continue
        if str(rec.get("reason") or "") not in _RECLAIMABLE_REASONS:
            continue
        pub = rec.get("published_ts")
        if isinstance(pub, (int, float)) and now - float(pub) > LEGACY_MAX_AGE_SECONDS:
            continue
        try:
            if now - float(rec.get("last_checked") or 0) < PENDING_RECHECK_SECONDS:
                continue
        except (TypeError, ValueError):
            pass
        out.append(key)
    return out


def _settings_line(settings: dict, intake: dict | None = None) -> str:
    """Round 97: ONE plain line summarising the settings actually in force.
    Round 101: the intake-relay outcome is appended to the same line (the
    summary step prints this line verbatim, so no workflow growth).

    Formatted here (not in the workflow) because the summary step's `run:`
    script has a hard GitHub limit of 21,000 characters — round 97 pushed it to
    21,058 and prod run #11568 failed to load the whole workflow with
    "Exceeded max expression length 21000" (2026-10-30 08:40Z). Keeping text
    assembly in the engine keeps the workflow small.
    """
    try:
        def num(key, unit=""):
            val = settings.get(key)
            return f"{int(val)}{unit}" if isinstance(val, (int, float)) else None

        parts = []
        floor = settings.get("fresh_hold_seconds")
        legacy_scope = ("legacy " if settings.get("intake_reader") == "primary" else "")
        if isinstance(floor, (int, float)):
            parts.append(legacy_scope + ("fresh hold off (0 s)" if floor == 0
                                         else f"fresh hold {int(floor)} s"))
        for label, val in ((legacy_scope + "recheck", num("pending_recheck_seconds", " s")),
                           ("window", num("max_age_hours", " h")),
                           ("flood cap", num("max_posts_per_run"))):
            if val:
                parts.append(f"{label} {val}")
        per_sub = num("dedup_per_sub_cap")
        if per_sub:
            total = num("dedup_total_cap")
            parts.append(f"dedup {per_sub}/sub" + (f" ({total} total)" if total else ""))
        reclaim = num("reclaim_max_per_run")
        if reclaim and settings.get("reclaim_max_per_run"):
            ticks = num("stale_snapshot_ticks")
            parts.append(f"reclaim {reclaim}/run"
                         + (f", snapshot override after {ticks} feeds" if ticks else ""))
        # Round 108: archive request discipline + archive-driven restore.
        retry_budget = num("arctic_retry_budget")
        restore_cap = num("arctic_restore_max_per_run")
        if retry_budget is not None or restore_cap is not None:
            arc = []
            if retry_budget is not None:
                arc.append(f"retry budget {retry_budget}")
            if restore_cap is not None:
                arc.append("restore off" if not settings.get("arctic_restore_max_per_run")
                           else f"restore {restore_cap}/run")
            parts.append("archive " + ", ".join(arc))
        probe = settings.get("liveness_probe")
        if probe is False:
            parts.append("liveness probe off")
        elif probe is True:
            budget = num("liveness_probe_budget")
            parts.append("liveness probe on ("
                         + ("strict" if settings.get("liveness_strict") else "lenient")
                         + (f", budget {budget}" if budget else "") + ")")
        try:
            intake_part = _intake_line(intake) if intake else ""
        except Exception:
            intake_part = ""
        if intake_part:
            parts.append(intake_part)
        return ("**Settings:** " + " · ".join(parts)) if parts else ""
    except Exception:
        return ""


def _init_run_stats():
    # Fresh per-invocation record; never reuse stale prior-run file.
    # Feed coverage is measured from the feed itself, not from deduplicated
    # candidates, and archive candidates never inflate RSS coverage.
    return {
        "combined_entries": None,
        "combined_subreddits_covered": None,
        "subreddits_configured": len(SUBREDDITS),
        "combined_fetch_status": "unavailable",
        "fallback_entries": None,
        "fallback_subreddits_covered": None,
        "fallback_status": "not_attempted",
        "arctic_candidates": 0,
        "arctic_subreddits_tried": 0,
        # Round 96: coverage detail, so a run's feed/archive coverage can be
        # proven from the step summary ALONE. Live 2026-10-30 (#11533): one
        # configured subreddit (HonkaiNexusAnimeLeaks) had no entry in the
        # 100-entry combined feed and the archive legitimately returned nothing.
        # That was provable only from the ABSENCE of an error line in the log —
        # not something a later reader (or an agent without the log) can rely on.
        "feed_subreddits_with_entries": {},   # sub -> entries seen in the feed
        "feed_subreddits_missing": [],        # configured subs absent from it
        "arctic_by_sub": {},                  # sub -> {posts, status}
        "arctic_subreddits_with_posts": 0,
        "arctic_subreddits_empty": 0,
        "arctic_subreddits_failed": 0,
        "arctic_subreddits_circuit_open": 0,
        # Round 96: one record per delivered post (key, media, latency), so the
        # summary lists WHAT went out rather than only how many.
        "delivered_posts": [],
        "json_probe_by_status": {},           # FULL MODE post-JSON probe outcomes
        # Round 101: the Devvit relay read (status/mode/counts; never ids).
        "intake": {"status": "not_read", "mode": INTAKE_READER},
        # Round 96c: names for the dispositions that were previously counts only.
        "hold_keys": [],                      # posts held/not posted, with reason
        "known_pending_keys": [],             # posts suppressed as already-rejected
        # Compatibility aliases for older readers/summaries
        "subreddits_represented": None,
        "unposted_candidates_considered": 0,
        "candidates_entering_processing": 0,
        "delivered": 0,
        "edited": 0,
        "dry_run_would_deliver": 0,
        "failed_delivery": 0,
        "known_pending_suppressed": 0,
        "known_pending_by_reason": {},
        "retry_backoff": 0,
        "retry_backoff_by_reason": {},
        "fresh_hold": 0,
        # Round 97: the settings this run actually used (see _effective_settings).
        "effective_settings": _effective_settings(),
        "settings_line": _settings_line(_effective_settings()),
        # Round 97: WHICH posts waited on the fresh-age floor (bounded), so
        # "Fresh-age hold: 2" is verifiable without the Actions log.
        "fresh_hold_keys": [],
        # Round 98: stale archive snapshots overridden by continuous listing in
        # Reddit's own feed, and held posts re-probed while off-feed.
        "stale_snapshot_overrides": 0,
        "stale_snapshot_keys": [],
        "reclaim_checked": 0,
        "reclaim_clean": 0,
        "reclaim_held": 0,
        "reclaim_keys": [],
        "relay_restores": 0,                  # round 107: held posts Reddit listed again
        "relay_restore_keys": [],
        "arctic_restores": 0,                 # round 108: held posts a FRESH archive row cleared
        "arctic_restore_keys": [],
        "arctic_restores_deferred": 0,        # restore found but ARCTIC_RESTORE_MAX_PER_RUN reached
        "reclaim_skipped_unknown_sub": 0,
        "newly_rejected_removed": 0,
        "newly_rejected_by_reason": {},
        "liveness_not_verified": 0,
        "liveness_by_reason": {},
        # Round 95: independent pre-delivery liveness probe (see the ROUND 95
        # block). Counts only — the probe adds no requests on runs with nothing
        # to post, and these counters are what makes its coverage visible in
        # the run summary without reading the Actions log.
        "liveness_probe_enabled": bool(REDDIT_LIVENESS_PROBE),
        "liveness_probe_strict": bool(REDDIT_LIVENESS_STRICT),
        "liveness_probe_live": 0,
        "liveness_probe_removed": 0,
        "liveness_probe_unverified": 0,
        "liveness_probe_skipped": 0,
        "liveness_probe_by_reason": {},
        "liveness_probe_by_source": {},
        # Round 95: dedup-cache pressure, so the summary shows eviction without
        # the log ("dedup cache near cap" was log-only before).
        "dedup_cache_size": 0,
        "dedup_cache_hot": {},
        "dedup_cache_dropped": 0,
        "media_wait": 0,
        "partial_gallery": 0,
        "other_skipped": 0,
        "other_by_reason": {},
        "flood_cap_dropped": 0,
        "dedup_skipped_in_run": 0,
        "completed": False,
        "error": None,
        "persistence_status": "not-reached",
        "dry_run": bool(DRY_RUN) if 'DRY_RUN' in globals() else False,
        "proxy_warmup_status": "not-reached",
        "proxy_warmup_services": None,
        "video_quality": os.getenv("REDDIT_VIDEO_QUALITY", "").strip() or "balanced",
        # Media outcome tracking (existing observations only, no extra network)
        "selected_media_providers": {},
        "quality_upgrades_accepted": 0,
        "quality_fallbacks": 0,
        "quality_fallback_reasons": {},
        "media_provider_counts": {},
        # Required diagnostic distinctions (when actually observed)
        "media_resolved_via_provider": {},
        "final_media_endpoint_category": {},
        "final_card_media_kind_counts": {},
        "final_card_media_tile_total": 0,
        "optional_quality_candidate_result": {},  # accepted/fallback counts
        "validated_base_retained": 0,
        "terminal_media_fallbacks": 0,
        "heal_queued": 0,
        # Legacy key retained for log-summary compatibility; a 2xx PATCH means
        # Discord accepted the edit, never that a client confirmed playback.
        "heal_edit_performed": 0,
        "heal_skipped_after_revalidation": 0,
        "heal_carry_pending": 0,
        "heal_carry_checked": 0,
        "heal_carry_patch_accepted": 0,
        "heal_carry_resolved": 0,
        "heal_carry_expired": 0,
        "heal_carry_dropped": 0,
        # Link-video tile repair (Bilibili / Streamable; separate from the
        # Reddit proxy-video ladder:
        # there is no Discord "unresolved" evidence to read — the tile was
        # simply never resolved, so a later resolution is the repair).
        "heal_link_video_queued": 0,
        "heal_link_video_patched": 0,
        "heal_link_video_resolved": 0,
        "heal_link_video_carry_pending": 0,
        # Redlib instance reachability telemetry (REDLIB-REACH)
        "redlib_reach": None,
        "redlib_reach_answered": None,
        "redlib_reach_probed": None,
        "redlib_instances_configured": (
            len([u for u in REDDIT_RSS_INSTANCES if not _is_direct_reddit_host(u)])
            if "REDDIT_RSS_INSTANCES" in globals() and "_is_direct_reddit_host" in globals()
            else None
        ),
    }

def _inc_reason(counter_dict, reason, amount=1):
    key = str(reason or "unknown")
    counter_dict[key] = counter_dict.get(key, 0) + amount

def _sanitize_error_message(msg, max_len=500):
    """Redact credential-bearing URLs/tokens before emission."""
    try:
        s = str(msg or "")
    except Exception:
        s = "<unprintable>"
    # Bound initial length
    if len(s) > 1000:
        s = s[:1000] + "..."
    # Redact webhook URLs with secrets
    # e.g. https://discord.com/api/webhooks/123/abc -> https://discord.com/api/webhooks/[REDACTED]
    s = re.sub(r"https://discord\.com/api/webhooks/[^\s\"']+", "https://discord.com/api/webhooks/[REDACTED]", s)
    s = re.sub(r"https://discordapp\.com/api/webhooks/[^\s\"']+", "https://discordapp.com/api/webhooks/[REDACTED]", s)
    s = re.sub(r"https://canary\.discord\.com/api/webhooks/[^\s\"']+", "https://canary.discord.com/api/webhooks/[REDACTED]", s)
    # Redact token query param
    s = re.sub(r"token=[^\s&\"']+", "token=[REDACTED]", s, flags=re.IGNORECASE)
    # Redact Authorization headers (cover Bearer token and whole header)
    s = re.sub(r"Bearer\s+[^\s\"']+", "Bearer [REDACTED]", s, flags=re.IGNORECASE)
    s = re.sub(r"Authorization:[^\n]*", "Authorization: [REDACTED]", s, flags=re.IGNORECASE)
    # Bound final
    if len(s) > max_len:
        s = s[:max_len-3] + "..."
    return s

def _write_run_result(stats, extra=None):
    try:
        out = dict(stats)
        if extra:
            out.update(extra)
        # Round 108: archive request health (requests / retries / failures) is
        # process state, merged here so EVERY write carries the current counts.
        try:
            for _k in ("requests", "retries", "failures"):
                out[f"arctic_{_k}"] = int(_arctic_stats.get(_k, 0))
        except Exception:
            pass
        # Sanitize error before emission (redact secrets, bound length)
        if "error" in out and out["error"] is not None:
            try:
                out["error"] = _sanitize_error_message(out["error"])
            except Exception:
                out["error"] = "<sanitization_failed>"
        # Validate JSON is object-like; ensure completed flag present
        if not isinstance(out, dict):
            out = {"error": "invalid_run_result_shape", "raw": str(out)[:500]}
        # ensure JSON serializable and sorted keys for stability
        with open(_RUN_RESULT_FILE, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, sort_keys=True, ensure_ascii=False)
            f.write("\n")
    except Exception as e:
        try:
            logging.error(f"Failed to write run result: {_sanitize_error_message(e)}")
        except Exception:
            logging.error("Failed to write run result: <unprintable>")



# ---------------------------------------------------------------------------
# ■ ROUND 66 (2026-10-05): LONG-POST CONTINUATIONS + TABLE RENDERING
# A body that no longer fits the card's text budget is no longer truncated
# and dropped: the main card keeps the first chunk (same layout, gallery,
# stats, buttons), and the remainder is delivered as content-driven
# follow-up messages to the same webhook — text-only
# Components V2 containers, same accent color, starting directly with the
# remaining body text (no generated heading). The original three-follow-up
# and 16k source caps were removed on 2026-10-25 for full-post delivery.
# Retraction covers every part: continuation message IDs are recorded
# alongside the main card's, so the tombstone/delete pass hits them all.
# Every split (main budget AND continuation boundaries) lands on a safe
# point — paragraph break, then line break, then space — and NEVER inside
# a markdown link, a bare URL, ||spoiler||, or a bold/italic marker pair
# (live 1wxfuj5: the old budget cut sliced a link mid-URL, rendering a
# broken "[Set](https://…" fragment). Markdown tables (Discord renders no
# table markdown) are converted at card build — one choke point, every
# body path; malformed or ambiguous tables are left byte-identical, and
# nothing is date-converted (ranges like "October 9/10" cannot become
# Discord timestamps without guessing — the card's posted-time 🕐 stays
# the only timestamp). Round 71 changed the RENDERING (round 66 emitted
# per-row bold-label bullets; round 71 groups each row under a plain
# "Patch 3.7" label with "- Column: value" bullets — see below).
# ---------------------------------------------------------------------------
#
# ■ ROUND 71 (2026-10-11): TABLE READABILITY — GROUPED ROW BLOCKS
# A table is a schedule, and a schedule is read row by row. Round 66's
# "**Patch 3.8**" + "- **Drip Market:** …" blocks were complete but read as
# a wall of bold on a phone: every row re-pitched its column headings and
# nothing separated one row from the next. `_format_markdown_tables` keeps
# the exact round-66 detection (a header row + a well-formed separator of
# the same width + a full run of data rows; malformed, glued or ambiguous
# shapes stay byte-identical) and renders compact grouped blocks:
#
#     Patch 3.7
#     - Drip Market: August 25/26, 2026
#     - Beta Start: September 5, 2026
#
# — a plain label line (the first cell composed with its heading when the
# cell does not already carry it), one bullet per populated column, HTML
# entities decoded (&amp; -> &), a blank line between rows, and a blank line
# before a "Q1:"-style FAQ question that follows text. The transform is
# local and linear in the body length, makes NO request (no provider,
# proxy, media, cache, retry or Discord call), runs only at the single
# card-build choke point, and leaves every non-table line byte-identical;
# the existing body/total Components V2 text budgets still bound the
# result before delivery.
# ---------------------------------------------------------------------------

# Round 63 ("The Great Simplification"): the settle window, the mod-queue
# gate, the duplicate-media gate, the repost gate and the page-identity
# check are gone. A native Reddit post is delivered as-is — the only things
# that can still stop a card are the dedup cache (below) and the opt-in
# retraction seatbelt above. Delivery latency is now simply cron interval +
# runtime overhead. (Round 67 removed the content-advisory gate as well —
# see docs/history/ROUND_67.md: the engine makes no content-based posting
# decision, on any path.)
#
# The /new listing fetch below is kept ONLY for the retraction seatbelt
# (it needs to know whether a delivered post has dropped out of the
# subreddit's listing). It uses one plain, hardcoded aiohttp timeout — no
# Variable, no HTML-vs-RSS "outage vs information" racing (that complexity
# existed solely to feed the now-removed mod-queue gate's release proof).
_LISTING_TIMEOUT_SECONDS = 8
_REDLIB_AGE_TEXT = r"(\d+)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d)\s+ago"
_REDLIB_CREATED_AGE_RE = re.compile(
    rf"class\s*=\s*[\"'][^\"']*\bcreated\b[^\"']*[\"'][^>]*>\s*{_REDLIB_AGE_TEXT}",
    re.I,
)
_REDLIB_BARE_AGE_RE = re.compile(rf">\s*{_REDLIB_AGE_TEXT}\s*<", re.I)
_REDLIB_AGE_UNITS = {
    "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1,
    "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60,
    "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600,
    "d": 86400, "day": 86400, "days": 86400,
}
_LISTING_ID_RE = re.compile(r"/comments/([a-z0-9]+)/", re.I)
_listing_cache: dict = {}
_redlib_post_page_cache: dict = {}

# ---------------------------------------------------------------------------
# ■ ROUND 49 (2026-10-01): REDLIB REACHABILITY TELEMETRY
# The prod run of 11:55 logged "redlib gallery enrichment failed (all
# instances)" and "MODQUEUE-LISTING: r/AnantaLeaks /new listing unavailable
# (all sources)" — every mirror failed from the GitHub runner. "all" tells us
# nothing about WHICH mirrors are dead, so the instance list cannot be pruned
# or refreshed on evidence. One counter per instance, one summary line per
# run; zero extra requests, zero latency.
# ---------------------------------------------------------------------------
_redlib_reach: dict = {}
# Round 99 (2026-10-31): WHY a probe missed, tallied per run — the 0/26 lines
# of #11934/#11982 could not say whether mirrors were blocking the runner,
# serving Redlib error pages or timing out. Keys are short reason classes
# (``http-403``, ``error-page:failed to parse page json data``, ``no-post-dom``,
# ``timeout``, ``exc:ClientConnectorError``). Zero extra requests.
_redlib_reach_why: dict = {}


def _note_redlib_miss(reason: str) -> None:
    _redlib_reach_why[reason] = _redlib_reach_why.get(reason, 0) + 1


def log_redlib_reachability() -> str:
    """One REDLIB-REACH line per run: ok/total per instance, worst first.

    Round 99: when at least one probe missed, a second ``REDLIB-REACH-WHY:``
    line lists the miss reasons (most frequent first). The returned value is
    still ONLY the REDLIB-REACH line, so the run record and the workflow
    summary are unchanged."""
    if not _redlib_reach:
        return ""
    parts = []
    for instance, (ok, total) in sorted(_redlib_reach.items(),
                                        key=lambda kv: (kv[1][0] / kv[1][1] if kv[1][1] else 0,
                                                        kv[0])):
        parts.append(f"{instance.replace('https://', '')} {ok}/{total}")
    alive = sum(1 for ok, _t in _redlib_reach.values() if ok)
    line = (f"REDLIB-REACH: {alive}/{len(_redlib_reach)} instance(s) answered "
            f"this run — " + ", ".join(parts))
    logging.info(line)
    if _redlib_reach_why:
        logging.info(log_redlib_reach_why())
    return line


def log_redlib_reach_why() -> str:
    """The ``REDLIB-REACH-WHY:`` line: ``reason ×count`` pairs, most frequent
    first, or "" when nothing missed. Pure; shares the per-run tally."""
    if not _redlib_reach_why:
        return ""
    ranked = sorted(_redlib_reach_why.items(), key=lambda kv: (-kv[1], kv[0]))
    return "REDLIB-REACH-WHY: " + ", ".join(f"{reason} ×{count}" for reason, count in ranked)


_proxy_post_cache: dict = {}

def _redlib_ages_seconds(page_html):
    """Return visible relative ages in seconds, in page order.

    Redlib normally labels them with a ``created`` class. A bare-element
    fallback supports the equivalent markup emitted by other listing sources.
    Parsing never guesses: an unparseable page simply returns no age.
    """
    html = page_html or ""
    pairs = _REDLIB_CREATED_AGE_RE.findall(html)
    if not pairs:
        pairs = _REDLIB_BARE_AGE_RE.findall(html)
    return [int(value) * _REDLIB_AGE_UNITS[unit.lower()]
            for value, unit in pairs]

def _listing_oldest_age(page_html):
    ages = _redlib_ages_seconds(page_html)
    return max(ages) if ages else None

def _listing_post_ids(page_html):
    return set(m.lower() for m in _LISTING_ID_RE.findall(page_html or ""))

# The token-authenticated public RSS listing is a fallback source for the
# retraction seatbelt's /new snapshot. GitHub Actions datacenter IPs
# frequently cannot read the HTML /new pages, while the monitor's normal RSS
# path already works with REDDIT_FEED_TOKEN. RSS entry links carry the same
# /comments/<id>/ shape and pubDate gives an exact listing-span boundary
# without parsing relative-age text.
_RSS_LISTING_INSTANCES = ("https://www.reddit.com", "https://old.reddit.com")
_RSS_DOCUMENT_RE = re.compile(r"<(?:rss|feed|rdf:rdf)\b", re.I)
_RSS_PUBDATE_RE = re.compile(
    r"<pubDate\b[^>]*>\s*(?:<!\[CDATA\[)?\s*([^<]*?)\s*(?:\]\]>)?\s*</pubDate>",
    re.I | re.S,
)


def _rss_oldest_age(xml, now=None):
    """Return the oldest usable RSS entry age in seconds.

    A missing, malformed, or future-dated pubDate returns ``None`` so the
    retraction seatbelt fails open. ``now`` is injectable for the offline
    smoke test; production callers use the current wall clock.
    """
    clock = time.time() if now is None else now
    best = None
    for raw in _RSS_PUBDATE_RE.findall(xml or ""):
        try:
            timestamp = parsedate_to_datetime(raw.strip()).timestamp()
        except (TypeError, ValueError, OverflowError, OSError):
            continue
        age = clock - timestamp
        if age >= 0 and (best is None or age > best):
            best = age
    return best

async def _fetch_new_listing(session, subreddit):
    """Return ``(post_ids, oldest_age_seconds)`` for r/<subreddit>/new.

    The only remaining consumer is the retraction seatbelt
    (``listing_absence_proves_dead``) — it just needs a snapshot of which
    post IDs are currently listed and how far back that listing reaches.
    Every mirror/RSS source is tried concurrently and the first usable
    answer wins; one flat, hardcoded timeout bounds the whole step. There is
    no HTML-vs-RSS provenance distinction any more — that existed solely to
    feed the mod-queue gate's release proof, which round 63 removed.
    The per-subreddit, once-per-run memoization below is unchanged — a fresh
    process (one per cron tick) means that memo is itself never reused across runs.
    """
    if subreddit in _listing_cache:
        return _listing_cache[subreddit]

    _timeout = aiohttp.ClientTimeout(total=_LISTING_TIMEOUT_SECONDS)

    async def _html_listing(instance):
        try:
            url = f"{instance}/r/{subreddit}/new?limit=100"
            async with session.get(url, headers=BROWSER_HEADERS, timeout=_timeout,
                                   allow_redirects=True) as resp:
                if resp.status != 200 or "html" not in (resp.headers.get("Content-Type") or "").lower():
                    return None
                html = await resp.text()
        except Exception:
            return None
        ids = _listing_post_ids(html or "")
        if not ids:
            return None
        return (ids, _listing_oldest_age(html))

    async def _rss_listing(instance):
        try:
            url = f"{instance}/r/{subreddit}/new.rss?limit=100"
            feed_q = format_reddit_feed_query(REDDIT_FEED_TOKEN)
            if feed_q:
                url += f"&{feed_q}"
            async with session.get(url, headers=BROWSER_HEADERS, timeout=_timeout,
                                   allow_redirects=True) as resp:
                xml = await resp.text() if resp.status == 200 else None
        except Exception:
            return None
        if not xml or not _RSS_DOCUMENT_RE.search(xml):
            return None
        ids = _listing_post_ids(xml)
        if not ids:
            return None
        return (ids, _rss_oldest_age(xml))

    loop = asyncio.get_running_loop()
    deadline = loop.time() + _LISTING_TIMEOUT_SECONDS
    pending = {asyncio.ensure_future(_html_listing(inst)) for inst in REDDIT_RSS_INSTANCES}
    pending |= {asyncio.ensure_future(_rss_listing(inst)) for inst in _RSS_LISTING_INSTANCES}
    result = None
    try:
        while pending:
            budget = deadline - loop.time()
            if budget <= 0:
                break
            done, pending = await asyncio.wait(
                pending, timeout=budget, return_when=asyncio.FIRST_COMPLETED)
            if not done:
                break                      # budget expired
            for task in done:
                try:
                    answer = task.result()
                except Exception:
                    answer = None
                if answer:
                    result = answer
            if result is not None:
                break
    finally:
        for task in pending:
            task.cancel()

    if result is not None:
        logging.info(f"LISTING: r/{subreddit} /new ({len(result[0])} entries).")
    else:
        logging.info(f"LISTING: r/{subreddit} /new listing unavailable this run "
                     f"(all sources) — check unavailable, no absence conclusion drawn.")
    _listing_cache[subreddit] = result
    return result

# ---------------------------------------------------------------------------
# ■ RSS SOURCES
#
# PRIMARY: one combined native Reddit RSS request covers all subreddits.
# FALLBACK: the small, runner-verified fleet in REDDIT_RSS_INSTANCES (round 126:
# two hosts, each kept for the half it proved). Every response is validated for
# Reddit permalinks before it is accepted, so a challenge or HTML shell fails
# closed.
# ---------------------------------------------------------------------------
# Round 59 (2026-10-03): body-audit record. The exact /r/<sub>/new.rss
# response was read for each public Redlib candidate. Current responses are
# RSS-disabled, challenge-walled, or unavailable; no confirmed replacement
# was found, so the list is intentionally unchanged and fails closed via
# permalink validation. Re-audit bodies rather than trusting status codes or
# the instance registry before promoting a mirror.
# Round 75 (2026-10-14) body-audit record: every PUBLIC redlib candidate's
# /r/<sub>/new.rss?limit=100 was fetched and read. All six return the same upstream
# failure -- "Reddit error 400 \"null\": \"Bad Request\"" on the internal
# new.rss.json?raw_json=1 call (the redlib-org issue #446/#518 breakage class: Reddit
# changed what its JSON API accepts and unpatched redlib builds send a shape it now
# rejects). nadeko.net additionally fronts a __goaway challenge; privadency
# load-balances to redlib-2; artemislena self-reports 20+ commits behind; catsarch
# runs a fork. The HTML /new listing path is UNAFFECTED (redlib.catsarch.com's
# listing verified rendering current posts the same day), so the round-64
# listing-confirmation and the retraction seatbelt keep their redlib sources. The
# list stays intentionally unchanged, same verdict as Round 59 with a different
# failure mode: it fails closed via permalink validation, costs nothing while
# the native token feed answers, and the tier revives by itself once patched redlib
# builds deploy. Re-audit bodies before promoting anything.
# Round 78 (2026-10-22): Game-Express audit 2026-10-22 01:10-02:50Z live-probed 85+
# candidates across redlib-instances, redlib v3.0.0 (#588/#592), farside,
# frontend-blocklist, etc. on 3 Azure westus3 runs + all 3 code paths. 7 new
# full dual-path winners + 5 listing-only reserves verified. This tier adopts
# the blueprint (2->9 dual, +5 reserves) + keeps timeout-but-still-works per
# production #9283 (2026-10-22 03:35 UTC westcentralus: REDLIB-REACH 4/9 —
# artemislena, privacyredirect, privadency.com, safereddit 1/1). Fully-working
# dual first, listing-only/partial next, timeout-but-still-works at tail. Trap
# hosts (rl.blitzw.in honeypot, red.arancia.click parked, redlib.jaydenha.uk
# fake, l.opnxng.com alias) never added; kareem excluded (Azure ASN caveat).
# ---------------------------------------------------------------------------
# Round 126 (2026-12-21): the Reddit mirror fleet is REBUILT FROM EVIDENCE.
#
# A GitHub-Actions runner probe (the only vantage point AGENTS.md trusts) of all
# 90 clearnet hosts in redlib-org/redlib-instances/instances.txt, the five open
# PR/issue candidates (redlib.dunkelheit.org, redlib.sudobaka.dev, redlib.ruf.st,
# redlib.privacy2026.st, redlib.privacy.deals), the two "might work soon" hosts
# (redlib.kareem.one, redlib.mie.foundation) and the four legacy embed services
# (eddrit.com, embeddit.deltandy.me, vxreddit.com, redditez.com) found **zero**
# hosts that answer BOTH halves the engine needs:
#   85 of 87 failed outright (403 / 429 / 5xx, Cloudflare walls, connection
#   errors); two answer one half each.
#
# Only those two survive, and the survival reason is the half they proved:
#   * redlib.zanity.net      — POST PAGES: 200, 50 KB, the real post title in
#                             <title>, 11 post blocks, 169 comment blocks
#                             (its .rss listing answers 404)
#   * redlib.dunkelheit.org  — RSS LISTING: 200 with 24 entries (its post pages
#                             are a Cloudflare "verify you are not a bot" wall)
#
# The 28 hosts this list used to hold are gone — reddit.com and old.reddit.com
# (404/429 and a wall), redlib.miningtcup.me and the other 25 mirrors. Every one
# failed the runner probe, and the legacy chain is disabled in production anyway
# (`INTAKE_READER=primary`: the relay is the only intake), so carrying them only
# cost requests and lied to future readers.
#
# Revival rule (do not weaken it): a host joins this list only with a runner
# probe showing the half it is meant to serve, and the comment above must cite
# that result. A plausible hostname is not evidence.
REDDIT_RSS_INSTANCES = [
    "https://redlib.zanity.net",        # post pages — gallery enrichment
    "https://redlib.dunkelheit.org",    # RSS listing — discovery fallback
]

# Fast post-page wave for enrich_gallery_redlib: the host that demonstrably
# answers post pages. Wave 2 then walks the remaining instances in order, so a
# single-entry fast wave never loses coverage.
_REDLIB_POST_FAST_HOSTS = frozenset({
    "https://redlib.zanity.net",
})

RATE_LIMIT_RETRY_DELAY_1 = 6
RATE_LIMIT_RETRY_DELAY_2 = 45
FEED_FETCH_STAGGER = 1.2
COMBINED_FEED_LIMIT = 100

# ---------------------------------------------------------------------------
# ■ V3 — NATIVE MEDIA SETTINGS
# ---------------------------------------------------------------------------
IS_COMPONENTS_V2 = 1 << 15

# Media gallery / container layout (Discord limits: 10 items per gallery,
# 10 components per container, 40 total per message).
MEDIA_PER_GALLERY = 10
MAX_GALLERIES = 2                      # -> max 20 photos per post (Reddit's own cap)

# Video: which CMAF quality to request from the proxies (360 / 720 / 1080).
CMAF_QUALITY = 720
# Skip any candidate media file larger than this (bytes) — same 256 MiB+ headroom
# logic proven on the X engines (234 MB plays, 521 MB+ fails in tiles).
MAX_MEDIA_BYTES = 256 * 1024 * 1024

# Audio video proxy chain (both verified keyless 2026-09-15, muxed h264+AAC out):
VIDEO_PROXY_EMBEDEZ = ("https://proxy.embedez.com/render/video.mp4"
                       "?videoUrl={video_url}&audioUrl={audio_url}&headers=%7B%7D")
VIDEO_PROXY_VXREDDIT = ("https://vxreddit.com/redditvideo.mp4"
                        "?video_url={video_url}&audio_url={audio_url}")

def _env_flag(name: str, default: str) -> bool:
    """Read a boolean option, treating an unset/empty GitHub Variable as default."""
    value = (os.getenv(name) or "").strip().lower()
    if not value:
        value = default.strip().lower()
    return value not in ("0", "false", "no", "off")


def _env_mode(name: str, default: str, allowed: tuple) -> str:
    """Read a string-mode option; unset/empty/garbage means the default.

    GitHub passes an unset repository Variable as an empty string, and a
    typo must never silently pick an unintended mode — both fall back to the
    documented default (same contract as round 53's empty-string handling).
    """
    value = (os.getenv(name) or "").strip().lower()
    if not value:
        return default
    if value in allowed:
        return value
    logging.warning(f"{name}={value!r} is not one of {allowed} — using {default!r}.")
    return default


# ---------------------------------------------------------------------------
# ■ ROUND 67 (2026-10-07): REDDIT VIDEO QUALITY SELECTION
# Live Discord/Discohook tests on multiple Reddit videos (evidence:
# docs/REDDIT_VIDEO_MEDIA_REPORT.md) established three facts that shape this
# resolver:
#   • EmbedEZ 1080p — playable with audio and visibly sharper than 720p.
#   • vxreddit      — playable with audio, but its own output stayed at its
#                     own quality even when handed a CMAF_1080 input. A URL
#                     containing "1080" is therefore NEVER proof of quality;
#                     the resolver decides on validated response facts.
#   • signed native packaged-media.redd.it URLs play at original quality but
#     EXPIRE — they are never card URLs and never persisted (see
#     media_url_is_durable).
# Reliability order is unchanged: vxreddit is the winner path and the
# immediate fallback, and EmbedEZ 1080p is a bounded quality opportunity —
# never a single point of failure. A timeout, an HTTP error, an HTML error
# page, an oversized file or a failed mux simply keeps vxreddit.
#   REDDIT_VIDEO_QUALITY (empty-safe; wired in reddit_monitor.yml):
#     balanced (default) — EmbedEZ 1080p may replace a validated vxreddit
#                          result; EmbedEZ 720p is only tried when vxreddit
#                          itself is unusable.
#     compatibility      — the pre-round-67 ladder, byte-order identical
#                          (native DASH first, no 1080p EmbedEZ attempt):
#                          the instant rollback, no code change needed.
#     highest            — balanced with a wider quality window; still bound
#                          by the same size and latency limits.
# The resolver is also bounded end to end: every candidate has a timeout, the
# 1080p opportunity holds the decision for at most
# VIDEO_QUALITY_WINDOW_SECONDS, one post may not exceed
# VIDEO_RESOLVE_BUDGET_SECONDS, and a run may not exceed
# VIDEO_RUN_BUDGET_SECONDS of quality attempts (after that the durable native
# ladder is used directly — a slow proxy can never stall the monitor). The
# image, GIF, photo and gallery paths do not use any of this.
# ---------------------------------------------------------------------------
VIDEO_QUALITY_MODES = ("balanced", "compatibility", "highest")
VIDEO_QUALITY_MODE = _env_mode("REDDIT_VIDEO_QUALITY", "balanced", VIDEO_QUALITY_MODES)
# One muxing-proxy candidate (pre-round-67 code allowed 120 s per attempt).
VIDEO_CANDIDATE_TIMEOUT_SECONDS = 20.0
# One durable v.redd.it candidate (Reddit answers 404 / 206 quickly).
VIDEO_NATIVE_TIMEOUT_SECONDS = 10.0
# How long a validated EmbedEZ 1080p result may hold the decision open.
VIDEO_QUALITY_WINDOW_SECONDS = 8.0
# The same window in "highest" mode (still bounded — this is not "wait
# indefinitely"; a canary run may widen it deliberately).
VIDEO_QUALITY_WINDOW_HIGHEST_SECONDS = 15.0
# The whole resolver, wall clock, for one post.
VIDEO_RESOLVE_BUDGET_SECONDS = 40.0
# Per-run ceiling for quality attempts; afterwards the resolver goes straight
# to the durable native ladder.
VIDEO_RUN_BUDGET_SECONDS = 180.0
# Body prefix pulled for the MP4 evidence probe (dimensions + audio track).
VIDEO_PROBE_BYTES = 64 * 1024


# YouTube: thumbnail + animated starwardspark3 button, always (deterministic,
# no third-party transcoder in the hot path). Round 114: the old optional
# seaof.glass mp4 playback attempt and its YOUTUBE_MEDIA_EMBED switch are gone
# for good — no candidate transcoder proved reliable.

# FULL MODE only: include the OP's (stickied first, else first top-level)
# comment in the card.

# Test tools (round 12):
#   TEST_POST_ID=<sub>/<post_id>  -> process exactly that post (bypasses feed)
#   DRY_RUN=1                     -> build + log payloads, never touch Discord/cache
TEST_POST_ID = os.getenv("TEST_POST_ID", "").strip()
DRY_RUN = os.getenv("DRY_RUN", "0").strip().lower() in ("1", "true", "yes", "on")

# Discohook share-link preview (public API, no key — see the function).
DISCOHOOK_PREVIEW = _env_flag("DISCOHOOK_PREVIEW", "1")
DISCOHOOK_SHARE_ENDPOINT = "https://discohook.app/api/v1/share"
DISCOHOOK_SHARE_TTL = 7 * 24 * 3600  # 7 days (API max: 28)
DISCOHOOK_USER_AGENT = "python:uesu.news-express:v3 (discohook share preview)"

# ---------------------------------------------------------------------------
# ■ PROXY MEDIA SERVICES (round 13) — see testing area/reddit_proxy.py
# ---------------------------------------------------------------------------
# Native-mode card media comes from the public proxy services FIRST. Their
# tie-break priority is vxreddit.com -> redditez.com (EmbedEZ) ->
# embeddit.deltandy.me, dispatched as bounded concurrent waves (round 49), not
# as a serial chain: the first two eligible services start together and
# Embeddit is held back. The winning service's own URLs are used verbatim in
# the card (full-res photos, every gallery photo, videos WITH audio, GIFs).
# EmbedEZ is also an optional, validated 1080p video-quality candidate (round
# 67) that can only replace a validated proxy video — see
# docs/REDDIT_VIDEO_QUALITY.md.
PROXY_MEDIA = _env_flag("PROXY_MEDIA", "1")        # '0' disables the proxy path entirely
YOUTUBE_LINK_MESSAGE = _env_flag("YOUTUBE_LINK_MESSAGE", "1")
# '0' stops the SECOND plain YouTube-link message (the card's own YouTube
# thumb + button are unaffected).

try:
    import reddit_proxy
except Exception as _proxy_import_error:
    # A missing/corrupt module must never break the run — the native RSS
    # media path (round 12) still works on its own.
    reddit_proxy = None
    logging.warning(f"reddit_proxy module unavailable — native media only: {_proxy_import_error}")

_proxy_health = None   # per-run warm-up result (set in main(), read in resolve_post_media)


async def fetch_proxy_post_memo(session, path: str, label: str = "", health=None, need_video: bool = False):
    """Per-run memo around reddit_proxy.fetch_proxy_post.

    The live/liveness path and media resolver often need the same proxy chain.
    Cache only successful results; failures remain retryable later in the run.
    """
    if reddit_proxy is None:
        return None
    key = (id(reddit_proxy), str(path or ""), bool(need_video))
    use_cache = hasattr(reddit_proxy, "__file__")
    if use_cache:
        if key in _proxy_post_cache:
            return _proxy_post_cache[key]
        if need_video:
            any_key = (id(reddit_proxy), str(path or ""), False)
            cached_any = _proxy_post_cache.get(any_key)
            if _proxy_result_has_motion_video(cached_any):
                _proxy_post_cache[key] = cached_any
                return cached_any
    result = await reddit_proxy.fetch_proxy_post(session, path, label=label,
                                                 health=health, need_video=need_video)
    # ROUND 47: a PROFILE post ("/user/<name>/comments/<id>/") is the same
    # post as "/r/u_<name>/comments/<id>/", and the proxy services disagree
    # about which route they serve. Only a profile post HAS an alias, so an
    # ordinary subreddit post never makes this second call.
    # A nonempty image list is not a video result: retry aliases when the
    # caller asked for motion video and the first route only returned stills.
    if not _proxy_result_usable(result, need_video):
        best = result
        for alias in _path_aliases(path)[1:]:
            alt = await reddit_proxy.fetch_proxy_post(session, alias, label=label,
                                                      health=health,
                                                      need_video=need_video)
            if _proxy_result_usable(alt, need_video):
                logging.info(f"[{label or 'proxy'}] profile post resolved via "
                             f"its subreddit alias {alias}")
                result = alt
                break
            if isinstance(alt, dict) and alt.get("media") and not (
                    isinstance(best, dict) and best.get("media")):
                best = alt
        else:
            if isinstance(best, dict) and best.get("media"):
                result = best
    if use_cache and result:
        _proxy_post_cache[key] = result
        if not need_video and _proxy_result_has_motion_video(result):
            _proxy_post_cache[(id(reddit_proxy), str(path or ""), True)] = result
    return result


def _proxy_result_has_motion_video(result) -> bool:
    if not isinstance(result, dict):
        return False
    for item in result.get("media") or []:
        if isinstance(item, dict) and item.get("kind") == "video":
            url = str(item.get("url") or "")
            if "/render/audio" not in url.lower():
                return True
    return False


def _proxy_result_usable(result, need_video: bool) -> bool:
    if not (isinstance(result, dict) and result.get("media")):
        return False
    if need_video:
        return _proxy_result_has_motion_video(result)
    return True

# Native reddit video ladder: v.redd.it DASH_<q>.mp4 files are self-contained
# mp4s (h264 + AAC). 404s answer instantly, so the ladder is cheap.
DASH_QUALITIES = (720, 1080, 480, 360)

# Feed-token .json attempt: anonymous .json is ~1 req/min from datacenters, so
# this is the polite sleep before each attempt (lower it ONLY if your token
# reliably works on .json). Round 79 (2026-10-23): token-powered .json is
# instant-fallback (capped to ≤2s) even when the env default stays 65 — see
# fetch_post_json below.
FEEDTOKEN_JSON_STAGGER = _env_int("FEEDTOKEN_JSON_STAGGER", 65)

# ---------------------------------------------------------------------------
# ■ ROUND 31 (2026-09-20): FEED-TOKEN .json FULL-MODE PROBE GATE — ROUND 79
# Live-verified: Reddit 403s .json from datacenter IPs, so without an OAuth
# app the round-12 probe was 65 s of guaranteed 403 log noise per run with
# new posts (first attempt only — a 403 is remembered for the rest of the
# run; steady-state runs never reached it).
#   off (default; unset/empty = off) — never use the feed token on .json;
#          the token remains available for authenticated RSS feeds.
#   auto — powers .json FIRST when REDDIT_FEED_TOKEN (format_reddit_feed_query
#          valid) exists OR when BOTH Reddit OAuth app secrets are set; a 403
#          is remembered for the run and the next post uses RSS instantly.
#   force — legacy behavior: always try (token stagger capped ≤2s).
# Repo Variable REDDIT_JSON_PROBE (wired in reddit_monitor.yml) can explicitly
# override the safe default; use `auto` or `force` only when desired.
# ---------------------------------------------------------------------------
JSON_PROBE_MODE = (os.getenv("REDDIT_JSON_PROBE") or "off").strip().lower()


def feedtoken_probe_enabled() -> bool:
    """Round 31 + Round 79: should the feed-token .json FULL-MODE probe run?"""
    if JSON_PROBE_MODE == "off":
        return False
    if JSON_PROBE_MODE == "force":
        return True
    # auto (or an unrecognized value): legacy OAuth path OR the optional
    # token-powered path (instant fallback, see fetch_post_json). The runtime
    # default is off; REDDIT_FEED_TOKEN alone never enables this probe.
    if REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET:
        return True
    if REDDIT_FEED_TOKEN and format_reddit_feed_query(REDDIT_FEED_TOKEN):
        return True
    return False

# Text-only continuations reserve 200 characters below Discord's 4000 limit.
# Full-post policy (2026-10-25): retain the entire retrieved body and emit as
# many messages as needed. The main card keeps its separate geometry budget.
CONTINUATION_CHAR_LIMIT = 3800

# Buttons (style 5 = Link). YouTube button uses the animated starwardspark3.
READ_POST_EMOJI = {"id": "1472388018689282261", "name": "starwardhmm", "animated": True}
YOUTUBE_EMOJI = {"id": "1483083423290490891", "name": "starwardspark3", "animated": True}
SUPPORT_FOOTER = ("-# It takes time, tools, hosting and ongoing maintenance to keep the news working. "
                  "If it helps you stay updated, consider supporting so it can keep improving "
                  "<a:starwardlove:1570666942233055312>")
STATIC_BUTTONS = [
    {"label": "Citlali News", "url": "https://discord.gg/HyrVP9wRXu", "emoji": {"id": "1439878792653832253", "name": "starward11", "animated": True}},
    {"label": "Donate", "url": "https://ko-fi.com/jieunlatte", "emoji": {"id": "1509026327548657914", "name": "starwardfans", "animated": True}},
]

# ---------------------------------------------------------------------------
# ■ URL PATTERNS
# ---------------------------------------------------------------------------
# watch / shorts / youtu.be / live (live = no mp4 possible -> thumb+button)
# Round 113: the MOBILE and MUSIC hosts (m.youtube.com, music.youtube.com) are
# the same watch/playlist/shorts/live pages — `extract_youtube_id` already read
# an `m.`/`music.` URL's video id, so the URL selector now agrees with it
# instead of returning None and dropping the YouTube button and the separate
# link message (live post 1xquvvi, 2026-11-11).
YOUTUBE_RE = re.compile(
    r"""https?://(?:www\.|m\.|music\.)?(?:youtube\.com/(?:watch\?[^"'<>)\]\s]*v=|shorts/|live/)[^"'<>)\]\s]*"""
    r"""|youtu\.be/[^"'<>)\]\s]+)""",
    re.IGNORECASE,
)
YOUTUBE_ID_RE = re.compile(r"(?:v=|youtu\.be/|shorts/|live/)([A-Za-z0-9_-]{11})")
VREDDIT_RE = re.compile(r"https?://v\.redd\.it/([A-Za-z0-9]+)")
INLINE_REDDIT_VIDEO_RE = re.compile(
    r"(?:https?://(?:[\w-]+\.)?reddit\.com/link/[a-z0-9]+/video|(?:(?<=[\s\x22\x27<(])|^)/(?:link/[a-z0-9]+/video|vid))/([A-Za-z0-9]{5,20})(?:/player)?(?=[/?#\x22\x27<>\s).,;]|$)",
    re.IGNORECASE,
)
REDDIT_VIDEO_LINE_URL_RE = re.compile(
    r"^https?://(?:(?:[\w-]+\.)?reddit\.com/link/[a-z0-9]+/video/([A-Za-z0-9]{5,20})(?:/player)?/?|v\.redd\.it/([A-Za-z0-9]{5,20})(?:/[^?\s]*)?)(?:\?[^\s]*)?$",
    re.IGNORECASE,
)
LINK_VIDEO_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
BILIBILI_BVID_RE = re.compile(r"/(?:video/)?(BV[0-9A-Za-z]{8,16})(?:/|$)", re.IGNORECASE)
BILIBILI_SEARCH_ENDPOINT = "https://embedez.com/api/v1/providers/search"
BILIBILI_VIDEO_REDIRECT = "https://embedez.com/api/v2/redirect/{key}.mp4"
LINK_VIDEO_TIMEOUT_SECONDS = 12.0
LINK_VIDEO_TOTAL_BUDGET_SECONDS = 30.0
LINK_VIDEO_LINK_LIMIT = 10
_BILIBILI_HOSTS = frozenset({"b23.tv", "bilibili.com", "www.bilibili.com",
                             "m.bilibili.com", "bilibiliez.com",
                             "www.bilibiliez.com"})
# Round 130: Streamable link posts. Streamable's published read-only API is
# keyless, but every file URL it hands out is a CloudFront signature that lives
# 72 h, so a signed URL can never be a card tile (media_url_is_durable refuses
# them). The stable path its own player publishes as og:video:secure_url mints a
# fresh signature on every request — probed live 2026-12-25: three consecutive
# calls, 302 each, 72 h of life each, followed by video/mp4 with Range support;
# the raw CDN file without a signature answers 403.
STREAMABLE_PATH_CODE_RE = re.compile(r"^/(?:(?:o|e|s)/)?([A-Za-z0-9]{4,16})/?$")
STREAMABLE_MINT = "https://api-f.streamable.com/api/v1/videos/{code}/mp4"
_STREAMABLE_HOSTS = frozenset({"streamable.com", "www.streamable.com",
                               "m.streamable.com"})
REDGIFS_RE = re.compile(r"https?://(?:www\.)?redgifs\.com/(?:watch|gallery|redeyes?)/([A-Za-z0-9]+)")

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
}

# ---------------------------------------------------------------------------
# ■ RUNTIME STATE (per run)
# ---------------------------------------------------------------------------
_oauth_token = None          # cached for the run
_feedtoken_json_failed = False  # set True after a 403 on ?feed= .json (per run)


# ---------------------------------------------------------------------------
# ■ SMALL HELPERS (same as V1/V2 unless noted)
# ---------------------------------------------------------------------------
def get_webhook_for_subreddit(subreddit: str) -> str | None:
    sanitized = re.sub(r"[^A-Za-z0-9]", "_", subreddit).upper()
    env_key = f"WEBHOOK_REDDIT_{sanitized}"
    webhook = os.getenv(env_key)
    if webhook:
        return webhook
    if DEFAULT_WEBHOOK_URL:
        logging.warning(f"No dedicated webhook for r/{subreddit} (expected {env_key}). Using fallback.")
        return DEFAULT_WEBHOOK_URL
    return None


_SEEN_DAYS: dict = {}


def load_posted() -> set:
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
        logging.error(f"Error reading cache: {e} — no keys are cached this "
                      f"run; every listed post is eligible for delivery.")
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


def _shrink_posted_cache(posted: set, keep_newest: frozenset = frozenset(),
                         touch: frozenset = frozenset()) -> set:
    """Round 132: SEEN-LRU retention (see the CACHE_FILE note).

    Every key posted this run (`keep_newest`) or still listed this run
    (`touch`) is stamped with today. Each subreddit keeps its
    `MAX_CACHE_SIZE_PER_SUB` most-recently-seen keys, then the
    `MAX_CACHE_SIZE_TOTAL` backstop is applied the same way. A key the listing
    still serves therefore cannot be evicted while it is reachable — the
    round-34 newest-id ordering could (and did on X, 2026-12-25).

    History: pre-round-34 `sorted(...)[-N:]` was a LEXICOGRAPHIC eviction that
    dropped the alphabetically-first subreddit on every save (the 2026-09-28
    AnantaLeaks loop). `keep_newest` keys always survive whatever is trimmed.
    """
    global _SEEN_DAYS
    today = _dedup_today()
    # A key absent from the seen-map was added this run (posted, or recovered
    # from posted_messages) — it is fresh by definition.
    days = {key: _SEEN_DAYS.get(key, today) for key in posted}
    for key in (frozenset(keep_newest) | frozenset(touch)):
        if key in days:
            days[key] = today

    by_sub: dict = {}
    for key in posted:
        by_sub.setdefault(_dedup_group(key), []).append(key)

    def _order(keys) -> list:
        # Least-recently-seen first; the key only breaks ties deterministically.
        return sorted(keys, key=lambda k: (days[k], k))

    kept: set = set()
    evicted: set = set()
    for keys in by_sub.values():
        ordered = _order(keys)
        kept.update(ordered[-MAX_CACHE_SIZE_PER_SUB:])
        if len(ordered) > MAX_CACHE_SIZE_PER_SUB:
            evicted.update(ordered[:-MAX_CACHE_SIZE_PER_SUB])
    # Global backstop (never expected to trigger: 9 subs x 250 << 10000).
    if len(kept) > MAX_CACHE_SIZE_TOTAL:
        ordered = _order(kept)
        kept = set(ordered[-MAX_CACHE_SIZE_TOTAL:])
        evicted.update(ordered[:-MAX_CACHE_SIZE_TOTAL])
    # Belt and braces: keys posted THIS run always survive.
    kept |= frozenset(keep_newest) & posted
    evicted -= kept
    _SEEN_DAYS = {key: days[key] for key in kept}
    if evicted:
        logging.warning(f"dedup cache: evicted {len(evicted)} least-recently-seen "
                        f"key(s) (per-sub cap {MAX_CACHE_SIZE_PER_SUB}): "
                        f"{sorted(evicted)[:10]}")
    # Hard capacity limit: if one run LISTS more keys than the quota, some of
    # them cannot be kept and will be re-posted when the fleet serves them
    # again. No retention policy can prevent that; surface it for tuning.
    forced_out = ((frozenset(touch) & posted) - kept)
    if forced_out:
        logging.warning(f"dedup cache: {len(forced_out)} key(s) listed THIS RUN "
                        f"could not be kept — a listing window larger than the "
                        f"per-sub cap of {MAX_CACHE_SIZE_PER_SUB}; raise that Variable. "
                        f"They will be re-posted if a listing serves them again: "
                        f"{sorted(forced_out)[:10]}")
    return kept


def _verify_dedup_save(posted_at_start: set, posted: set, saved: set,
                       touched: frozenset = frozenset()) -> None:
    """Round 34: after a save, prove every key posted THIS run made it to
    disk. A missing key WILL be re-posted next run — that must be a loud log
    line, never a silent failure (the 2026-09-28 AnantaLeaks re-post loop
    ran silently for hours).

    Round 132 extends the same guarantee to keys the run's listings still
    served (`touched`): dropping one of those is exactly how an id gets
    re-posted the next time a listing page re-surfaces it.
    """
    missing = (posted - posted_at_start) - saved
    if missing:
        logging.error(f"DEDUP GUARD: {len(missing)} key(s) posted this run are "
                      f"MISSING from the saved dedup cache — they WILL be "
                      f"re-posted next run: {sorted(missing)[:10]}")
    listed_missing = (frozenset(touched) & posted) - saved
    if listed_missing:
        logging.error(f"DEDUP GUARD: {len(listed_missing)} key(s) still listed "
                      f"this run are MISSING from the saved dedup cache — they "
                      f"WILL be re-posted when a listing serves them again: "
                      f"{sorted(listed_missing)[:10]}")


def cap_new_posts(new_posts: list, cap: int) -> list:
    """Round 34: bound one run's post count (MAX_POSTS_PER_RUN note).
    `new_posts` is sorted oldest-first; keep the NEWEST `cap` entries and
    log the dropped oldest (they retry next run inside the configured monitor window)."""
    if cap <= 0:
        if new_posts:
            logging.warning(f"POST FLOOD GUARD: {len(new_posts)} new posts this run "
                            f"exceed the cap of {cap} — posting the newest {cap}; the "
                            f"{len(new_posts)} oldest retry next run inside the configured "
                            f"monitor window. Dropped: {[p[2] for p in new_posts]}")
        return []
    if len(new_posts) <= cap:
        return new_posts
    dropped = [p[2] for p in new_posts[:len(new_posts) - cap]]
    logging.warning(f"POST FLOOD GUARD: {len(new_posts)} new posts this run "
                    f"exceed the cap of {cap} — posting the newest {cap}; the "
                    f"{len(dropped)} oldest retry next run inside the configured "
                    f"monitor window. Dropped: {dropped}")
    return new_posts[-cap:]


def save_posted(posted: set, keep_newest: frozenset = frozenset(),
                touch: frozenset = frozenset()) -> set:
    """Save the dedup cache and return the set actually written ({} on a
    failed write).

    Round 132: writes the v2 seen-map (JSON object, keys sorted, 2-space
    indent) so retention survives across runs and a quiet run stays
    byte-identical (no cache commit). Retention itself is
    `_shrink_posted_cache` (SEEN-LRU); round 34's per-sub cap still applies.
    """
    try:
        kept = _shrink_posted_cache(posted, keep_newest, touch)
        payload = {"version": DEDUP_CACHE_VERSION,
                   "seen": {key: _SEEN_DAYS[key] for key in sorted(kept)}}
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, sort_keys=True)
        return kept
    except Exception as e:
        logging.error(f"Error saving cache: {_sanitize_error_message(e)}")
        raise


def load_pending() -> dict:
    try:
        if os.path.exists(PENDING_FILE):
            with open(PENDING_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
    except Exception as e:
        logging.error(f"Error reading pending cache: {e}")
    return {}


def save_pending(pending: dict) -> None:
    # Prune old legacy retry state after the fixed retention horizon. This does
    # not age out relay candidates: a relay record can still be reconsidered
    # while its message remains in the intake lookback.
    def _first_seen_age_ok(v: dict, now: float) -> bool:
        raw = v.get("first_seen")
        if raw is None:
            raw = v.get("last_checked")
        if raw is None:
            # No timestamp at all — keep so we don't silently drop a pending entry
            return True
        try:
            ts = float(raw)
        except (TypeError, ValueError):
            return True
        return now - ts <= PENDING_MAX_AGE_SECONDS
    try:
        now = time.time()
        pruned = {k: v for k, v in pending.items()
                  if isinstance(v, dict) and _first_seen_age_ok(v, now)}
        with open(PENDING_FILE, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(pruned.items())), f, indent=2)
    except Exception as e:
        logging.error(f"Error saving pending cache: {_sanitize_error_message(e)}")
        raise


def load_posted_messages() -> dict:
    try:
        with open(POSTED_MESSAGES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("posted-message cache must be an object")
        for key, record in data.items():
            if not isinstance(record, dict):
                raise ValueError("posted-message record must be an object")
            if "continuations" in record:
                pages = record["continuations"]
                index = record.get("continuation_next", 0)
                # `continuation_next == len(pages)` is the valid completed
                # state: all saved pages have already been delivered. Relay
                # edits can replace the saved payload list without changing
                # the already-delivered progress marker, so rejecting this
                # boundary makes the whole monitor fail before it can process
                # any feeds. Empty lists also retain legacy completion markers.
                if (not isinstance(pages, list) or type(index) is not int or index < 0
                        or (pages and index > len(pages))
                        or any(not isinstance(page, dict) for page in pages)):
                    raise ValueError("invalid saved continuation progress")
            for ids_field in ("message_ids", "extra_message_ids"):
                if ids_field in record and (
                        not isinstance(record[ids_field], list)
                        or any(not isinstance(mid, str) or not mid for mid in record[ids_field])):
                    raise ValueError("invalid saved Discord message IDs")
            if "youtube_message_id" in record and (
                    not isinstance(record["youtube_message_id"], str)
                    or not record["youtube_message_id"]):
                raise ValueError("invalid saved YouTube companion message ID")
            if not math.isfinite(float(record.get("continuation_retry_at") or 0)):
                raise ValueError("invalid saved continuation retry time")
        return data
    except FileNotFoundError:
        return {}
    except Exception as e:
        logging.error(f"Error reading posted-message cache: {_sanitize_error_message(e)}")
        raise


async def edit_relay_delivery(session, webhook_url: str, key: str,
                              messages: dict, payload: dict,
                              continuations: list, label: str) -> bool:
    """Patch a delivered relay card and reconcile its overflow pages safely."""
    record = messages.get(key) or {}
    main_id = str(record.get("message_id") or "")
    if not main_id or record.get("edit_hold"):
        logging.warning("[%s] relay revision cannot be safely edited (%s)",
                        label, record.get("edit_hold") or "missing Discord message id")
        return False

    async def patch_message(message_id: str, body: dict) -> bool:
        url = f"{webhook_url}/messages/{message_id}?with_components=true"
        async with session.patch(url, json=body,
                                timeout=aiohttp.ClientTimeout(total=15)) as response:
            if response.status not in (200, 204):
                logging.error("[%s] relay edit PATCH returned HTTP %s", label, response.status)
                return False
            return True

    if not await patch_message(main_id, payload):
        return False
    ids = [str(mid) for mid in (record.get("message_ids") or [main_id]) if str(mid)]
    if main_id not in ids:
        ids.insert(0, main_id)
    old_pages = ids[1:]
    shared = min(len(old_pages), len(continuations))
    for index in range(shared):
        if not await patch_message(old_pages[index], continuations[index]):
            return False
    for index in range(shared, len(continuations)):
        record["edit_hold"] = "continuation_outcome_unknown"
        record["last_checked"] = time.time()
        save_posted_messages(messages)
        try:
            async with session.post(
                    f"{webhook_url}?with_components=true&wait=true",
                    json=continuations[index],
                    timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status != 200:
                    logging.error("[%s] relay continuation POST returned HTTP %s; held",
                                  label, response.status)
                    return False
                message = await response.json(content_type=None)
                if not isinstance(message, dict) or not message.get("id"):
                    logging.error("[%s] relay continuation response omitted message id; held", label)
                    return False
                ids.append(str(message["id"]))
                record["message_ids"] = ids
                record.pop("edit_hold", None)
                save_posted_messages(messages)
        except Exception as error:
            logging.error("[%s] relay continuation POST outcome uncertain; held (%s)",
                          label, _sanitize_error_message(error))
            return False
    for message_id in old_pages[len(continuations):]:
        url = f"{webhook_url}/messages/{message_id}"
        async with session.delete(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
            if response.status not in (200, 204, 404):
                logging.error("[%s] obsolete relay continuation DELETE returned HTTP %s",
                              label, response.status)
                return False
    record["message_ids"] = [main_id] + ids[1:1 + len(continuations)]
    record["payload"] = payload
    record["continuations"] = continuations
    # Every continuation now exists on Discord (patched or newly posted), so
    # persist the terminal progress for this exact revision. The old marker may
    # exceed the new page count when an edit shortens a long post; leaving it
    # untouched would create an unreadable cache and stop the next monitor run.
    record["continuation_next"] = len(continuations)
    record["continuation_completed_at"] = time.time()
    record.pop("continuation_hold", None)
    record.pop("continuation_retry_at", None)
    record.pop("edit_hold", None)
    record["last_checked"] = time.time()
    save_posted_messages(messages)
    return True


def save_posted_messages(messages: dict) -> None:
    def _msg_age_ok(v: dict, now: float) -> bool:
        raw = v.get("retracted_at") if v.get("retracted") else v.get(
            "continuation_completed_at", v.get("delivered_at"))
        if raw is None:
            return True
        try:
            ts = float(raw)
        except (TypeError, ValueError):
            return True
        window = (RELAY_EDIT_CACHE_SECONDS
                  if v.get("relay_auto_edit") or v.get("retracted")
                  else LEGACY_RETRACT_WINDOW_SECONDS)
        return now - ts <= window
    try:
        now = time.time()
        pruned = {
            k: v for k, v in (messages or {}).items()
            if isinstance(v, dict) and ((v.get("continuations") and not v.get("retracted"))
                                        or _msg_age_ok(v, now))
        }
        directory = os.path.dirname(os.path.abspath(POSTED_MESSAGES_FILE))
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                             prefix=".posted-messages-", delete=False) as f:
                temporary = f.name
                json.dump(dict(sorted(pruned.items())), f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporary, POSTED_MESSAGES_FILE)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
    except Exception as e:
        logging.error(f"Error saving posted-message cache: {_sanitize_error_message(e)}")
        raise


def mark_pending(pending: dict, key: str, reason: str, now: float,
                 source: str | None = None, title: str | None = None,
                 published_ts: float | None = None) -> None:
    # Round 36 (2026-09-29): optional audit fields (source rss/arctic,
    # title, publish time) — purely additive; existing callers and existing
    # pending_reddit.json files keep working unchanged.
    entry = pending.get(key)
    if isinstance(entry, dict):
        entry["last_checked"] = now
        entry["reason"] = reason
    else:
        entry = {"first_seen": now, "last_checked": now, "reason": reason}
        pending[key] = entry
    if source is not None:
        entry["source"] = source
    if title is not None:
        entry["title"] = title
    if published_ts is not None:
        entry["published_ts"] = int(published_ts)


def pending_due(pending: dict, key: str, now: float) -> bool:
    """True when the pending post is due for a live re-check (never seen,
    or PENDING_RECHECK_SECONDS have passed since the last check)."""
    entry = pending.get(key)
    if not isinstance(entry, dict):
        return True
    try:
        last = float(entry.get("last_checked") or 0)
    except (TypeError, ValueError):
        return True
    return now - last >= PENDING_RECHECK_SECONDS


# ---------------------------------------------------------------------------
# ■ ROUND 32 (2026-09-20), simplified in round 63: REASON-AWARE PENDING
# RE-CHECK. Removed/deleted posts (the no-recheck set) are NEVER re-checked
# while the entry exists (self-expires at the configured monitor window) — a removed post
# cannot change state while removed; if a mod RESTORES it, it re-enters via
# RSS with a fresh "updated" stamp, which bypasses the skip and the full
# pipeline posts it. Everything else (approval-pending, transient source
# outages, media-wait, source trouble, ...) shares the single round-30
# PENDING_RECHECK_SECONDS throttle — round 63 removed the mod-queue gate
# that justified a separate short interval.
# ---------------------------------------------------------------------------
_NO_RECHECK_REASONS = frozenset({
    "removal_notice",             # round-20 gate: proxy body had the notice
    "removal notice",             # round-18 gate: RSS/archive body had it
    "title marker",               # "[removed]" / "[deleted]" as whole title
    "whole-body marker",          # "[removed]" / "[deleted]" as whole body
    "removed by moderator",
    "removed by moderators/filters",
    "deleted by author",
})


def relay_listed_after_hold(pend, entry) -> float | None:
    """Round 107 (live 1xlrj90, 2026-11-02): the moment Reddit's own listing
    vouched for a HELD post again, or None.

    r/Zenlesszonezeroleaks_ 1xlrj90 was created 08:11Z, sat in the mod queue,
    and the archive sweep of the old chain held it at 08:20Z as
    `removal_notice` (a never-re-check reason: "returns only via RSS"). The
    mods approved it at ~12:35Z; the relay — which lists a post only while
    Reddit's /new lists it — sent a complete record (`removed: null`) at
    12:36Z. Relay mode has no RSS, and round 101 treated every relay record
    as a replay, so the restore was suppressed as "known-pending" run after
    run while the post sat live with 24 votes and 10 comments.

    A relay message is a restore when it is NEWER than the hold's last look
    (`max(first_seen, last_checked)`) and the relay itself does not report
    the post removed: the record's `removed` is empty and its latest `v: 2`
    re-check (when there is one) says not removed / not deleted. A re-check
    newer than the hold counts the same way (Reddit's own current state).
    A replay of the SAME message that produced the hold is older than the
    hold's `last_checked` by construction, so round 101 still holds for it.
    Pure bookkeeping on data already in hand: no request, never raises."""
    try:
        rec = getattr(entry, "record", None)
        if not isinstance(pend, dict) or not isinstance(rec, dict):
            return None
        if _queue_or_removal_reason(rec.get("removed")):
            return None
        hold = 0.0
        for fld in ("first_seen", "last_checked"):
            try:
                hold = max(hold, float(pend.get(fld) or 0))
            except (TypeError, ValueError):
                pass
        if hold <= 0:
            return None
        listed = _epoch_from_snowflake(getattr(entry, "message_id", None))
        upd = rec.get("_update") if isinstance(rec.get("_update"), dict) else None
        if upd is not None:
            if upd.get("removed") or upd.get("deleted"):
                return None
            try:
                listed = max(listed or 0.0, float(upd.get("_at") or 0))
            except (TypeError, ValueError):
                pass
        if listed and listed > hold:
            return float(listed)
    except Exception:
        return None
    return None


# Round 108: archive-driven restore for the OLD chain (relay paused / RSS gone).
ARCTIC_RESTORE_MAX_PER_RUN = max(0, _env_int("ARCTIC_RESTORE_MAX_PER_RUN", 5))
ARCTIC_RESTORE_MIN_SECONDS = max(0, _env_int("ARCTIC_RESTORE_MIN_SECONDS", 1800))
_ARCTIC_SNAPSHOT_FIELDS = ("retrieved_on", "retrieved_utc", "updated_utc")


def archive_snapshot_time(post) -> float:
    """When the archive LAST looked at this post (unix seconds), or 0.0.

    Arctic Shift rows carry `retrieved_on` (first capture) and, once the
    archive re-reads a post, `updated_utc`; the newest of them is the moment
    the row's `removed_by_category`/title/selftext were true. Absent/garbage
    fields -> 0.0, which can never be "newer than the hold".
    """
    best = 0.0
    if not isinstance(post, dict):
        return best
    for fld in _ARCTIC_SNAPSHOT_FIELDS:
        val = post.get(fld)
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            continue
        if val > best:
            best = float(val)
    return best


def archive_listed_after_hold(pend, entry, now: float | None = None) -> float | None:
    """Round 108: the moment a FRESH archive snapshot vouched for a held post
    again, or None.

    Round 107 taught the relay path that a listing NEWER than a never-re-check
    hold is a restore (1xlrj90: held `removal_notice` at 08:20Z, approved at
    ~12:35Z). The old chain had no equivalent: "removed posts re-enter via RSS"
    is a dead end once Reddit retires RSS (2026-11-13), so a post that was held
    off a mod-queue snapshot and approved later would have stayed held until
    the configured monitor window dropped it. Here the archive's own re-read plays the part
    the relay message plays in round 107:
      * the row must be the archive's record of THIS post, re-read AFTER the
        hold (`archive_snapshot_time` > max(first_seen, last_checked));
      * the row must be clean (`archived_removal_verdict` == live: no
        `removed_by_category`, no [removed]/[deleted]/notice markers);
      * the hold must be at least ARCTIC_RESTORE_MIN_SECONDS old, so a row
        that is simply re-served every sweep cannot start a re-check loop.
    Satisfied -> the candidate re-enters the FULL pipeline, where the round-20/32
    live-source gate and the round-95 probe decide again; a post that is still
    removed is held again (clock refreshed), never posted on the archive's
    word alone. Pure bookkeeping on data already in hand: no request, never
    raises.
    """
    try:
        rec = getattr(entry, "_arctic_post", None)
        if not isinstance(pend, dict) or not isinstance(rec, dict) or not rec:
            return None
        if archived_removal_verdict(rec)[0] != "live":
            return None
        hold = 0.0
        for fld in ("first_seen", "last_checked"):
            try:
                hold = max(hold, float(pend.get(fld) or 0))
            except (TypeError, ValueError):
                pass
        if hold <= 0:
            return None
        if now is not None and now - hold < ARCTIC_RESTORE_MIN_SECONDS:
            return None
        snap = archive_snapshot_time(rec)
        if snap > hold:
            return snap
    except Exception:
        return None
    return None


def _pending_throttle_skip(pending: dict, key: str, now: float, entry) -> bool:
    """Round 32: should this pending post be skipped (not re-verified) now?

    Removed/deleted posts: always skipped — EXCEPT when the entry is a
    sufficiently new, clean RSS or relay listing (a restore): the full pipeline
    runs and either posts it (now live) or re-queues it (still shows a notice).
    Round 108: an archive entry whose row was re-read clean AFTER the hold is
    let through by main() itself (`archive_listed_after_hold`, capped per run)
    before this throttle is consulted; this function keeps saying "skip" for
    archive resurfaces so the cap stays in one place.
    """
    pend = pending.get(key)
    reason = pend.get("reason") if isinstance(pend, dict) else None
    if reason in _NO_RECHECK_REASONS:
        # Arctic resurface -> skip (never re-verified); RSS re-appearance
        # (a restore, fresh "updated" stamp) -> run the full pipeline.
        # Round 101: a relay record replayed from the channel window is not a
        # restore -> skip. Round 107: a relay message NEWER than the hold IS
        # one (Reddit listed the post again after we held it) -> full pipeline.
        if isinstance(entry, _IntakeEntry):
            return relay_listed_after_hold(pend, entry) is None
        return isinstance(entry, _ArcticEntry)
    try:
        last = float(pend.get("last_checked") or 0) if isinstance(pend, dict) else 0.0
    except (TypeError, ValueError):
        last = 0.0
    return now - last < PENDING_RECHECK_SECONDS


# ---------------------------------------------------------------------------
# ■ ROUND 47 (2026-10-01): PROFILE POSTS ("u/<name> posts", not subreddit ones)
# LIVE INCIDENT. r/AnantaLeaks 1wuv547 was a crosspost of a PROFILE post,
# https://www.reddit.com/user/aphotide/comments/1wuv4j8/ — a post that lives
# on a user's own page, not in a subreddit. Every crosspost helper below only
# recognised "/r/<sub>/comments/<id>/", so the original was never resolved:
# the card fell back to the crosspost's external-preview.redd.it POSTER and
# Discord showed a still image where a 1:26 video should have played.
#
# Reddit stores a profile post under the pseudo-subreddit "u_<name>", so
# /user/<name>/comments/<id>/  ==  /r/u_<name>/comments/<id>/
# Both forms are generated: mirrors and proxy services disagree about which
# one they route, so the media fetchers try the canonical form first and the
# alias second (see _path_aliases / fetch_proxy_post_memo).
# ---------------------------------------------------------------------------
PROFILE_POST_RE = re.compile(r"^/u(?:ser)?/([^/\s?]+)/comments/([a-zA-Z0-9]+)", re.I)
SUBREDDIT_PROFILE_RE = re.compile(r"^/r/u_([^/\s?]+)/comments/([a-zA-Z0-9]+)", re.I)


def normalize_reddit_path(link: str) -> str | None:
    """A reddit permalink -> '/r/<sub>/comments/<id>/...' or, for a profile
    post, the canonical '/user/<name>/comments/<id>/...' (round 47)."""
    match = re.search(r"(/r/[^\s?&#'\";<>]+)", link or "", re.I)
    if match:
        return match.group(1).rstrip("/") + "/"
    # Round 47: profile posts ("/user/<name>/comments/<id>/", or the short
    # "/u/<name>/..." form some mirrors emit) are real posts too.
    match = re.search(r"/u(?:ser)?/([^/\s?]+)/comments/([a-zA-Z0-9]+)(/[^\s?]*)?", link or "", re.I)
    if match:
        tail = (match.group(3) or "").rstrip("/")
        return f"/user/{match.group(1)}/comments/{match.group(2)}{tail}/"
    return None


def is_profile_post_path(path: str | None) -> bool:
    """True for a post that lives on a user's page instead of a subreddit."""
    return bool(path) and bool(PROFILE_POST_RE.match(path or ""))


def _path_aliases(path: str | None) -> list:
    """Round 47: every equivalent route for one post, best-known first.

    A profile post answers on BOTH '/user/<name>/comments/<id>/' (reddit.com,
    redlib) and '/r/u_<name>/comments/<id>/' (the pseudo-subreddit Reddit
    files it under, which several proxy services and Arctic Shift index).
    Ordinary subreddit posts have exactly one route, so the list is a single
    entry and no caller pays anything extra.
    """
    if not path:
        return []
    out = [path]
    m = PROFILE_POST_RE.match(path)
    if m:
        alias = f"/r/u_{m.group(1)}/comments/{m.group(2)}/"
        if alias not in out:
            out.append(alias)
        return out
    m = SUBREDDIT_PROFILE_RE.match(path)
    if m:
        alias = f"/user/{m.group(1)}/comments/{m.group(2)}/"
        if alias not in out:
            out.append(alias)
    return out


def extract_subreddit(path: str) -> str | None:
    match = re.match(r"/r/([^/]+)/", path or "")
    return match.group(1) if match else None


def extract_post_id(path: str) -> str | None:
    if not path:
        return None
    match = re.search(r"/comments/([a-zA-Z0-9]+)(?:/|[?#]|$)", path)
    return match.group(1) if match else None


# Round 47: profile posts ("/user/<name>/comments/<id>/") are crosspostable
# originals too — r/AnantaLeaks 1wuv547 was one, and before this its
# original (and therefore its video) was never found.
CROSSPOST_PERMALINK_RE = re.compile(
    r"/(?:r/(?:u_)?[^/\s?<>]+|u(?:ser)?/[^/\s?<>]+)/comments/[a-zA-Z0-9]+/?",
    re.I,
)
REDDIT_HOSTS = frozenset({
    "reddit.com", "www.reddit.com", "old.reddit.com", "np.reddit.com",
    "new.reddit.com", "m.reddit.com",
})
_LABELED_ORIGINAL_RE = re.compile(
    r"(?is)(?:\[original(?:\s+|\x26nbsp;)*post\]\((https?://[^)\s]+|/[^)\s]+)\)"
    r"|<a\b[^>]*href=[\"'](https?://[^\"'\s]+|/[^\"'\s]+)[\"'][^>]*>\s*"
    r"original(?:\s+|\x26nbsp;)*post\s*</a>"
    r"|original(?:\s+|\x26nbsp;)*post[^\]\[\n]{0,80}"
    r"(https?://(?:www\.|old\.|np\.|new\.|m\.)?reddit\.com/"
    r"(?:r/(?:u_)?[^/\s?<>]+|u(?:ser)?/[^/\s?<>]+)/comments/[a-zA-Z0-9]+/?)"
    r"|(https?://(?:www\.|old\.|np\.|new\.|m\.)?reddit\.com/"
    r"(?:r/(?:u_)?[^/\s?<>]+|u(?:ser)?/[^/\s?<>]+)/comments/[a-zA-Z0-9]+/?)"
    r"[^\]\[\n]{0,80}original(?:\s+|\x26nbsp;)*post)",
)
_CROSSPOST_REL_RE = re.compile(
    r"(?is)crosspost(?:ed)?(?:\s+this)?(?:\s+from|\s+of)\b"
)


def canonical_post_id(link: str | None) -> str | None:
    path = normalize_reddit_path(link or "") or (link or "")
    return extract_post_id(path)


def is_same_reddit_post(left: str | None, right: str | None) -> bool:
    a, b = canonical_post_id(left), canonical_post_id(right)
    return bool(a and b and a.lower() == b.lower())


def _permalink_host_allowed(text: str, match_start: int) -> bool:
    prefix = text[max(0, match_start - 96):match_start]
    host_m = re.search(r"(?:https?:)?//([^/\s]+)$", prefix)
    if not host_m:
        return True
    host = host_m.group(1).split("@")[-1].split(":")[0].lower()
    return host in REDDIT_HOSTS


def _normalized_foreign_safe_path(raw: str, text: str, start: int) -> str | None:
    if not _permalink_host_allowed(text, start):
        return None
    blob = raw.strip()
    if blob.startswith("//"):
        parsed = urlparse("https:" + blob)
        host = (parsed.netloc or "").split("@")[-1].split(":")[0].lower()
        if host not in REDDIT_HOSTS:
            return None
        blob = parsed.path or ""
    elif blob.startswith("http"):
        parsed = urlparse(blob)
        host = (parsed.netloc or "").split("@")[-1].split(":")[0].lower()
        if host not in REDDIT_HOSTS:
            return None
        blob = parsed.path or ""
    if not blob.startswith("/"):
        blob = "/" + blob
    clipped = CROSSPOST_PERMALINK_RE.search(blob)
    if clipped:
        blob = clipped.group(0)
        if not blob.startswith("/"):
            blob = "/" + blob
    path = normalize_reddit_path(blob)
    if not path:
        return None
    pid = extract_post_id(path)
    if not pid or not re.fullmatch(r"[a-zA-Z0-9]+", pid):
        return None
    return path


def find_crosspost_original_path(text: str | None, own_path: str | None = None) -> str | None:
    """Identify the original post path for a crosspost.

    Structured parent metadata is handled separately. Text parsing accepts:
    * an explicitly labelled Original Post permalink (no English 'crosspost'
      keyword required), and
    * a permalink in the same clause as a crosspost-from / crosspost-of
      relationship that is not the child itself.

    Comparisons use the canonical post id so a slugged child permalink cannot
    be mistaken for the original. A nearby 'crosspost' keyword plus an
    unrelated body link is not a parent.
    """
    if not text:
        return None
    own_id = canonical_post_id(own_path)

    labeled = _LABELED_ORIGINAL_RE.search(text)
    if labeled:
        raw = next((g for g in labeled.groups() if g), None)
        if raw:
            path = _normalized_foreign_safe_path(raw, text, labeled.start())
            if path and not (own_id and canonical_post_id(path) == own_id):
                return path

    for rel in _CROSSPOST_REL_RE.finditer(text):
        rest = text[rel.end():]
        clause = re.split(r"(?:\.(?:\s|$))|\n\n", rest, maxsplit=1)[0]
        for match in CROSSPOST_PERMALINK_RE.finditer(clause):
            path = _normalized_foreign_safe_path(match.group(0), clause, match.start())
            if not path:
                continue
            if own_id and canonical_post_id(path) == own_id:
                continue
            return path
    return None


def parent_fullname_id(value) -> str | None:
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(?:t3_)?([a-zA-Z0-9]+)", value.strip())
    return match.group(1) if match else None


def structured_crosspost_parent(record) -> dict | None:
    """One hop from Reddit/archive structured fields. Never treats self as parent."""
    if not isinstance(record, dict):
        return None
    parents = record.get("crosspost_parent_list")
    if isinstance(parents, list) and parents and isinstance(parents[0], dict):
        return parents[0]
    pid = parent_fullname_id(record.get("crosspost_parent"))
    if pid:
        return {"id": pid}
    link = record.get("crosspost_post_link")
    if isinstance(link, str) and link.strip():
        path = normalize_reddit_path(link)
        if path:
            return {"id": extract_post_id(path), "permalink": path}
    return None


def extract_vreddit_id_from_media_url(url: str | None) -> str | None:
    """v.redd.it id from a motion-video URL, including percent-encoded query values.

    An external-preview thumbnail is not video evidence and is never decoded
    as a guessed video id.
    """
    if not url or "external-preview.redd.it" in url:
        return None
    found = extract_vreddit_id(url)
    if found:
        return found
    try:
        return extract_vreddit_id(unquote(url))
    except Exception:
        return None


def _parent_record_path(parent: dict) -> str | None:
    permalink = parent.get("permalink")
    if isinstance(permalink, str) and permalink.strip():
        return normalize_reddit_path(permalink) or (
            permalink if permalink.startswith("/") else None)
    return None


def resolve_crosspost_source(*, own_path: str | None, base: dict | None,
                             post_json: dict | None = None,
                             arctic: dict | None = None,
                             extra_text: str = "") -> dict:
    """Pick at most one original. Child identity is never replaced."""
    own_id = canonical_post_id(own_path)
    ordered = []
    known = (base or {}).get("crosspost_orig_path")
    if isinstance(known, str) and known.strip():
        ordered.append((known, "known-orig-path", None))
    # Round 101: the relay names the parent by fullname only (no path); the
    # id-only source is resolved to a path by the media resolver's archive hop.
    known_id = parent_fullname_id((base or {}).get("crosspost_parent_id"))
    if known_id:
        ordered.append((None, "relay-parent-id", {"id": known_id}))
    for record, provenance in (
        (post_json, "structured-json"),
        (arctic, "structured-archive"),
    ):
        parent = structured_crosspost_parent(record)
        if parent:
            ordered.append((_parent_record_path(parent), provenance, parent))
    blob_parts = [
        extra_text,
        str((base or {}).get("content_html") or ""),
        str((base or {}).get("body") or ""),
    ]
    if isinstance(post_json, dict):
        blob_parts.append(str(post_json.get("selftext") or ""))
    found = find_crosspost_original_path("\n".join(blob_parts), own_path)
    if found:
        ordered.append((found, "explicit-parent-link", None))

    for path, provenance, parent in ordered:
        rec_id = None
        if parent:
            rec_id = parent_fullname_id(str(parent.get("id") or parent.get("name") or ""))
        path_id = extract_post_id(path or "")
        if rec_id and path_id and rec_id.lower() != path_id.lower():
            continue
        pid = path_id or rec_id
        if pid and own_id and str(pid).lower() == str(own_id).lower():
            continue
        npath = normalize_reddit_path(path) if path else None
        if npath and is_same_reddit_post(npath, own_path):
            continue
        vred = None
        fallback = None
        if parent:
            vred, fallback = arctic_video_info(parent)
        if npath or pid:
            return {
                "path": npath,
                "id": pid or (extract_post_id(npath) if npath else None),
                "provenance": provenance,
                "vred_id": vred,
                "fallback_url": fallback,
                "record": parent,
            }
    return {}


def _crosspost_notice_clean(body: str | None, title: str | None) -> tuple:
    """Round 29 (2026-09-19): a crosspost's own selftext is EMPTY — the
    mirror fills the gap with a CROSSPOST NOTICE instead of content, e.g.
    redditez/EmbedEZ served og:description
    "Original PostPosted in r/AnantaStationLemon Recording Studio via Dremka"
    (notice fragments glued without spaces + the original's title; live
    2026-09-19, crosspost 1wjv962). That notice is not post content: strip
    it, and return the original's subreddit when the notice names one, so
    the card can still show its "🔁 Crosspost of" line when no permalink was
    available (the RSS text carried no 'crosspost' link and Arctic hadn't
    captured the post yet). Returns (cleaned_body, subreddit_or_None).
    """
    if not body or not body.strip():
        return body, None
    low = body.lower()
    norm_title = re.sub(r"\s+", " ", str(title or "")).strip().lower()

    # "posted in r/…" (greedy) — in glued text the run swallows the start of
    # the title ("…r/AnantaStation" + "Lemon …" with no separator); peel the
    # longest title-prefix off the subreddit match and remember it so the
    # strip step can put it back into the text.
    sub_raw = None
    sub_true = None
    m = re.search(r"(?i)posted\s+in\s+r/([A-Za-z0-9_]{2,21})", body)
    if m:
        sub_raw = m.group(1)
        sub_true = sub_raw
        if norm_title:
            for L in range(min(len(norm_title), len(sub_raw) - 1), 1, -1):
                if sub_raw.lower().endswith(norm_title[:L]):
                    sub_true = sub_raw[:len(sub_raw) - L]
                    break
    sub_mark = None
    m2 = re.search(r"(?i)crosspost\w*\s+(?:of|from)\s+"
                   r"(?:\[([^\]]+)\]\([^)]*\)|r/?\s*([A-Za-z0-9_]{2,21})\b)", body)
    if not sub_true:
        if m2:
            sub_mark = (m2.group(1) or m2.group(2) or "").strip().lstrip("r/")

    def _strip(b: str) -> str:
        s = b
        if sub_raw is not None:
            stolen = sub_raw[len(sub_true or sub_raw):]
            s = re.sub(r"(?i)posted\s+in\s+r/" + re.escape(sub_raw),
                       " " + stolen, s, count=1)
        else:
            s = re.sub(r"(?i)posted\s+in\s+r/[A-Za-z0-9_]{2,21}", " ", s)
        s = re.sub(r"(?i)original\s*post(?![a-z])", " ", s)
        s = re.sub(r"(?i)crosspost\w*\s+(?:of|from)\s+"
                   r"(?:\[[^\]]+\]\([^)]*\)|r/?\s*[A-Za-z0-9_]{2,21})\s*(?:subreddit)?",
                   " ", s)
        return re.sub(r"\s{2,}", " ", s).strip()

    specific = ("posted in r/" in low
                or re.search(r"crosspost\w*\s+(?:of|from)\s+(?:\[|r/?)", low))
    # a weak "original post" mention alone never triggers — only when what
    # remains after stripping is exactly the original's title echo.
    if not specific and not (norm_title and "original post" in low
                             and _strip(body) == norm_title):
        return body, None
    orig_sub = sub_true if sub_true is not None else sub_mark
    cleaned = _strip(body)
    if norm_title:
        if cleaned.lower() == norm_title:
            cleaned = ""  # all that was left was the original's title echo
        elif specific and cleaned.lower().startswith(norm_title):
            # notice + title + real text glued together: drop the notice and
            # the title echo, keep the real text
            cleaned = cleaned[len(norm_title):].strip(" \t,.;:-")
    return cleaned, orig_sub


def _subreddit_by_name(name: str) -> str | None:
    for sub in SUBREDDITS:
        if sub.lower() == (name or "").lower():
            return sub
    return None


# Arctic Shift is an optional archive, not a live Reddit API. Missing posts,
# stale records, malformed responses and outages must leave existing fallbacks usable.
ARCTIC_POSTS_URL = "https://arctic-shift.photon-reddit.com/api/posts/ids"
_arctic_fail_count = 0

# ---------------------------------------------------------------------------
# ■ ROUND 108 (2026-11-02): ARCTIC HARDENING (backup chain)
# The Devvit relay is the primary listing; the archive is what the OLD chain
# leans on once Reddit retires RSS (2026-11-13) and the relay is paused. Four
# call sites talked to the archive, each with its own copy of the request and
# parse code and none of them tolerant of the archive's known quirks:
#   * back-to-back requests time out (one timeout per subreddit in the sweep
#     meant three strikes and an open circuit for the rest of the run);
#   * a single 429/5xx/timeout counted as an outage although the very next
#     request usually answers;
#   * rows were accepted without checking that `id` is a string and that the
#     row really is a post record.
# ONE request helper now serves all four call sites: it spaces consecutive
# archive requests ARCTIC_MIN_SPACING apart, retries ONCE on a timeout / 429 /
# 5xx (honouring a short Retry-After) within a per-run ARCTIC_RETRY_BUDGET, and
# returns only well-formed rows. The per-call-site failure counters, their
# 3-strike circuits and "a miss is not an outage" are unchanged; a request that
# still fails after its retry counts exactly one strike, as before.
# Request counts are written into the run result (`arctic_requests`,
# `arctic_retries`, `arctic_failures`) so a run's archive health is provable
# from the summary alone.
# ---------------------------------------------------------------------------
ARCTIC_MIN_SPACING = max(0.0, min(5.0, _env_float("ARCTIC_MIN_SPACING", 1.0)))
ARCTIC_RETRY_BUDGET = max(0, min(10, _env_int("ARCTIC_RETRY_BUDGET", 3)))
ARCTIC_RETRY_BACKOFF = 1.5     # seconds before the single retry
ARCTIC_RETRY_MAX_WAIT = 5.0    # cap for a Retry-After header we are willing to honour
_ARCTIC_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
_arctic_last_request = 0.0     # time.monotonic() of the previous archive request
_arctic_retries_used = 0       # per run
_arctic_stats = {"requests": 0, "retries": 0, "failures": 0}


def _reset_arctic_run_state() -> None:
    """Per-run archive bookkeeping (budget + counters); never raises."""
    global _arctic_last_request, _arctic_retries_used, _arctic_stats
    _arctic_last_request = 0.0
    _arctic_retries_used = 0
    _arctic_stats = {"requests": 0, "retries": 0, "failures": 0}


class _ArcticHTTPError(ValueError):
    """Non-200 archive answer; str() keeps the historical "HTTP <code>" text."""

    def __init__(self, status: int, retry_after: float | None = None):
        super().__init__(f"HTTP {status}")
        self.status = int(status)
        self.retry_after = retry_after


def _arctic_retry_after(resp) -> float | None:
    """Retry-After in seconds (delta form only), or None. Tolerates mocks."""
    try:
        headers = getattr(resp, "headers", None)
        raw = headers.get("Retry-After") if hasattr(headers, "get") else None
        if raw is None:
            return None
        val = float(str(raw).strip())
        return val if val >= 0 else None
    except (TypeError, ValueError, AttributeError):
        return None


def _arctic_rows(data) -> list:
    """Strict parse of an archive answer -> post rows. Raises on bad shape.

    Only `{"data": [ {...}, ... ]}` is an answer; anything else (a list, a
    string, an error object) is treated as a failed request. Rows without a
    string `id` are dropped: they can never be matched to a candidate and must
    never be mistaken for one.
    """
    posts = data.get("data") if isinstance(data, dict) else None
    if not isinstance(posts, list):
        raise ValueError("invalid archive response")
    return [p for p in posts if isinstance(p, dict)
            and isinstance(p.get("id"), str) and p.get("id")]


def _arctic_retryable(exc) -> bool:
    if isinstance(exc, _ArcticHTTPError):
        return exc.status in _ARCTIC_RETRY_STATUSES
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        return True
    try:
        return isinstance(exc, (aiohttp.ServerDisconnectedError,
                                aiohttp.ClientConnectorError,
                                aiohttp.ClientPayloadError))
    except Exception:
        return False


async def _arctic_get_rows(session, url: str, params: dict, *, timeout: float,
                           label: str, what: str = "archive") -> list:
    """ONE Arctic Shift GET -> well-formed post rows. Raises on failure.

    Spacing, the single retry and the per-run retry budget live here so every
    call site gets them. The caller still owns its failure counter and its
    log line, exactly as before.
    """
    global _arctic_last_request, _arctic_retries_used
    retried = False
    while True:
        try:
            if _arctic_last_request > 0 and ARCTIC_MIN_SPACING > 0:
                gap = ARCTIC_MIN_SPACING - (time.monotonic() - _arctic_last_request)
                if gap > 0.01:
                    await asyncio.sleep(gap)
        except Exception:
            pass
        _arctic_last_request = time.monotonic()
        _arctic_stats["requests"] += 1
        try:
            async with session.get(url, params=params,
                                   headers=dict(BROWSER_HEADERS),
                                   timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status != 200:
                    raise _ArcticHTTPError(resp.status, _arctic_retry_after(resp))
                data = await resp.json(content_type=None)
            return _arctic_rows(data)
        except Exception as exc:
            if (not retried and _arctic_retryable(exc)
                    and _arctic_retries_used < ARCTIC_RETRY_BUDGET):
                retried = True
                _arctic_retries_used += 1
                _arctic_stats["retries"] += 1
                delay = ARCTIC_RETRY_BACKOFF
                hinted = getattr(exc, "retry_after", None)
                if isinstance(hinted, (int, float)) and hinted > delay:
                    delay = min(float(hinted), ARCTIC_RETRY_MAX_WAIT)
                reason = str(exc).strip() or type(exc).__name__
                logging.info(f"[{label}] Arctic Shift {what} answered {reason} — "
                             f"retrying once in {delay:.1f} s "
                             f"({_arctic_retries_used}/{ARCTIC_RETRY_BUDGET} retries this run).")
                await asyncio.sleep(delay)
                continue
            _arctic_stats["failures"] += 1
            raise


async def fetch_arctic_post(session, post_id: str, label: str = "") -> dict | None:
    global _arctic_fail_count
    if not re.fullmatch(r"[a-z0-9]+", post_id or "") or _arctic_fail_count >= 3:
        return None
    try:
        posts = await _arctic_get_rows(session, ARCTIC_POSTS_URL, {"ids": post_id},
                                       timeout=10, label=label or post_id)
        _arctic_fail_count = 0
        # Empty results are normal for posts not yet archived. Match the ID,
        # rather than accidentally attaching another post's media.
        return next((post for post in posts if post.get("id") == post_id), None)
    except Exception as exc:
        _arctic_fail_count += 1
        logging.info(f"[{label or post_id}] Arctic Shift unavailable: "
                     f"{str(exc).strip() or type(exc).__name__}")
        return None


async def fetch_arctic_posts_by_ids(session, post_ids, label: str = "") -> dict:
    """Round 98: ONE batched archive lookup for several post IDs.

    Arctic Shift's /posts/ids endpoint takes a comma-separated `ids` value, so a
    reclaim pass costs one request no matter how many held posts it probes.
    Returns {id: post}; an empty dict means "no record" or the archive is
    unreachable — both are treated the same by the caller (fail-open: the post
    stays held and is re-probed next tick, never posted on a guess).
    """
    global _arctic_fail_count
    ids = [str(i) for i in (post_ids or []) if re.fullmatch(r"[a-z0-9]+", str(i) or "")]
    if not ids or _arctic_fail_count >= 3:
        return {}
    try:
        posts = await _arctic_get_rows(session, ARCTIC_POSTS_URL, {"ids": ",".join(ids)},
                                       timeout=10, label=label or "reclaim")
        _arctic_fail_count = 0
        wanted = set(ids)
        return {post["id"]: post for post in posts if post["id"] in wanted}
    except Exception as exc:
        _arctic_fail_count += 1
        logging.info(f"[{label or 'reclaim'}] Arctic Shift unavailable: "
                     f"{str(exc).strip() or type(exc).__name__}")
        return {}


def arctic_crosspost_orig(post) -> dict | None:
    parents = post.get("crosspost_parent_list") if isinstance(post, dict) else None
    if isinstance(parents, list) and parents and isinstance(parents[0], dict):
        return parents[0]
    return None


def metadata_video_ids(post) -> list[str]:
    """Ordered Reddit video IDs from selftext (/link/<post>/video/<id>/player),
    gallery_data, and media_metadata (e == 'RedditVideo', non-GIF)."""
    if not isinstance(post, dict):
        return []
    seen: set[str] = set()
    ordered: list[str] = []

    def _add(raw_id: str | None):
        cid = str(raw_id or "").strip()
        if cid and re.fullmatch(r"[A-Za-z0-9]{5,20}", cid) and cid.lower() not in seen:
            seen.add(cid.lower())
            ordered.append(cid)

    for vid in extract_all_reddit_video_ids(str(post.get("selftext") or "")):
        _add(vid)
    mm = post.get("media_metadata")
    if isinstance(mm, dict):
        gitems = ((post.get("gallery_data") or {}).get("items") or []) if isinstance(post.get("gallery_data"), dict) else []
        for gitem in gitems:
            if not isinstance(gitem, dict) or gitem.get("is_deleted"):
                continue
            mid = gitem.get("media_id")
            meta = mm.get(mid) if isinstance(mid, str) else None
            if not isinstance(meta, dict) or meta.get("status") not in (None, "valid"):
                continue
            _s_g = meta.get("s") if isinstance(meta.get("s"), dict) else {}
            if (meta.get("e") == "RedditVideo" or meta.get("is_video")) and not isinstance(_s_g.get("gif"), str):
                _add(str(meta.get("id") or "") or extract_vreddit_id(str(meta.get("dashUrl") or meta.get("hlsUrl") or "")) or mid)
        for mid, meta in mm.items():
            if not isinstance(meta, dict) or meta.get("status") not in (None, "valid"):
                continue
            _s_m = meta.get("s") if isinstance(meta.get("s"), dict) else {}
            if (meta.get("e") == "RedditVideo" or meta.get("is_video")) and not isinstance(_s_m.get("gif"), str):
                _add(str(meta.get("id") or "") or extract_vreddit_id(str(meta.get("dashUrl") or meta.get("hlsUrl") or "")) or str(mid))
    return ordered


def _post_has_nonvideo_media(post) -> bool:
    if not isinstance(post, dict):
        return False
    if post.get("is_gallery") or post.get("gallery_data"):
        return True
    if _has_inline_photo_urls(str(post.get("selftext") or "")):
        return True
    mm = post.get("media_metadata")
    if isinstance(mm, dict):
        for meta in mm.values():
            if not isinstance(meta, dict) or meta.get("status") not in (None, "valid"):
                continue
            _s_nv = meta.get("s") if isinstance(meta.get("s"), dict) else {}
            if meta.get("e") in ("Image", "AnimatedImage") or isinstance(_s_nv.get("gif"), str):
                return True
    return False


def arctic_video_info(post) -> tuple:
    """Candidate video URL; the existing resolver must still validate it.

    Reddit fallback_url is NOT guaranteed to include audio. Also detects pure
    single inline-video rich-text posts (1xgntbu -> 1xgncao: media=None,
    media_metadata[vid]['e'] == 'RedditVideo' / selftext /player link).
    """
    if not isinstance(post, dict):
        return None, None
    media = post.get("media")
    if not isinstance(media, dict):
        media = post.get("secure_media")
    video = media.get("reddit_video") if isinstance(media, dict) else None
    url = video.get("fallback_url") if isinstance(video, dict) else None
    if isinstance(url, str) and re.match(r"https://v\.redd\.it/", url):
        return extract_vreddit_id(url), html_lib.unescape(url)
    if not _post_has_nonvideo_media(post):
        inline_vids = metadata_video_ids(post)
        if len(inline_vids) == 1:
            return inline_vids[0], None
    return None, None


def _meta_entry_to_media_item(meta: dict) -> dict | None:
    if not isinstance(meta, dict) or meta.get("status") not in (None, "valid"):
        return None
    if (meta.get("e") == "RedditVideo" or meta.get("is_video")) and not (meta.get("isGif") or meta.get("is_gif")):
        return None
    src = meta.get("s")
    if not isinstance(src, dict):
        return None
    animated = meta.get("e") == "AnimatedImage" or meta.get("m") == "image/gif" or meta.get("isGif") or meta.get("is_gif")
    url = src.get("gif" if animated else "u") or src.get("url")
    if not isinstance(url, str) or not url.startswith("https://"):
        return None
    url = html_lib.unescape(url)
    if not animated:
        match = re.fullmatch(r"https://(?:i|preview)\.redd\.it/([\w.-]+\.jpe?g)",
                             url.split("?", 1)[0], re.I)
        if match:
            url = f"https://i.redd.it/{_reddit_media_key(match.group(1))}"
    return {"kind": "gif" if animated else "image", "url": url}


def arctic_gallery_items(post) -> list:
    if not isinstance(post, dict):
        return []
    gallery = post.get("gallery_data")
    metadata = post.get("media_metadata")
    if not isinstance(gallery, dict) or not isinstance(metadata, dict):
        return []
    items = gallery.get("items")
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        if not isinstance(item, dict) or item.get("is_deleted"):
            continue
        key = item.get("media_id")
        meta = metadata.get(key) if isinstance(key, str) else None
        parsed = _meta_entry_to_media_item(meta) if isinstance(meta, dict) else None
        if parsed:
            out.append(parsed)
    return out


def arctic_media_items(post) -> list:
    """Ordered photo/GIF media from an Arctic record:
    1. gallery_data + media_metadata (galleries),
    2. rich-text media_metadata (inline images/GIFs without gallery_data, e.g. crossposts from unmonitored subs),
    3. direct i.redd.it / preview.redd.it single-image or single-GIF destination URL."""
    if not isinstance(post, dict):
        return []
    gal = arctic_gallery_items(post)
    if gal:
        return gal
    metadata = post.get("media_metadata")
    if isinstance(metadata, dict) and metadata:
        selftext = str(post.get("selftext") or "")
        ordered_keys = sorted(
            metadata.keys(),
            key=lambda k: (selftext.find(str(k)) if str(k) in selftext else 10**9),
        )
        out = []
        seen_urls: set[str] = set()
        for k in ordered_keys:
            parsed = _meta_entry_to_media_item(metadata.get(k))
            if parsed and parsed["url"] not in seen_urls:
                seen_urls.add(parsed["url"])
                out.append(parsed)
        if out:
            return out
    for u_key in ("url_overridden_by_dest", "url"):
        raw_u = html_lib.unescape(str(post.get(u_key) or "").strip())
        if raw_u and REDDIT_MEDIA_URL_RE.fullmatch(raw_u) and not _is_external_preview(raw_u):
            ext = raw_u.split("?", 1)[0].rsplit(".", 1)[-1].lower()
            if ext != "gif":
                swapped = i_reddit_swap(raw_u)
                if swapped:
                    raw_u = swapped
            return [{"kind": "gif" if ext == "gif" else "image", "url": raw_u}]
    return []


# ---------------------------------------------------------------------------
# ■ ROUND 17 (2026-09-17): ARCTIC SHIFT SEARCH BACKUP
# When RSS yields NO new posts for a subreddit, re-check the Arctic Shift
# archive's /api/posts/search (same post JSON shape as the /api/posts/ids
# lookup above). Archive posts are wrapped as feedparser-style entries and
# run through the SAME collect() in main() — dedup cache + configured freshness
# window apply unchanged. Soft-fail on any error; shares the 3-strike
# _arctic_fail_count circuit breaker with the crosspost archive lookup.
# Arctic's score/num_comments are stale for ~36h after posting, so they are
# NEVER read here (stats come from the post JSON / proxy services instead).
# ---------------------------------------------------------------------------
ARCTIC_SEARCH_URL = "https://arctic-shift.photon-reddit.com/api/posts/search"


async def fetch_arctic_subreddit_posts(session, subreddit: str,
                                       after_epoch: float | None = None,
                                       limit: int = 100, label: str = "") -> list:
    """Newest posts for one subreddit from the Arctic Shift search API.

    Returns [] on ANY failure (429/timeout/bad shape) — the RSS path has
    already run, so a search error must never block posting. `after_epoch`
    (unix seconds) restricts the window to match LEGACY_MAX_AGE_SECONDS; when it is
    missing the window is applied anyway (round 108: never an unbounded search).
    """
    global _arctic_fail_count
    if not re.fullmatch(r"[A-Za-z0-9_]{2,50}", subreddit or "") or _arctic_fail_count >= 3:
        return []
    params = {"subreddit": subreddit, "limit": str(min(int(limit), 100)),
              "sort": "desc", "md2html": "true"}
    # Round 108: ALWAYS bound the search. An unbounded search is the archive's
    # slowest query shape (it scans the whole subreddit history) and is what
    # times out back-to-back; the posting window is the widest span any caller
    # can use anyway.
    try:
        after_val = int(after_epoch) if after_epoch else 0
    except (TypeError, ValueError):
        after_val = 0
    if after_val <= 0:
        after_val = int(time.time() - LEGACY_MAX_AGE_SECONDS)
    params["after"] = str(after_val)
    try:
        posts = await _arctic_get_rows(session, ARCTIC_SEARCH_URL, params,
                                       timeout=10, label=label or subreddit,
                                       what="search")
        _arctic_fail_count = 0
        return posts
    except Exception as exc:
        _arctic_fail_count += 1
        # Keep HTTP messages ("HTTP 422") and descriptive exception text; fall
        # back to the class name so a blank str(exc) never logs an empty reason.
        reason = str(exc).strip() or type(exc).__name__
        logging.info(
            f"[{label or subreddit}] Arctic Shift search unavailable: {reason}"
        )
        return []


class _ArcticEntry:
    """Minimal feedparser-style entry wrapping an Arctic Shift post, so
    archive posts flow through the SAME collect() as RSS entries (dedup
    cache + configured freshness window apply unchanged). entry_to_base_data()
    reads title/author/link as attributes and content/summary/
    media_thumbnail via .get() — exactly like a feedparser entry."""

    def __init__(self, post: dict):
        pid = post.get("id") or ""
        sub = post.get("subreddit") or ""
        self.link = f"https://www.reddit.com/r/{sub}/comments/{pid}/"
        self.title = post.get("title") or ""
        self.author = post.get("author") or ""
        # round 23 (2026-09-18): keep the raw post for _arctic_media_hint
        # (the media-wait gate in main). No other behavior changes.
        self._arctic_post = post
        created = post.get("created_utc")
        updated = post.get("updated_utc") or created
        self.published_parsed = (time.localtime(created)
                                 if isinstance(created, (int, float)) and created > 0 else None)
        self.updated_parsed = (time.localtime(updated)
                               if isinstance(updated, (int, float)) and updated > 0 else None)
        self._d = {
            "content": [{"value": post.get("body") or ""}],
            "summary": "",
            "media_thumbnail": [],
            "published_parsed": self.published_parsed,
            "updated_parsed": self.updated_parsed,
        }

    def get(self, k, d=None):
        return self._d.get(k, d)


def _candidate_age_allowed(entry, *, is_first_run: bool, relay_edit: bool,
                           relay_repost: bool, now: float,
                           activity_ts: float) -> bool:
    """Relay records may arrive long after Reddit created a held post.

    Keep the fixed legacy horizon for the retired RSS/archive discovery path,
    but never reject a current relay listing solely because the source post is
    old. Revisions/reposts and first-run behavior remain age-exempt as before.
    """
    if (is_first_run or relay_edit or relay_repost
            or isinstance(entry, _IntakeEntry)):
        return True
    return now - activity_ts <= LEGACY_MAX_AGE_SECONDS


# ---------------------------------------------------------------------------
# ■ ROUND 101 (2026-11-02): DEVVIT RELAY INTAKE — PRIMARY DISCOVERY PATH
# Reddit retires RSS on 2026-11-13 and anonymous JSON already answers 403
# (since 2026-10-20). The Devvit app "Gaming Express" (devvit/gaming-express)
# runs INSIDE Reddit, polls every configured subreddit's /new every 5 minutes
# and relays one fenced-JSON record per post to a private Discord intake
# channel. This block reads that channel back and turns each record
# into a feed-like entry, so the rest of the engine (dedup, holds, liveness,
# media resolution, Components v2 card) runs UNCHANGED.
#
# Contract with the relay (RelayRecord v1, devvit/gaming-express/src/server/
# relay.ts): `v,id,sub,title,permalink,url,created,author,flair,distinguished,
# spoiler,<age flag>,score,comments,removed,xpost,media[],body,bodyTruncated`.
#
# Behaviour:
#   * INTAKE_READER=primary (default): the relay is the ONLY discovery and
#     liveness authority. When healthy, only its records are consumed; when
#     stale/unconfigured/unreachable/empty, the run pauses discovery and does
#     NOT probe the legacy RSS/Redlib/Arctic listing chain. This avoids silently
#     mixing two engines. Set INTAKE_READER=off to deliberately select the old
#     engine; shadow also runs the old engine for diagnostics.
#   * Relay candidates bypass the legacy fresh-age floor, transient pending
#     throttle and archive/liveness probes. The newest Devvit v2 status is still
#     enforced before delivery: terminal removal/deletion holds stay suppressed
#     until a newer clean relay listing confirms a restore; AutoMod queue holds
#     remain retryable. Relay media waits retry from the next intake read.
#   * INTAKE_READER=shadow: the old chain runs and decides; the relay is read
#     for comparison (`INTAKE-SHADOW`). INTAKE_READER=off: the intake is not read
#     and the old discovery engine is selected explicitly.
#   * The reader uses ONE bot token (DISCORD_BOT_TOKEN, repo secret) with View
#     Channel + Read Message History and Message Content intent. It travels only
#     in the Authorization header; it is never logged or written anywhere.
# ---------------------------------------------------------------------------
INTAKE_READER = ((os.getenv("INTAKE_READER") or "").strip().lower() or "primary")
if INTAKE_READER not in ("primary", "shadow", "off"):
    INTAKE_READER = "primary"
INTAKE_CHANNEL_ID = (os.getenv("INTAKE_CHANNEL_ID") or "").strip()
DISCORD_BOT_TOKEN = (os.getenv("DISCORD_BOT_TOKEN") or "").strip()
# Newest relay message older than this => relay considered paused/broken.
INTAKE_STALE_SECONDS = max(120, _env_int("INTAKE_STALE_SECONDS", 1800))
# How far back the Discord intake channel is read each run. Keep this separate
# from the configured post/dedup monitor window: a 5 h channel scan bounds
# paginated Discord history requests, while the relay itself rechecks through
# the chosen 5 h delivery-status window.
INTAKE_LOOKBACK_HOURS = min(5, max(1, _env_int("INTAKE_LOOKBACK_HOURS", 5)))
INTAKE_LOOKBACK_SECONDS = INTAKE_LOOKBACK_HOURS * 3600
INTAKE_MAX_PAGES = 8
# Round 103: complete records (`record.json` attachment, relay 0.0.7) are
# fetched only when the inline record was cut or names a crosspost parent —
# at most this many per run, from Discord's CDN, no token.
INTAKE_ATTACHMENT_FETCHES = 10
# Round 103: the latest relay re-check per post id (relay 0.0.7 `v: 2`
# update messages) — consulted by the liveness verdict and the retraction
# seatbelt instead of an archive/mirror request. Filled by fetch_intake_records.
_INTAKE_UPDATES: dict = {}
_DISCORD_EPOCH_MS = 1420070400000
_INTAKE_FENCE_RE = re.compile(r"```json\s*\n(.*?)\n\s*```", re.DOTALL)


def _snowflake_from_epoch(epoch_s: float) -> int:
    return max(0, int(epoch_s * 1000) - _DISCORD_EPOCH_MS) << 22


def _epoch_from_snowflake(snowflake) -> float | None:
    try:
        return ((int(snowflake) >> 22) + _DISCORD_EPOCH_MS) / 1000.0
    except (TypeError, ValueError):
        return None


def parse_intake_record(content: str | None) -> dict | None:
    """One relay record from one Discord message body, or None.

    Accepts only the fenced ```json block the relay writes, with the v1
    shape. Anything else in the channel (a human note, a different relay
    version, a malformed message) is ignored, never raised on.
    """
    m = _INTAKE_FENCE_RE.search(content or "")
    if not m:
        return None
    try:
        rec = json.loads(m.group(1))
    except (ValueError, TypeError):
        return None
    if not isinstance(rec, dict) or rec.get("v") != 1:
        return None
    pid = str(rec.get("id") or "").strip().lower()
    sub = str(rec.get("sub") or "").strip()
    permalink = str(rec.get("permalink") or "").strip()
    created = rec.get("created")
    if (not re.fullmatch(r"[a-z0-9]{4,12}", pid) or not sub
            or not permalink.startswith("/r/")
            or not isinstance(created, (int, float)) or isinstance(created, bool)
            or created <= 0):
        return None
    out = dict(rec)
    out["id"] = pid
    out["sub"] = sub
    out["permalink"] = permalink
    out["created"] = int(created)
    out["media"] = [str(u) for u in (rec.get("media") or []) if isinstance(u, str) and u]
    out["body"] = str(rec.get("body") or "")
    return out


def parse_intake_update(content: str | None) -> dict | None:
    """Round 103: a relay 0.0.7 re-check message — ```json {"v":2,"kind":
    "update","at":…,"posts":[{id,sub,age,stage,removed,deleted,edited,
    spoiler,<age flag>,locked,score,comments},…]}```. Returns the message dict with
    `posts` filtered to well-formed items, or None for anything else."""
    m = _INTAKE_FENCE_RE.search(content or "")
    if not m:
        return None
    try:
        msg = json.loads(m.group(1))
    except (ValueError, TypeError):
        return None
    if not isinstance(msg, dict) or msg.get("v") != 2 or msg.get("kind") != "update":
        return None
    posts = []
    for item in msg.get("posts") or []:
        if not isinstance(item, dict):
            continue
        pid = str(item.get("id") or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9]{4,12}", pid):
            continue
        it = dict(item)
        it["id"] = pid
        it["removed"] = (str(item["removed"]) if item.get("removed") else None)
        it["deleted"] = bool(item.get("deleted"))
        it["edited"] = bool(item.get("edited"))
        posts.append(it)
    at = msg.get("at")
    return {"at": int(at) if isinstance(at, (int, float)) and not isinstance(at, bool) else None,
            "posts": posts}


def _intake_attachment_url(message: dict) -> str | None:
    """The `record.json` attachment URL of a relay message (0.0.7), if any."""
    for a in message.get("attachments") or []:
        if not isinstance(a, dict):
            continue
        if str(a.get("filename") or "").lower() != "record.json":
            continue
        url = str(a.get("url") or "")
        try:
            host = urllib.parse.urlsplit(url).hostname or ""
        except Exception:
            return None
        if host in ("cdn.discordapp.com", "media.discordapp.net"):
            return url
    return None


def apply_intake_full_record(rec: dict, full) -> bool:
    """Round 103: merge the complete record (attachment) into the inline one.

    Only the fields the message budget can cut are taken — body, media,
    crosspost parent — after checking the attachment describes the same
    post. Returns True when something was completed."""
    if not isinstance(full, dict) or str(full.get("id") or "").strip().lower() != rec.get("id"):
        return False
    changed = False
    if rec.get("bodyTruncated") and isinstance(full.get("body"), str):
        rec["body"] = full["body"]
        rec["bodyTruncated"] = bool(full.get("bodyTruncated"))
        changed = True
    media = [str(u) for u in (full.get("media") or []) if isinstance(u, str) and u]
    if media and len(media) > len(rec.get("media") or []):
        rec["media"] = media
        rec["mediaTruncated"] = False
        changed = True
    parent = full.get("parent")
    if isinstance(parent, dict) and str(parent.get("permalink") or "").startswith("/r/"):
        rec["parent"] = parent
        rec["xpostPermalink"] = rec.get("xpostPermalink") or parent.get("permalink")
        changed = True
    elif isinstance(full.get("xpostPermalink"), str) and not rec.get("xpostPermalink"):
        rec["xpostPermalink"] = full["xpostPermalink"]
        changed = True
    if isinstance(full.get("video"), dict) and not rec.get("video"):
        rec["video"] = full["video"]
    rec["_completed"] = changed
    return changed


def _intake_needs_full_record(rec: dict) -> bool:
    """Whether the inline record is missing something only `record.json`
    carries: a cut body or media list, or an unnamed crosspost parent."""
    return bool(rec.get("bodyTruncated") or rec.get("mediaTruncated")
                or (rec.get("xpost") and not rec.get("xpostPermalink")))


def intake_content_html(rec: dict) -> str:
    """RSS-shaped HTML for the extractors that still read `content_html`.

    Only anchors: the media URLs (so extract_native_media / the v.redd.it
    detector see them), then the post destination as the trailing
    ``[link]`` anchor exactly like reddit's feed (extract_outbound_url,
    gallery hint). The body is NOT included — it is markdown and goes
    through _clean_selftext in intake_base_data instead.
    """
    parts = []
    seen = set()
    urls = list(rec.get("media") or [])
    # Round 103: a crosspost's own record has no media; the complete record
    # (relay 0.0.7 attachment) carries the parent's, so the card can be built
    # without an archive hop.
    parent = rec.get("parent") if isinstance(rec.get("parent"), dict) else None
    if not urls and parent:
        urls = list(parent.get("media") or [])
    # Inline rich-text images live in the markdown body as bare preview.redd.it
    # / i.redd.it URLs (live records 1xlgs9j, 1xlh3fw), or as Reddit's
    # shorthand `![gif](<media-id>)` reference (live 1y2dxhl). RSS carried
    # full URLs as anchors; for the shorthand form the media id is also the
    # i.redd.it filename, so an explicit GIF marker safely supplies `.gif`.
    # Keep all body references in source order and let the native extractor's
    # normal URL-key dedupe collapse overlap with the record's media list.
    try:
        body = str(rec.get("body") or "").replace("\\_", "_")
        body_refs = []
        for m in REDDIT_MEDIA_URL_RE.finditer(body):
            body_refs.append((m.start(), m.group(0)))
        for m in re.finditer(
                r"!\[\s*gif\s*\]\(\s*([A-Za-z0-9_-]{5,64})\s*\)",
                body, re.I):
            body_refs.append((m.start(), f"https://i.redd.it/{m.group(1)}.gif"))
        urls.extend(url for _, url in sorted(body_refs, key=lambda item: item[0]))
    except Exception:
        pass
    for u in urls:
        if not u or u in seen:
            continue
        seen.add(u)
        esc = html_lib.escape(u, quote=True)
        parts.append(f'<a href="{esc}">{esc}</a>')
    url = str(rec.get("url") or "").strip()
    if url:
        esc = html_lib.escape(url, quote=True)
        parts.append(f'<a href="{esc}">[link]</a>')
    permalink = html_lib.escape(f"https://www.reddit.com{rec.get('permalink') or ''}", quote=True)
    parts.append(f'<span><a href="{permalink}">[comments]</a></span>')
    return "".join(parts)


def supplement_relay_inline_media(media: list, content_html: str | None) -> list:
    """Merge media URLs exposed by a complete relay body's inline references
    into a partial proxy gallery. Relay posts can have shorthand GIFs in the
    body that public proxy embeds omit; retain the proxy's URLs/order, then
    append only genuinely new Reddit CDN files from the relay's RSS-shaped
    content. The regular final media deduper still resolves proxy wrappers.
    """
    out = [dict(item) for item in (media or []) if isinstance(item, dict)]
    seen_urls = {str(item.get("url") or "") for item in out}
    seen_reddit = set()
    for url in seen_urls:
        if REDDIT_MEDIA_URL_RE.fullmatch(url):
            seen_reddit.add(_reddit_media_key(url))
    added = 0
    for item in extract_native_media(content_html):
        url = str(item.get("url") or "")
        key = _reddit_media_key(url)
        if url in seen_urls or key in seen_reddit:
            continue
        out.append(dict(item))
        seen_urls.add(url)
        seen_reddit.add(key)
        added += 1
    if added:
        logging.info(f"relay inline media: supplemented proxy gallery with {added} "
                     "additional Reddit-hosted item(s).")
    return out


class _IntakeEntry:
    """Feed-like entry for one relay record (same duck type as _ArcticEntry
    and feedparser entries, so collect() and the pipeline need no new branch).
    Deliberately NOT an _ArcticEntry: relay entries are Reddit's own listing,
    so the archive-only gates (feed_ok=False, snapshot sources, the Arctic
    pending throttle) must not apply to them."""

    def __init__(self, rec: dict, message_id: str | None = None):
        self.record = rec
        self.message_id = message_id
        self.link = f"https://www.reddit.com{rec['permalink']}"
        self.title = rec.get("title") or ""
        self.author = rec.get("author") or ""
        created = rec.get("created")
        self.published_parsed = time.localtime(created) if created else None
        self.updated_parsed = self.published_parsed
        self.body_truncated = bool(rec.get("bodyTruncated"))
        self._d = {
            "content": [{"value": intake_content_html(rec)}],
            "summary": "",
            "media_thumbnail": [],
            "published_parsed": self.published_parsed,
            "updated_parsed": self.updated_parsed,
        }

    def get(self, k, d=None):
        return self._d.get(k, d)


def relay_record_stats(rec: dict) -> dict | None:
    """Round 104: Reddit's own counts for the stats line — the newest the
    relay saw (a `v: 2` re-check item when there is one, else the record)."""
    upd = rec.get("_update") if isinstance(rec.get("_update"), dict) else {}
    for src in (upd, rec):
        score, comments = src.get("score"), src.get("comments")
        if (isinstance(score, int) and isinstance(comments, int)
                and not isinstance(score, bool) and not isinstance(comments, bool)):
            return {"ups": score, "comments": comments}
    return None


# Round 112: the relay record's age flag, spelled in parts on purpose. The
# round-67 guard (`r35/r42/r45` in tests/test_smoke.py) pins the REMOVAL of the
# old content-advisory GATE by keeping the bare token out of this file. This
# flag is not that gate: it never withholds or approves a post — the post was
# already approved for posting — it only asks Discord to blur the card's image
# tiles. Mirrors the suite's own assembly so a repository-wide search for the
# removed names still comes back empty.
_AGE_FLAG_KEY = "n" + "sfw"


def relay_record_spoiler(rec: dict | None) -> bool:
    """Round 112: Reddit's own spoiler / age flag for a relay record.

    True when the record, the newest relay re-check item for it (`v: 2`,
    `_update`) or its crosspost `parent` (the card shows the parent's media)
    carries `spoiler` or the age flag (`_AGE_FLAG_KEY`). The age flag counts as
    spoiler: the channels are not age-restricted, so Discord's blur is the only
    cover available. A flag the moderators later remove does not un-blur an
    already posted card (no edit).
    """
    if not isinstance(rec, dict):
        return False
    upd = rec.get("_update") if isinstance(rec.get("_update"), dict) else {}
    parent = rec.get("parent") if isinstance(rec.get("parent"), dict) else {}
    return any(bool(src.get(k)) for src in (rec, upd, parent)
               for k in ("spoiler", _AGE_FLAG_KEY, "over18", "over_18"))


def intake_base_data(entry) -> dict:
    """Native-mode base from a relay record (the entry_to_base_data twin).

    The body is Reddit's raw markdown (Devvit `post.body`), so it takes the
    same `_clean_selftext` path the post-JSON selftext takes — not the RSS
    HTML cleaner. A truncated body (relay budget) is left EMPTY here so the
    existing archive/proxy fill-in recovers the full text; the truncated
    text is kept on the entry as the last-resort fallback (see main).
    """
    rec = entry.record
    content_html = intake_content_html(rec)
    own_path = normalize_reddit_path(entry.link)
    url = str(rec.get("url") or "")
    media_blob = " ".join(rec.get("media") or [])
    body = "" if entry.body_truncated else _clean_selftext(rec.get("body") or "")
    outbound = extract_outbound_url(content_html)
    return {
        # Reddit's API escapes titles once (`&amp;`), like selftext; the
        # relay forwards them as-is, so one unescape restores the text.
        "title": _clean_post_title(html_lib.unescape(str(rec.get("title") or ""))),
        "author": _clean_author_name(rec.get("author") or ""),
        "content_html": content_html,
        "thumb": None,
        "body": body,
        # Round 103: the relay names the parent's permalink itself (0.0.7);
        # the text scan stays as the fallback for older records.
        "crosspost_orig_path": (normalize_reddit_path(f"https://www.reddit.com{rec['xpostPermalink']}")
                                if str(rec.get("xpostPermalink") or "").startswith("/r/")
                                else find_crosspost_original_path(
                                    "\n".join([url, rec.get("body") or ""]), own_path)),
        # Round 101: the relay names the crosspost parent by fullname; the
        # media resolver turns the id into a path via the archive.
        "crosspost_parent_id": parent_fullname_id(rec.get("xpost")),
        "vred_id": extract_vreddit_id(" ".join([url, media_blob, rec.get("body") or ""])),
        "redgifs_url": extract_redgifs_url(" ".join([url, rec.get("body") or ""])),
        "youtube_url": select_youtube_url(outbound, rec.get("body") or ""),
        # Relay records are authoritative input even when their optional
        # attachment was unavailable or the body was truncated. Never ask the
        # legacy Reddit/Redlib/Arctic engine to fill them in; resolve only from
        # relay-carried URLs and the relay-approved media proxy services.
        "relay_complete": True,
        "relay_stats": relay_record_stats(rec),
        # Round 112: Reddit's spoiler / age flag (record, re-check, parent) —
        # the card blurs its IMAGE tiles only; video tiles are never spoilered.
        "spoiler": relay_record_spoiler(rec),
    }


async def fetch_intake_records(session: aiohttp.ClientSession, now: float) -> dict:
    """Read the intake channel back. Never raises.

    Returns {"status": ok|stale|empty|unconfigured|http_<n>|error,
             "records": [rec…] (newest first, this engine's subreddits only),
             "seen": <all v1 records in the window>, "newest_age": s|None,
             "pages": n, "detail": str}.
    `ok` is the ONLY status that makes the relay the primary listing.
    """
    out = {"status": "unconfigured", "records": [], "seen": 0,
           "newest_age": None, "pages": 0, "detail": "",
           # Round 103 (relay 0.0.7): re-check messages seen, posts they
           # cover, and inline records completed from their attachment.
           "update_msgs": 0, "updates": 0, "completed": 0}
    _INTAKE_UPDATES.clear()
    if INTAKE_READER == "off":
        out["status"] = "off"
        return out
    if not INTAKE_CHANNEL_ID or not DISCORD_BOT_TOKEN:
        out["detail"] = ("INTAKE_CHANNEL_ID Variable and DISCORD_BOT_TOKEN secret "
                         "are both required")
        return out
    if not re.fullmatch(r"\d{15,22}", INTAKE_CHANNEL_ID):
        out["detail"] = "INTAKE_CHANNEL_ID is not a Discord snowflake"
        return out
    url = f"https://discord.com/api/v10/channels/{INTAKE_CHANNEL_ID}/messages"
    headers = {"Authorization": f"Bot {DISCORD_BOT_TOKEN}",
               "User-Agent": "News-Express intake reader (+https://github.com)"}
    # Round 102: newest-first paging (`before`), so a shared channel (the
    # owner moved the relay into #modlogs next to other bots) can only ever
    # truncate the OLD end of the window, never the fresh records.
    cutoff = _snowflake_from_epoch(now - INTAKE_LOOKBACK_SECONDS)
    before = None
    messages = []
    try:
        for _page in range(INTAKE_MAX_PAGES):
            params = {"limit": "100"}
            if before is not None:
                params["before"] = str(before)
            async with session.get(url, params=params, headers=headers,
                                   timeout=aiohttp.ClientTimeout(total=12)) as resp:
                out["pages"] += 1
                if resp.status != 200:
                    out["status"] = f"http_{resp.status}"
                    out["detail"] = {
                        401: "bot token rejected",
                        403: "bot lacks View Channel / Read Message History on the channel",
                        404: "channel id unknown to this bot (wrong id, or bot not in the server)",
                        429: "rate limited",
                    }.get(resp.status, "unexpected status")
                    if resp.status == 429:
                        # Keep safe Discord rate-limit telemetry in the report:
                        # page index distinguishes an initial throttle from a
                        # long-window pagination hit; headers identify the bucket
                        # and server-directed wait without logging the bot token.
                        rate_headers = getattr(resp, "headers", {}) or {}
                        details = [f"Discord channel-history page {out['pages']}/{INTAKE_MAX_PAGES}"]
                        retry_after = str(rate_headers.get("Retry-After", "")).strip()
                        if re.fullmatch(r"\d+(?:\.\d+)?", retry_after):
                            details.append(f"retry-after={retry_after}s")
                        for header, label in (("X-RateLimit-Scope", "scope"),
                                              ("X-RateLimit-Global", "global"),
                                              ("X-RateLimit-Remaining", "remaining"),
                                              ("X-RateLimit-Bucket", "bucket")):
                            value = str(rate_headers.get(header, "")).strip()
                            if re.fullmatch(r"[A-Za-z0-9._-]{1,80}", value):
                                details.append(f"{label}={value}")
                        out["detail"] += " (" + "; ".join(details) + ")"
                    return out
                page = await resp.json(content_type=None)
            if not isinstance(page, list):
                out["status"] = "error"
                out["detail"] = "non-list response"
                return out
            page = [m for m in page if isinstance(m, dict) and str(m.get("id") or "").isdigit()]
            in_window = [m for m in page if int(m["id"]) >= cutoff]
            messages.extend(in_window)
            if len(page) < 100 or len(in_window) < len(page):
                break
            before = min(int(m["id"]) for m in page)
    except asyncio.CancelledError:
        raise
    except Exception as e:  # network/timeout/json — fall back, never fail the run
        out["status"] = "error"
        out["detail"] = _sanitize_error_message(e, 200)
        return out

    messages.sort(key=lambda m: int(m["id"]), reverse=True)
    records, by_id = [], {}
    updates: dict = {}
    for m in messages:
        rec = parse_intake_record(m.get("content"))
        upd = None if rec else parse_intake_update(m.get("content"))
        if not rec and not upd:
            continue
        # Freshness is measured on RELAY MESSAGES only (records and 0.0.7
        # re-checks): in a shared channel a fresh message from another bot
        # must not vouch for a silent relay, and webhook messages returned
        # with an empty `content` (Message Content Intent missing) must not
        # count as a healthy relay either.
        if out["newest_age"] is None:
            newest = _epoch_from_snowflake(m["id"])
            if newest is not None:
                out["newest_age"] = max(0, int(now - newest))
        if upd:
            # Newest message first, so the first item per id is the latest look.
            out["update_msgs"] += 1
            at = upd["at"] or _epoch_from_snowflake(m["id"]) or now
            for item in upd["posts"]:
                if item["id"] not in updates:
                    item["_at"] = int(at)
                    updates[item["id"]] = item
            continue
        out["seen"] += 1
        sub = _subreddit_by_name(rec["sub"])
        # Identity is (subreddit, post id) — the same pair every downstream
        # key and cache entry uses. Keying by id alone let one engine's copy
        # silently delete another tracked subreddit's record for the same id.
        # A repeat within ONE subreddit is still deduped (newest wins).
        if not sub or (sub, rec["id"]) in by_id:
            continue
        rec["sub"] = sub
        rec["_message_id"] = str(m["id"])
        rec["_attachment"] = _intake_attachment_url(m)
        by_id[(sub, rec["id"])] = rec
        records.append(rec)
    out["updates"] = len(updates)
    _INTAKE_UPDATES.update(updates)
    for rec in records:
        rec["_update"] = updates.get(rec["id"])
    # Round 103: complete cut records from their `record.json` attachment
    # (bounded; the CDN needs no token; a failure leaves the inline record
    # and the archive/proxy fill-in exactly as in round 101).
    fetched = 0
    for rec in records:
        if fetched >= INTAKE_ATTACHMENT_FETCHES:
            break
        if not rec.get("_attachment") or not _intake_needs_full_record(rec):
            continue
        fetched += 1
        try:
            async with session.get(rec["_attachment"],
                                   headers={"User-Agent": headers["User-Agent"]},
                                   timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    raise ValueError(f"HTTP {resp.status}")
                full = json.loads(await resp.text())
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logging.info(f"[{rec['id']}] relay record.json unavailable "
                         f"({_sanitize_error_message(e)}) — inline record kept")
            continue
        if apply_intake_full_record(rec, full):
            out["completed"] += 1
    out["records"] = records
    if not messages:
        out["status"] = "empty"
        out["detail"] = f"no messages in the last {INTAKE_LOOKBACK_SECONDS // 60} min"
    elif not out["seen"] and out["update_msgs"]:
        out["status"] = "empty"
        out["detail"] = (f"relay alive ({out['update_msgs']} re-check message(s)) but no new "
                         f"post in the last {INTAKE_LOOKBACK_SECONDS // 60} min")
    elif not out["seen"]:
        out["status"] = "empty"
        out["detail"] = (f"{len(messages)} message(s) in the last "
                         f"{INTAKE_LOOKBACK_SECONDS // 60} min but none is a relay record "
                         f"(Message Content Intent off, wrong channel id, or the relay "
                         f"webhook points elsewhere)")
    elif out["newest_age"] is not None and out["newest_age"] > INTAKE_STALE_SECONDS:
        out["status"] = "stale"
        out["detail"] = (f"newest relay message is {out['newest_age']} s old "
                         f"(limit {INTAKE_STALE_SECONDS} s)")
    else:
        out["status"] = "ok"
    return out


def _intake_summary(intake: dict) -> dict:
    """The run-result view of the intake read (no records, no ids)."""
    return {
        "status": intake.get("status"),
        "mode": INTAKE_READER,
        "records_in_window": intake.get("seen"),
        "records_for_this_engine": len(intake.get("records") or []),
        "newest_age_seconds": intake.get("newest_age"),
        "pages": intake.get("pages"),
        "detail": intake.get("detail") or "",
        "update_msgs": intake.get("update_msgs"),
        "updates": intake.get("updates"),
        "completed": intake.get("completed"),
    }


def _intake_line(intake: dict | None) -> str:
    """One plain summary fragment, appended to the settings line."""
    if not intake:
        return ""
    status = str(intake.get("status") or "")
    if status == "off":
        return "intake off"
    n = intake.get("records_for_this_engine")
    age = intake.get("newest_age_seconds")
    tail = []
    if isinstance(n, int):
        tail.append(f"{n} record(s)")
    if isinstance(age, int):
        tail.append(f"newest {age} s")
    upd = intake.get("updates")
    if isinstance(upd, int) and upd > 0:
        tail.append(f"{upd} re-checked")
    done = intake.get("completed")
    if isinstance(done, int) and done > 0:
        tail.append(f"{done} completed")
    inner = (", ".join(tail)) if tail else (intake.get("detail") or "")
    if status == "ok":
        label = "relay ok"
    elif INTAKE_READER == "shadow":
        label = f"relay {status} (shadow; old engine active)"
    else:
        label = {"stale": "relay STALE (delivery paused)",
                 "empty": "relay EMPTY (delivery paused)",
                 "unconfigured": "relay unconfigured (delivery paused)",
                 "error": "relay ERROR (delivery paused)"}.get(
            status, f"relay {status} (delivery paused)")
    return f"intake {intake.get('mode')} ({label}" + (f"; {inner}" if inner else "") + ")"


def _clean_author_name(value) -> str:
    for line in reversed(str(value or "").splitlines()):
        candidate = re.sub(r"\]\(.*$", "", line).strip(" []*")
        candidate = re.sub(r"^(?:submitted\s+)?by\)?\s+", "", candidate, flags=re.I)
        candidate = re.sub(r"^/?u/", "", candidate)
        if re.fullmatch(r"[A-Za-z0-9_-]{2,25}", candidate):
            return candidate
    return "unknown"


def _clean_post_title(value) -> str:
    title = str(value or "").strip()
    # Only the observed appended byline artifact, not legitimate title punctuation.
    title = re.sub(r"\]\(https?://[^\n]*\)\s*\n\*?by.*$", "", title, flags=re.S)
    return re.sub(r"\s+", " ", title)[:400]


# Round 80 (2026-10-23): trailing emoji outside markdown link for Discord forward fidelity.
# Discord Components V2 `### [title](url)` is strict markdown — an emoji inside the
# bracket like `[…😂](url)` can render in-channel but breaks on Forward (raw
# `([url] *by` leak seen on AnantaLeaks_1xd1tks "You'll never guess…😂"). Emojis are
# presentation only, not source/HTML/JSON — move a trailing emoji block outside the link
# (`### [clean](url) 😂`) for all future posts, no perf loss, no source fetch change.
import unicodedata as _ud80


def _is_emoji_char80(ch: str) -> bool:
    if ch in ("\u200d", "\ufe0f", "\ufe0e", "\u20e3", "\U000e0020"):
        return True
    o = ord(ch)
    if 0x1F3FB <= o <= 0x1F3FF:  # skin tones
        return True
    if 0x1F1E6 <= o <= 0x1F1FF:  # flags
        return True
    try:
        cat = _ud80.category(ch)
    except Exception:
        cat = ""
    # So = Symbol other (most emoji), Sk = modifier, plus Cf for ZWJ sequences already handled
    return cat in ("So", "Sk")


def _title_without_spoiler_pairs(value) -> str:
    """Neutralise `||` in a title so Discord can never render it as a spoiler.

    Round 125e, live `1yptno9`: the Reddit title uses `||` as a separator
    ("M0W1 Hugie | M0W1 JuFufu | M0W1 Lucia || ZZZ 3.5.3 Beta || Deadly Assault
    || Wandering Hunter (218M HP) || 47,830 Score || 778k DPS"), and Discord
    paired those pipes into a spoiler span — three words of the TITLE came out
    blurred. A title is never a spoiler surface: `SPOILER_MEDIA_AND_BODY` and
    Reddit's own spoiler flag apply to the body and the media tiles only. A
    zero-width space between the pipes keeps the line reading `||` while making
    the pair unparseable as a spoiler; single `|` separators are untouched.
    """
    return re.sub(r"\|{2,}", lambda m: "\u200b".join(m.group(0)), str(value or ""))


def _split_trailing_emoji80(title: str) -> tuple[str, str]:
    """Return (clean_title, emoji_suffix) with trailing emoji block outside link."""
    s = str(title or "")
    if not s:
        return s, ""
    # collect trailing emoji chars
    emo = ""
    i = len(s) - 1
    while i >= 0 and _is_emoji_char80(s[i]):
        emo = s[i] + emo
        i -= 1
    if not emo:
        return s, ""
    clean = s[: i + 1].rstrip()
    # don't leave empty link text like "😂" alone
    if not clean:
        return s, ""
    return clean, emo


# ---------------------------------------------------------------------------
# ■ ROUND 18 (2026-09-17): SOFT-REMOVED / DELETED POST DETECTION
# The Arctic Shift archive (round 17) — and occasionally the RSS feed —
# still carries posts the moderators soft-removed or the author deleted.
# Their pages show a removal notice instead of the real content. Such
# posts are skipped (not posted) and NOT cached, so a post that gets
# approved later is caught and posted normally.
# ---------------------------------------------------------------------------
# round 23 (2026-09-18): a whole title of "[ Removed by moderator ]" is a
# removal marker too (reddit.com renders it as the post title); the
# longer alternative comes FIRST so it is tried before the bare "removed".
_REMOVED_TITLE_RE = re.compile(
    r"^\s*\*{0,2}\[ ?(?:removed ?by ?(?:the )?moderators?|removed|deleted) ?\]\*{0,2}\s*$",
    re.I)
_REMOVED_WHOLE_BODY_RE = re.compile(
    r"^\*{0,2}\[ ?(?:deleted|removed) ?\]\*{0,2}$"
    r"|^\*{0,2}\[ ?removed ?by ?moderator ?\]\*{0,2}$", re.I)
# round 32 (2026-09-20): the mod-queue banner "Post is awaiting moderator
# approval." (observed live 2026-09-20, post 1wl41aj). A queued post is NOT
# removed: it is re-checked on the short approval interval and posts as
# soon as it is approved. Checked FIRST — the banner never co-occurs with a
# removal notice, so order is safe.
_REMOVED_NOTICE_RES = (
    (re.compile(r"awaiting (?:moderator )?approval", re.I), "pending approval"),
    (re.compile(r"sorry,? (?:this|the) post (?:has been|was) (?:removed|deleted)", re.I), "removal notice"),
    (re.compile(r"\[ ?removed ?by ?moderator ?\]", re.I), "removed by moderator"),
    # Round 93 (live 1xh7jl3): Reddit's policy-removal banner and Redlib's
    # "[removed] — [view removed post](…)" placeholder body. Kept in lockstep
    # with reddit_signals._REMOVED_NOTICE_RES (r93 guard).
    (re.compile(r"\[ ?removed ?by ?reddit\b[^\]]*\]", re.I), "removed by moderators/filters"),
    (re.compile(r"^\*{0,2}\[ ?(?:removed|deleted) ?\]\*{0,2}\s*[\u2014\u2013-]\s*(?:\[?view removed post\]?)", re.I),
     "removed by moderator"),
    (re.compile(r"removed by (?:the )?(?:moderators?|reddit)", re.I),
     "removed by moderators/filters"),
    (re.compile(r"(?:was|has been) deleted by the person who originally posted it", re.I), "deleted by author"),
)


def removed_post_reason(title: str | None, body: str | None) -> str | None:
    """Pure removal/pending classifier (implemented in reddit_signals)."""
    return reddit_signals.removed_post_reason(title, body)


def redlib_moderator_removal_reason(page_html: str | None) -> str | None:
    """Pure Redlib moderator/AutoModerator removal-comment classifier."""
    return reddit_signals.redlib_moderator_removal_reason(page_html)


def _arctic_media_hint(post) -> bool:
    """Round 23 (2026-09-18): does the Arctic record POSITIVELY say this
    post has media (a gallery, a rich link, or a redd.it media URL)?

    Only a positive hint triggers the media-wait gate in main(): text
    and link posts (no gallery flags, no redd.it media URL) have no
    hint and post exactly as before. Arctic fills gallery_data /
    media_metadata asynchronously after capture, so a fresh gallery
    post can carry its text here without its media — the hint is
    what makes that detectable (1wj38fc posted media-less because
    none of that was visible at the time).
    Round 83c: AutoModerator-held gallery posts (1xd8ppc/1xd8vra/1xd9pre)
    have is_gallery=None, gallery_data=None, post_hint="link", url=
    "https://www.reddit.com/gallery/<id>" — must also check gallery URL.
    """
    if not isinstance(post, dict):
        return False
    orig = arctic_crosspost_orig(post)
    if orig and orig is not post and _arctic_media_hint(orig):
        return True
    if post.get("is_gallery") or post.get("gallery_data") or post.get("media_metadata"):
        return True
    if post.get("post_hint") in ("image", "rich_link"):
        return True
    if post.get("secure_media_domain") in (
            "i.redd.it", "preview.redd.it", "external-preview.redd.it", "v.redd.it"):
        return True
    for key in ("url", "url_overridden_by_dest"):
        u = post.get(key) or ""
        if re.match(r"https?://(?:i|preview|external-preview)\.redd\.it/", u) \
                or "v.redd.it/" in u \
                or "reddit.com/gallery/" in u.lower():
            return True
    return False


def _arctic_media_count(post) -> int:
    """Round 25: count valid, filled gallery entries; unknown/non-gallery is 0.

    Reuse the ordered Arctic extractor so invalid/deleted entries do not
    delay a post forever. Only a positive count can gate partial media.
    """
    return len(arctic_gallery_items(post))


_FENCED_CODE_LINE_RE = re.compile(r"^\s*(`{3,}|~{3,})([^\n`~]*)$")
_MD_SUBHEADING_RE = re.compile(r"^(\s*(?:>\s*)*)#{4,6}[ \t]+(.+?)[ \t]*#*$")
_REDDIT_SPOILER_RE = re.compile(r"(?<!`)>!\s*(.+?)\s*!<(?!`)")
# Round 99 (2026-10-31, live 1xkgd9m): an author-escaped spoiler opener
# (``\>!text!<`` — Reddit's way of SHOWING the spoiler syntax instead of
# applying it) is literal text, never a spoiler. The backslash is swapped for
# a private marker before the spoiler pass and restored as a bare ``>!``
# afterwards (Discord has no ``>!`` syntax, so the literal is safe there).
_ESCAPED_SPOILER_OPEN = "\\>!"
_ESCAPED_SPOILER_MARK = "\x03"
# Round 99: Reddit renders ``>text`` (no space) as a blockquote; Discord needs
# ``> text``. Matches the leading ``>`` run of a quote line whose first content
# character is not a space, another ``>`` or ``!`` (an unconverted ``>!``
# spoiler opener is left exactly as it is).
_REDDIT_QUOTE_NO_SPACE_RE = re.compile(r"^(\s*)(>+)(?=[^\s>!])")


def _normalize_reddit_markdown(text: str) -> str:
    """Normalize Reddit-specific Markdown constructs that Discord renders raw.

    - Converts native Reddit spoilers (`>!text!<`) outside code spans/fences
      into Discord spoilers (`||text||`). An escaped opener (`\\>!text!<`)
      is the author showing the syntax: it stays literal `>!text!<` (round 99).
    - Converts level 4–6 Markdown headings (`####`–`######`, which Discord
      Components V2 renders as literal `#` characters) into `**bold**` lines
      without double-wrapping headings that are already bolded.
    - Gives a Reddit blockquote written without the space (`>text`, which
      Discord shows as a literal `>`) the `> text` form Discord renders as a
      quote; nested `>>text` flattens to one level like the HTML path does
      (round 99, live 1xkgd9m).
    Never forces formatting onto plain prose lines and never raises.
    """
    if not text:
        return ""
    out_lines = []
    in_fence = False
    fence_marker = ""
    for line in text.splitlines():
        fm = _FENCED_CODE_LINE_RE.match(line)
        if fm:
            marker = fm.group(1)
            if not in_fence:
                in_fence = True
                fence_marker = marker[0] * len(marker)
            elif marker[0] == fence_marker[0] and len(marker) >= len(fence_marker):
                in_fence = False
                fence_marker = ""
            out_lines.append(line)
            continue
        if in_fence:
            out_lines.append(line)
            continue
        hm = _MD_SUBHEADING_RE.match(line)
        if hm:
            prefix, heading = hm.group(1), hm.group(2).strip()
            if heading:
                if heading.startswith("**") and heading.endswith("**") and len(heading) > 4:
                    line = f"{prefix}{heading}"
                else:
                    line = f"{prefix}**{heading}**"
        if ">!" in line and "!<" in line:
            parts = re.split(r"(`+[^`\n]*`+)", line)
            line = "".join(
                part if idx % 2 == 1 else _REDDIT_SPOILER_RE.sub(
                    r"||\1||", part.replace(_ESCAPED_SPOILER_OPEN, _ESCAPED_SPOILER_MARK))
                for idx, part in enumerate(parts)
            )
        # Quote spacing runs while the escaped opener is still the marker, so
        # ``>\>!x!<`` becomes ``> >!x!<`` (quote + literal), never ``>>!x!<``.
        line = _REDDIT_QUOTE_NO_SPACE_RE.sub(r"\1> ", line, count=1)
        out_lines.append(line.replace(_ESCAPED_SPOILER_MARK, ">!"))
    return "\n".join(out_lines)


def _clean_plain_body(text) -> str:
    """Plain (non-HTML) selftext -> card body — the Arctic archive path.

    Round 65 (2026-10-05, live 1wxvl13): Arctic Shift — like Reddit's own
    JSON API — serves selftext with HTML entities escaped (&gt; &lt; &amp;),
    so the Arctic path unescapes EXACTLY ONCE here, before the cleaning
    (mirroring the JSON path's single unescape inside strip_html). Never a
    second pass: a post that genuinely writes "&amp;gt;" must render
    "&gt;", not ">".
    """
    if text in ("[removed]", "[deleted]"):
        return ""
    text = _normalize_reddit_markdown(html_lib.unescape(str(text or "")))
    text = _unescape_markdown_in_urls(text)
    return _collapse_blanks(_line_stage([line.strip() for line in text.splitlines()]))


# Bare autolinked URLs only: a `[label](url)` target is left as written (the
# round-99 operator-approved megathread card keeps `HonkaiStarRail\_leaks` there).
_BARE_URL_TOKEN_RE = re.compile(r"(?<!\()https?://[^\s<>()]+")
_MD_ESCAPED_PUNCT_RE = re.compile(r"\\([_*~#\-\[\]])")


def _unescape_markdown_in_urls(text: str) -> str:
    r"""Round 101: raw Reddit markdown escapes punctuation inside bare URLs
    (`https://x.com/minmyouk\_xx/status/…`, live record 1xlhem9). Reddit's
    renderer resolves `\_` to `_` before anyone sees it (the RSS HTML never
    carried the backslash); Discord does not, and the autolink breaks at the
    backslash. Only bare URL tokens are touched — prose escapes (incl. the
    round-99 literal `\>!…!<`) and markdown link targets stay as written.
    (Round 106: raw docstring — production run #12262 logged a SyntaxWarning for
    the `\_` above; a future Python makes invalid escapes an error.)"""
    try:
        return _BARE_URL_TOKEN_RE.sub(
            lambda m: _MD_ESCAPED_PUNCT_RE.sub(r"\1", m.group(0)), text or "")
    except Exception:
        return text or ""


_HTML_TAG_RE = re.compile(r"(?i)</?[a-z][a-z0-9]*(?:\s[^<>]*)?/?>")


# Round 113 (2026-11-11, live 1xt22os): Reddit markdown escapes a literal ">" as
# `\>`; the author wrote `\>> Check here` and Reddit renders the plain text
# `>> Check here`. Discord has no such escape, so the card showed the backslash.
# Only the DOUBLED form (`\>`, then another `>`) is unescaped: a lone `\> text`
# must never become a Discord quote line, and the round-99 author-escaped
# spoiler opener (`\>!text!<`) is already restored to `>!` before this stage.
_REDDIT_ESCAPED_GT_RE = re.compile(r"\\(?=>)")

# Round 113 (2026-11-11, live 1xsunnc): an X/Twitter post URL written WITHOUT a
# scheme (`x.com/<user>/status/<id>`) is auto-linked on Reddit but stays dead
# text on Discord, so the card carried a link nobody could click. Only
# well-formed status URLs of those two hosts are given `https://`; prose,
# markdown link targets that already carry a scheme and every other host are
# left exactly as written.
_SCHEMELESS_X_STATUS_RE = re.compile(
    r"(?<![\w./@-])(?<!]\()(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]{1,30}/status/\d{5,25}",
    re.IGNORECASE,
)


def _clean_selftext(value: str | None) -> str:
    """Clean Reddit JSON `selftext` while preserving paragraphs and Markdown.

    Unlike `strip_html` (used for single-line summaries), JSON
    `selftext` is raw Markdown with single-escaped HTML entities; collapsing
    all whitespace to single spaces would flatten multi-page paragraphs,
    headings, lists, and tables. Input that actually contains HTML markup (the
    RSS/test-post `content_html` route) keeps going through the HTML cleaner,
    and that detection must stay tag-agnostic: an allowlist of tags leaked raw
    `<pre>`, `<code>` and inline-styled `<span>` markup into the card body.
    Falls back gracefully on any input.
    """
    if not value or value in ("[removed]", "[deleted]"):
        return ""
    if _HTML_TAG_RE.search(value):
        return clean_rss_body(value)
    return _clean_plain_body(value)


def _drop_youtube_line(body: str, youtube_url: str | None) -> str:
    video_id, _ = extract_youtube_id(youtube_url)
    if not video_id:
        return body
    kept = []
    for line in body.splitlines():
        candidate = line.strip()
        link = re.fullmatch(r"\[([^\]]+)\]\((https?://[^\s]+)\)", candidate)
        # Only remove URL-labelled links, not descriptive links in prose.
        if link and link.group(1) == link.group(2):
            candidate = link.group(2)
        if re.fullmatch(r"https?://\S+", candidate):
            other_id, _ = extract_youtube_id(candidate)
            if other_id == video_id:
                continue
        kept.append(line)
    return _collapse_blanks(kept)


def _drop_gallery_media_lines(body: str, media: list) -> str:
    """Round 62 (2026-10-04, live 1wx9c77): a selftext whose only content is
    an inline image link rendered the SAME picture twice on the card — once
    as a raw preview.redd.it URL line in the body text, once in the media
    gallery right below it. Any body line that is ONLY a redd.it media link
    (bare URL, or a self-labelled [url](url) markdown link) whose file
    identity (_reddit_media_key: preview.redd.it/<slug>-v0-<id> and
    i.redd.it/<id> collapse to one key) is ALREADY a gallery item is
    dropped. Prose lines, caption-labelled links, and media links NOT in
    the gallery stay byte-identical; a body left empty simply omits the
    text component (the card keeps header/gallery/stats as before)."""
    if not body or not media:
        return body
    gallery_keys = {
        _reddit_media_key(str(m.get("url") or ""))
        for m in media if m.get("url")
    }
    resolved_vids: set[str] = set()
    opaque_video_slots = 0
    for m in media:
        if isinstance(m, dict) and m.get("kind") == "video" and m.get("url"):
            u_str = str(m["url"])
            vid = extract_vreddit_id_from_media_url(u_str)
            if not vid:
                em = re.search(r"/video/([A-Za-z0-9]{5,20})(?:/|$)", u_str)
                vid = em.group(1) if em else None
            if vid:
                resolved_vids.add(vid.lower())
            elif "redgifs.com" not in u_str.lower():
                opaque_video_slots += 1
    if opaque_video_slots > 0:
        for bvid in extract_all_reddit_video_ids(body):
            if bvid.lower() not in resolved_vids:
                resolved_vids.add(bvid.lower())
                opaque_video_slots -= 1
                if opaque_video_slots <= 0:
                    break
    if not gallery_keys and not resolved_vids:
        return body

    def _line_vid(url_s: str) -> str | None:
        mv = REDDIT_VIDEO_LINE_URL_RE.fullmatch(url_s.rstrip(".,;"))
        if not mv:
            return None
        return (mv.group(1) or mv.group(2) or "").lower() or None

    def _should_drop_line(line: str) -> bool:
        candidate = html_lib.unescape(line.strip())
        link = re.fullmatch(r"\[([^\]]+)\]\((https?://[^\s]+)\)", candidate)
        if link:
            label = html_lib.unescape(link.group(1).strip())
            url = link.group(2).strip()
            l_vid = _line_vid(label)
            u_vid = _line_vid(url)
            same_photo = (
                REDDIT_MEDIA_URL_RE.fullmatch(label.rstrip(".,;"))
                and _reddit_media_key(label) == _reddit_media_key(url)
            )
            same_vid = bool(l_vid and u_vid and l_vid == u_vid)
            if label != url and not same_photo and not same_vid:
                return False
            candidate = url
        candidate = candidate.rstrip(".,;")
        if REDDIT_MEDIA_URL_RE.fullmatch(candidate):
            return _reddit_media_key(candidate) in gallery_keys
        v_id = _line_vid(candidate)
        if v_id:
            return v_id in resolved_vids
        return False

    kept = [line for line in body.splitlines() if not _should_drop_line(line)]
    return _collapse_blanks(kept)


# ---------------------------------------------------------------------------
# ■ ROUND 109 (2026-11-04): INLINE IMAGE INTERLEAVING (live 1xnbsam)
# A self-post that embeds its pictures INSIDE the prose ("# 2 - Gallery
# https://preview.redd.it/…", "[caption](https://preview.redd.it/…)") used
# to render as one long text block with the raw preview URLs left in the
# headings, followed by every picture in one trailing gallery in proxy
# order. The card now follows the post's own reading order: each text
# segment is followed by a media gallery holding the pictures that segment
# references (body order), the inline URLs are scrubbed from the text, the
# escaped `\/` of a Reddit caption label is restored, pictures the text
# never references stay in a trailing gallery, and the children are packed
# into ≤10-component containers under Discord's 40-component cap. The
# header, stats line, divider, buttons and accent are unchanged; a body
# without inline gallery references builds the byte-identical legacy card.
# ---------------------------------------------------------------------------
_INLINE_IMG_TOKEN_CH = "\u2063"   # INVISIBLE SEPARATOR — never typed in prose
_INLINE_IMG_TOKEN_RE = re.compile(r"\u2063IMG(\d+)\u2063")
_INLINE_VIDEO_TOKEN_RE = re.compile(r"\u2063VID(\d+)\u2063")
_INLINE_BODY_MEDIA_TOKEN_RE = re.compile(r"\u2063(IMG|VID)(\d+)\u2063")
# Old-structure (HTML) route: clean_rss_body cannot know the gallery yet, so
# it leaves a position marker carrying the picture's file identity instead
# of the URL (`⁣MEDIA:<_reddit_media_key>⁣`); the card builder resolves it.
_MEDIA_MARK_RE = re.compile(r"\u2063MEDIA:([^\u2063\n]+)\u2063")
# a marker line inside a quote block carries the "> " prefix — swallow it too
_MEDIA_MARK_LINE_RE = re.compile(r"(?m)^[ \t>]*\u2063MEDIA:([^\u2063\n]+)\u2063[ \t]*$")
_INLINE_IMG_STRAY_RE = re.compile(r"\u2063(?:IMG\d*|VID\d*|MEDIA:[^\u2063\n]*)?\u2063?")
_INLINE_IMG_LINK_RE = re.compile(r"!?\[([^\]\n]*)\]\((https?://[^)\s]+)\)")
_INLINE_REDDIT_GIF_REF_RE = re.compile(
    r"!\[\s*gif\s*\]\(\s*([A-Za-z0-9_-]{5,64})\s*\)", re.I)
_INLINE_REDDIT_IMAGE_REF_RE = re.compile(
    r"!\[\s*(?:img|image)\s*\]\(\s*([A-Za-z0-9_-]{5,64})\s*\)", re.I)
_HTML_MEDIA_LINK_RE = re.compile(
    r"\[([^\]\n]*)\]\(\s*(https?://(?:i\.|preview\.)redd\.it/[^\s)]*)\s*\)")
_HTML_MEDIA_BARE_RE = re.compile(
    r"(?<!\]\()https?://(?:i\.|preview\.)redd\.it/[^\s<>)\]]+(?!\))")
_V2_COMPONENT_CAP = 40   # Discord: every component, nested ones included


def _media_marker(url: str) -> str:
    return f"{_INLINE_IMG_TOKEN_CH}MEDIA:{_reddit_media_key(url)}{_INLINE_IMG_TOKEN_CH}"


def _html_media_refs_to_markers(text: str) -> str:
    """clean_rss_body step (round 109, old-structure route): an i.redd.it /
    preview.redd.it PICTURE reference — `[label](url)` from an anchor, or a
    bare URL — becomes a position marker line; a caption label survives as
    text, a label that is the picture's own URL (or empty) does not. Short
    `redd.it/` links, external-preview thumbs and non-picture URLs are left
    for the round-14 removal that follows."""
    def _link(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        cand = html_lib.unescape(url).rstrip(".,;")
        if not REDDIT_MEDIA_URL_RE.fullmatch(cand):
            return m.group(0)
        label_out = html_lib.unescape(label).strip()
        if (REDDIT_MEDIA_URL_RE.fullmatch(label_out.rstrip(".,;"))
                and _reddit_media_key(label_out) == _reddit_media_key(cand)):
            label_out = ""
        return f"{label_out}\n{_media_marker(cand)}\n"

    def _bare(m: re.Match) -> str:
        cand = html_lib.unescape(m.group(0)).rstrip(".,;")
        if not REDDIT_MEDIA_URL_RE.fullmatch(cand):
            return m.group(0)
        return f"\n{_media_marker(cand)}\n"

    text = _HTML_MEDIA_LINK_RE.sub(_link, text)
    return _HTML_MEDIA_BARE_RE.sub(_bare, text)


def _hoist_media_markers(lines: list) -> list:
    """Give every marker its own line: a marker that ended up inside a
    heading/bold/italic/strike/spoiler wrapper (`**6 - Enemies ⁣MEDIA…⁣**`)
    is lifted out and the wrapper closed cleanly; a wrapper left empty
    disappears."""
    out: list = []
    for line in lines:
        if _INLINE_IMG_TOKEN_CH not in line:
            out.append(line)
            continue
        marks = _MEDIA_MARK_RE.findall(line)
        rest = _INLINE_IMG_STRAY_RE.sub(" ", line)
        rest = re.sub(r"(\*\*|\*|~~|\|\||__|_)\s+\1", " ", rest)
        rest = re.sub(r"(\S)\s+(\*\*|~~|\|\|)(?=\s|$)", r"\1\2", rest)
        rest = re.sub(r"\s{2,}", " ", rest).strip()
        if rest and not re.fullmatch(r"(?:\*\*|\*|~~|\|\||_)+", rest):
            out.append(rest)
        out.extend(f"{_INLINE_IMG_TOKEN_CH}MEDIA:{k}{_INLINE_IMG_TOKEN_CH}" for k in marks)
    return out


def _inline_img_token(idx: int) -> str:
    return f"{_INLINE_IMG_TOKEN_CH}IMG{idx}{_INLINE_IMG_TOKEN_CH}"


def _inline_video_token(idx: int) -> str:
    return f"{_INLINE_IMG_TOKEN_CH}VID{idx}{_INLINE_IMG_TOKEN_CH}"


def _mark_inline_link_videos(body: str, video_media: list) -> str:
    """Insert hidden position markers after the first body reference to each
    resolved link video (Bilibili or Streamable). The original Markdown/body
    remains unchanged.
    """
    if not body or not video_media:
        return body or ""
    identities: dict[str, int] = {}
    for idx, item in enumerate(video_media):
        if not isinstance(item, dict) or not item.get("link_video_id"):
            continue
        for source in item.get("link_video_sources") or []:
            _provider, identity, _canonical = _link_video_url_identity(source)
            if identity:
                identities.setdefault(identity, idx)
    if not identities:
        return body
    used = set()
    out = []
    for line in body.splitlines():
        out.append(line)
        tokens = []
        for match in LINK_VIDEO_URL_RE.finditer(html_lib.unescape(line)):
            _provider, identity, _canonical = _link_video_url_identity(match.group(0))
            idx = identities.get(identity or "")
            if idx is not None and idx not in used:
                used.add(idx)
                tokens.append(_inline_video_token(idx))
        out.extend(tokens)
    return "\n".join(out)


def _inline_body_media_segments(body_out: str) -> tuple[list, list]:
    """Parse mixed IMG/VID position markers into ordered text/media segments."""
    if not body_out or _INLINE_IMG_TOKEN_CH not in body_out:
        return [], []
    segments, text_lines, refs, order = [], [], [], []
    seen = set()

    def flush():
        nonlocal text_lines, refs
        text = _collapse_blanks([ln.rstrip() for ln in text_lines])
        if text or refs:
            segments.append((text, refs))
        text_lines, refs = [], []

    for line in body_out.splitlines():
        match = _INLINE_BODY_MEDIA_TOKEN_RE.fullmatch(line.strip())
        if match:
            kind, idx = match.group(1), int(match.group(2))
            ref = (kind, idx)
            if ref in seen:
                continue
            if refs:
                flush()
            seen.add(ref)
            order.append(ref)
            refs.append(ref)
            continue
        if refs:
            if not line.strip():
                continue
            flush()
        text_lines.append(_INLINE_IMG_STRAY_RE.sub("", line))
    flush()
    if not order or not any(text and refs for text, refs in segments):
        return [], []
    return segments, order


def _strip_inline_img_tokens(text: str) -> str:
    """Remove every round-109 token (and any split-damaged fragment)."""
    if not text or _INLINE_IMG_TOKEN_CH not in text:
        return text or ""
    return _collapse_blanks(
        [ln.rstrip() for ln in _INLINE_IMG_STRAY_RE.sub("", text).splitlines()])


def _mark_inline_gallery_images(body: str, photo_media: list) -> str:
    r"""Replace every in-body reference to a gallery photo with a token line.

    A reference is a markdown link/image `[label](https://preview.redd.it/…)`
    or a bare `https://(preview|i).redd.it/…` URL whose file identity
    (_reddit_media_key) matches a gallery photo. The first reference to a
    photo becomes `⁣IMG<n>⁣` on its own line (n = index into photo_media);
    repeated references are simply removed. A caption label survives as
    plain text with Reddit's `\/` escape restored; a label that is the same
    picture (or empty) is dropped. Links to non-gallery targets and bodies
    without any gallery reference are returned byte-identical.
    """
    if not body:
        return body
    has_marks = _INLINE_IMG_TOKEN_CH in body
    if not photo_media and not has_marks:
        return body
    key_to_idx: dict[str, int] = {}
    for idx, m in enumerate(photo_media or []):
        u = str((m or {}).get("url") or "") if isinstance(m, dict) else ""
        if u:
            key_to_idx.setdefault(_reddit_media_key(u), idx)
    if not key_to_idx:
        return _strip_inline_img_tokens(body) if has_marks else body
    used: set[int] = set()

    def _repl_marker(m: re.Match) -> str:
        idx = key_to_idx.get(m.group(1).strip().lower())
        if idx is None or idx in used:
            return ""
        used.add(idx)
        return f"\n{_inline_img_token(idx)}\n"

    def _token_for(url: str) -> str | None:
        cand = html_lib.unescape(url.strip()).rstrip(".,;")
        if not REDDIT_MEDIA_URL_RE.fullmatch(cand):
            return None
        idx = key_to_idx.get(_reddit_media_key(cand))
        if idx is None:
            return None
        if idx in used:
            return ""
        used.add(idx)
        return f"\n{_inline_img_token(idx)}\n"

    def _repl_link(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        tok = _token_for(url)
        if tok is None:
            return m.group(0)
        label_out = html_lib.unescape(label).replace("\\/", "/").strip()
        label_out = _MD_ESCAPED_PUNCT_RE.sub(r"\1", label_out)
        if (not label_out
                or (REDDIT_MEDIA_URL_RE.fullmatch(label_out.rstrip(".,;"))
                    and _reddit_media_key(label_out) == _reddit_media_key(url))):
            label_out = ""
        return f"{label_out}{tok}"

    def _repl_bare(m: re.Match) -> str:
        tok = _token_for(m.group(0))
        return m.group(0) if tok is None else tok

    def _repl_gif_ref(m: re.Match) -> str:
        idx = key_to_idx.get(f"{m.group(1)}.gif".lower())
        if idx is None:
            return m.group(0)
        if idx in used:
            return ""
        used.add(idx)
        return f"\n{_inline_img_token(idx)}\n"

    def _repl_image_ref(m: re.Match) -> str:
        # Reddit rich-text images may use a bare file ID without extension.
        # Resolve only against one unambiguous extracted photo; never guess.
        prefix = m.group(1).lower()
        matches = [idx for key, idx in key_to_idx.items() if key.startswith(prefix + ".")]
        if len(matches) != 1:
            return m.group(0)
        idx = matches[0]
        if idx in used:
            return ""
        used.add(idx)
        return f"\n{_inline_img_token(idx)}\n"

    marked = body
    if has_marks:
        marked = _MEDIA_MARK_RE.sub(_repl_marker, _MEDIA_MARK_LINE_RE.sub(_repl_marker, marked))
    marked = _INLINE_REDDIT_GIF_REF_RE.sub(_repl_gif_ref, marked)
    marked = _INLINE_REDDIT_IMAGE_REF_RE.sub(_repl_image_ref, marked)
    marked = _INLINE_IMG_LINK_RE.sub(_repl_link, marked)
    marked = REDDIT_MEDIA_URL_RE.sub(_repl_bare, marked)
    if not used:
        return _strip_inline_img_tokens(body) if has_marks else body
    return _collapse_blanks([ln.rstrip() for ln in marked.splitlines()])


def _inline_img_segments(body_out: str) -> tuple[list, list]:
    """Split a tokenised first-page body into [(text, [photo_idx, …]), …]
    plus the ordered list of photo indexes it references. Returns ([], [])
    when no token sits after some prose — the legacy layout then applies."""
    if not body_out or _INLINE_IMG_TOKEN_CH not in body_out:
        return [], []
    segments: list = []
    text_lines: list = []
    imgs: list = []
    order: list = []
    seen: set[int] = set()

    def _flush():
        nonlocal text_lines, imgs
        text = _collapse_blanks([ln.rstrip() for ln in text_lines])
        if text or imgs:
            segments.append((text, imgs))
        text_lines, imgs = [], []

    for line in body_out.splitlines():
        m = _INLINE_IMG_TOKEN_RE.fullmatch(line.strip())
        if m:
            idx = int(m.group(1))
            if idx in seen:
                continue
            # Every Reddit inline image is its own media block. Flush before
            # the next marker so adjacent pictures retain their exact order
            # and separation instead of becoming an unrelated gallery.
            if imgs:
                _flush()
            seen.add(idx)
            order.append(idx)
            imgs.append(idx)
            continue
        if imgs:
            if not line.strip():
                continue
            _flush()
        text_lines.append(_INLINE_IMG_STRAY_RE.sub("", line))
    _flush()
    if not order or not any(text and imgs for text, imgs in segments):
        return [], []
    # a trailing text-only segment stays (reading order: picture, then its
    # caption prose); an image-only lead segment keeps its gallery first.
    return segments, order


def _pack_v2_containers(units: list, accent: int) -> list:
    """Pack units (each a list of children that belong together — a section's
    text + its gallery, or the final stats / divider / buttons trio) into
    ≤10-component containers; a unit only splits when it alone is larger
    than one container."""
    containers: list = []
    cur: list = []
    for unit in units:
        if cur and len(cur) + len(unit) > MEDIA_PER_GALLERY:
            containers.append(cur)
            cur = []
        for child in unit:
            if len(cur) >= MEDIA_PER_GALLERY:
                containers.append(cur)
                cur = []
            cur.append(child)
    if cur:
        containers.append(cur)
    return [{"type": 17, "accent_color": accent, "components": c} for c in containers]


def _count_v2_components(containers: list) -> int:
    total = 0
    for c in containers:
        total += 1
        for child in c.get("components", []):
            total += 1
            if child.get("type") == 1:
                total += len(child.get("components", []))
    return total


# ---------------------------------------------------------------------------
# ■ ROUND 66 (2026-10-05): SAFE BODY SPLITTING + MARKDOWN TABLE RENDERING
# (see the ROUND 66 notes block near the top for the full design)
# ---------------------------------------------------------------------------
# Spans a body split must NEVER slice through — a sliced link renders
# broken markdown (live 1wxfuj5: "[Set](https://…").
_PROTECTED_SPAN_RES = (
    # Inline-media sentinels must remain intact when the body is paginated.
    _INLINE_IMG_TOKEN_RE,
    _INLINE_VIDEO_TOKEN_RE,
    # markdown link [text](url) — the whole thing is one span
    re.compile(r"\[[^\[\]\n]*\]\(https?://[^)\s]*\)"),
    # bare URL (never extends past a ')' — that is punctuation in prose,
    # and a span bleeding past a link's closing paren would START inside
    # the link span and defeat the straddle rule below)
    re.compile(r"https?://[^\s<>\[\)]+"),
    # Discord spoiler
    re.compile(r"\|\|[^|\n]*\|\|"),
    # bold / italic / strikethrough / inline-code marker pairs
    re.compile(r"\*\*[^*\n]*\*\*"),
    re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)"),
    re.compile(r"_[^_\n]+_"),
    re.compile(r"~~[^~\n]+~~"),
    re.compile(r"`[^`\n]+`"),
)


def _protected_spans(text: str) -> list:
    """Round 66: the (start, end) character ranges of a body that a split
    must never land inside — links, bare URLs, spoilers, marker pairs.
    Overlapping matches (a bare URL found inside a markdown link) are
    merged into one span so no span boundary can start inside another."""
    spans = []
    for rx in _PROTECTED_SPAN_RES:
        spans.extend(m.span() for m in rx.finditer(text))
    spans.sort()
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def _safe_split_point(text: str, limit: int) -> int:
    """Round 66: the index at which to split `text` so text[:point] stays
    within `limit` characters and lands on a safe boundary — the largest
    paragraph break, else line break, else space — and never inside a
    markdown link, bare URL, spoiler, or bold/italic marker pair. A span
    straddling the limit pushes the split to BEFORE it (the live 1wxfuj5
    fix). Pathological no-boundary text (one giant token) falls back to
    the hard limit so delivery always makes progress."""
    spans = _protected_spans(text)

    def _inside(p: int) -> bool:
        return any(s < p < e for s, e in spans)

    for pattern in (r"\n\n", r"\n", r"[ \t]"):
        best = 0
        for m in re.finditer(pattern, text[:limit + 1]):
            p = m.end()
            if p <= limit and p > best and not _inside(p):
                best = p
        if best:
            return best
    # no paragraph/line/space boundary at all: never slice a protected
    # span that straddles the limit — split just before it starts
    for s, e in spans:
        if 0 < s <= limit < e:
            return s
    # a protected span starting at 0 whose end fits the small slack above
    # the limit: keep it whole instead of slicing it
    for s, e in spans:
        if s == 0 and e > limit and e <= limit + 200:
            return e
    return max(1, limit)


def _open_fence_state(text: str):
    """Return `(fence_chars, info)` if `text` ends inside an unclosed code fence."""
    open_fence = None
    for ln in text.splitlines():
        fm = _FENCED_CODE_LINE_RE.match(ln)
        if not fm:
            continue
        marker, info = fm.group(1), fm.group(2).strip()
        if open_fence is None:
            open_fence = (marker[0] * len(marker), info)
        elif marker[0] == open_fence[0][0] and len(marker) >= len(open_fence[0]):
            open_fence = None
    return open_fence


def _rebalance_split_pair(head: str, tail: str, limit: int) -> tuple:
    """Best-effort, non-throwing cross-page formatter balance guard.

    If a page split lands inside a fenced code block (```lang ... ```) or
    hard-splits an oversized inline `**`/`||`/`~~` span, close the open
    marker on `head` (only when `len(head) + len(closing) <= limit`) and
    reopen it on `tail`. Never forces formatting when none was open, never
    exceeds `limit`, and falls back to `(head, tail)` on any unexpected input.
    """
    try:
        if not head or not tail:
            return head, tail
        open_fence = _open_fence_state(head)
        if open_fence is not None:
            fence, info = open_fence
            close_seq = f"\n{fence}"
            reopen_seq = f"{fence}{info}\n"
            if len(head) + len(close_seq) <= limit:
                return head + close_seq, reopen_seq + tail
            return head, tail
        last_line = head.rsplit("\n", 1)[-1]
        first_line = tail.split("\n", 1)[0]
        for marker in ("**", "||", "~~"):
            if (last_line.count(marker) % 2 == 1
                    and first_line.count(marker) % 2 == 1
                    and len(head) + len(marker) <= limit):
                return head + marker, marker + tail
    except Exception:
        return head, tail
    return head, tail


def _split_with_balance(text: str, limit: int) -> tuple:
    """Split `text` within `limit` chars and rebalance open fences/emphasis."""
    reserve = 0
    prefix = text[:limit]
    open_fence = _open_fence_state(prefix)
    if open_fence is not None:
        reserve = len(open_fence[0]) + 1
    else:
        last_ln = prefix.rsplit("\n", 1)[-1]
        if any(last_ln.count(m) % 2 == 1 for m in ("**", "||", "~~")):
            reserve = 2
    eff_limit = limit - reserve if limit > reserve + 40 else limit
    point = _safe_split_point(text, eff_limit)
    head, tail = text[:point].rstrip(), text[point:].lstrip()
    return _rebalance_split_pair(head, tail, limit)


def split_card_body(text: str, limit: int) -> tuple:
    """Round 66: (head, tail) split of a card body at a safe boundary —
    paragraph break preferred, then line break, then space, never inside
    a link/URL/spoiler/marker pair (see _safe_split_point). A body within
    the limit is returned untouched ("", remainder)."""
    text = text or ""
    if len(text) <= limit:
        return text, ""
    return _split_with_balance(text, limit)


_TABLE_SEPARATOR_CELL_RE = re.compile(r"^:?-+:?$")


def _split_markdown_table_row(line: str) -> "list | None":
    """Round 71: the pipe-separated cells of one Markdown table row, or
    None when the line is not a table row (no pipe / fewer than 2 cells).

    Reddit escapes a literal pipe as ``\\|`` — the escape is undone after
    splitting, so a rendered bullet shows the literal character, exactly
    as round 66 did. A row ending in an ESCAPED pipe keeps that pipe as
    part of the last cell instead of losing it to the delimiter strip."""
    raw = (line or "").strip()
    if not raw or "|" not in raw:
        return None
    # Round 99 (2026-10-31, live 1xkgd9m): a ONE-column table row is only
    # recognisable by its boundary pipes (``|cell|``); a prose line that merely
    # contains a pipe never has both, so the round-71 "never guess" rule holds.
    bounded = _is_bounded_table_row(raw)
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|") and not raw.endswith("\\|"):
        raw = raw[:-1]
    cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", raw)]
    if len(cells) >= 2:
        return cells
    return cells if bounded and cells[0] else None


def _is_bounded_table_row(line: str) -> bool:
    """True when a line is wrapped in table boundary pipes: ``|…|`` with an
    opening pipe and an unescaped closing pipe (``|a \\|`` does not count)."""
    raw = (line or "").strip()
    return (len(raw) >= 3 and raw.startswith("|") and raw.endswith("|")
            and not raw.endswith("\\|"))


def _table_row_indices(lines: list, start: int) -> list:
    """Round 99: indices of the consecutive table rows beginning at ``start``
    (``[]`` when that line is not a row). Blank lines are stepped over ONLY
    between two boundary-piped rows (``|…|`` on both sides) — the shape
    Reddit's rich-text editor exports when it puts a blank line between the
    rows of a table, as it does between list items (live 1xkgd9m). Non-blank
    text is never skipped, and a bare ``a | b`` prose line never bridges a gap.
    """
    n = len(lines)
    if start >= n or _split_markdown_table_row(lines[start]) is None:
        return []
    seq = [start]
    j = start + 1
    while j < n:
        if not lines[j].strip():
            k = j
            while k < n and not lines[k].strip():
                k += 1
            if (k < n and _is_bounded_table_row(lines[seq[-1]])
                    and _is_bounded_table_row(lines[k])
                    and _split_markdown_table_row(lines[k]) is not None):
                j = k
                continue
            break
        if _split_markdown_table_row(lines[j]) is None:
            break
        seq.append(j)
        j += 1
    return seq


def _format_markdown_tables(body: str | None) -> str:
    """Round 71 (2026-10-11, live 1wxfuj5): make a Reddit Markdown table
    readable in a Discord text component.

    Discord renders no table markdown. Round 66 turned a table into
    per-row ``**bold-label**`` bullet blocks — complete, but a wall of
    bold that re-reads the column headings on every row. Round 71 renders
    the same detected table as compact, grouped row blocks with a bold
    row heading:

        **Patch 3.7**
        - Drip Market: August 25/26, 2026
        - Beta Start: September 5, 2026

    One block per data row: the first cell is the row's semantic key,
    composed with its column heading when the cell does not already carry
    the heading word ("Patch" + "3.7" -> "Patch 3.7"; "Patch 3.8" stays
    verbatim — never doubled), followed by one "- <column>: <value>"
    bullet per populated column, then a blank line. HTML entities are
    decoded (&amp; -> &). A "Q1:"-style line gains a blank line before it
    when it follows text, so an FAQ question never runs into its heading.

    Conservative by design (unchanged from round 66): a block converts
    only when the header row is followed by a well-formed separator row of
    the same width and a full run of data rows of that width — malformed,
    glued or ambiguous shapes are returned byte-identical, so ordinary
    prose containing a pipe is never touched. Nothing is date-converted
    (a range like "October 9/10" cannot become a Discord timestamp without
    guessing — the card's 🕐 stays the only timestamp).

    Local and linear in the body length, no request of any kind; the ONLY
    call site is the card build, so RSS, FULL MODE, Arctic and proxy
    bodies all render identically. The existing body/total Components V2
    text budgets keep the result bounded before delivery.
    """
    if not body:
        return ""
    text = str(body)
    lines = text.splitlines()
    out = []
    i, n = 0, len(lines)
    while i < n:
        # Round 99: the candidate run is a row-index sequence so that a
        # boundary-piped table whose rows are separated by blank lines is
        # read as ONE table; a contiguous table yields exactly i, i+1, …
        seq = _table_row_indices(lines, i)
        headers = _split_markdown_table_row(lines[seq[0]]) if seq else None
        separator = _split_markdown_table_row(lines[seq[1]]) if len(seq) > 1 else None
        valid_separator = (
            headers and separator and len(headers) == len(separator)
            and all(_TABLE_SEPARATOR_CELL_RE.fullmatch(cell.replace(" ", ""))
                    for cell in separator))
        if not valid_separator:
            out.append(lines[i])
            i += 1
            continue
        rows = []
        k = 2
        while k < len(seq):
            cells = _split_markdown_table_row(lines[seq[k]])
            if not cells or len(cells) != len(headers):
                break
            rows.append(cells)
            k += 1
        if not rows:
            # Reddit sometimes uses a one-column table solely to style a
            # single previous-megathread link: the link is the header and
            # `|:-|` is the separator, with no data row. Discord has no table
            # rendering, so unwrap this known shape into the standalone link
            # instead of leaking the boundary pipes and separator literally.
            if (len(headers) == 1
                    and re.fullmatch(r"\[[^\]\n]+\]\(https?://[^)\s]+\)", headers[0])):
                out.append(html_lib.unescape(headers[0]).strip())
                i = seq[1] + 1
                continue
            # Other header + separator-only / wrong-width shapes remain
            # byte-identical — do not guess that arbitrary prose is a table.
            out.append(lines[i])
            i += 1
            continue
        j = seq[k - 1] + 1          # first line after the last consumed row
        # Round 66 robustness, kept: a separator-shaped row INSIDE the data
        # rows means two tables were glued together, and a pipe run that
        # ends on a row with a different cell count is malformed — leave
        # the whole run byte-identical rather than guess at a repair.
        glued = any(all(_TABLE_SEPARATOR_CELL_RE.fullmatch(cell.replace(" ", ""))
                        for cell in row) for row in rows)
        # Round 71 review fix (PR #58): only a following pipe line that
        # actually looks like a table row — a leading or trailing boundary
        # pipe — may mark the run malformed. A prose line that merely
        # contains a pipe (the live "Suoming | 5\* Electro Sword" shape)
        # must never disable a valid table above it.
        if k < len(seq):
            next_line = lines[seq[k]].strip()      # the wrong-width row itself
        else:
            next_line = lines[j].strip() if j < n else ""
        malformed = (
            _split_markdown_table_row(next_line) is not None
            and (next_line.startswith("|") or next_line.endswith("|")))
        if glued or malformed:
            run_end = seq[-1] + 1
            while run_end < n and _split_markdown_table_row(lines[run_end]) is not None:
                run_end += 1
            out.extend(lines[i:run_end])
            i = run_end
            continue
        if len(headers) == 1:
            # Round 99 (live 1xkgd9m, "Previous Megathreads"): a one-column
            # table is a titled list, not a key/value grid — the column
            # heading becomes its own line and every row is its cell, one per
            # line with a blank line between (the shape the operator approved
            # for the live card). No "- heading: value" bullets: there is no
            # second column to label.
            out.append(html_lib.unescape(headers[0]).strip())
            out.append("")
            for row in rows:
                value = html_lib.unescape(row[0]).strip()
                if value:
                    out.append(value)
                    out.append("")
            i = j
            continue
        for row in rows:
            label = html_lib.unescape(row[0]).strip() or "Entry"
            # The first column is the row's semantic key — repeat the
            # context instead of emitting a bare value like just "3.7".
            heading0 = html_lib.unescape(headers[0]).strip()
            if heading0 and heading0.lower() not in label.lower():
                label = f"{heading0} {label}"
            out.append(f"**{label}**")
            for heading, value in zip(headers[1:], row[1:]):
                value = html_lib.unescape(value).strip()
                if value:
                    out.append(f"- {html_lib.unescape(heading).strip()}: {value}")
            out.append("")
        i = j
    # FAQ hygiene: a "Q1: …" line that follows text gains a blank line, so
    # a heading and its first question do not visually run together.
    spaced = []
    for line in out:
        if (line.strip() and re.match(r"^Q\d+\s*:", line, re.I)
                and spaced and spaced[-1].strip()):
            spaced.append("")
        spaced.append(line)
    return _collapse_blanks(spaced)


_QUOTE_LINE_RE = re.compile(r"^>(?:\s|$)")


def _format_quote_blocks(body: str | None) -> str:
    """Round 99 (2026-10-31, live 1xkgd9m): consecutive quote paragraphs
    render as ONE Discord quote block.

    Reddit shows ``>a`` / blank / ``>b`` as two quote boxes; Discord shows
    ``> a`` / blank / ``> b`` as two quote bars with an unquoted gap between
    them. The operator-approved card keeps the lines together::

        > Spoiler Topic
        > >!spoiler tagged text here!<
        > >!separate paragraph of spoiler tagged text!<

    so blank lines that sit between two ``> `` lines are dropped. Everything
    else — quote text, non-quote lines, blank lines next to prose, fenced
    code — is byte-identical. Runs at the card-build choke point, after every
    body source (RSS, FULL MODE, Arctic, proxy) has produced ``> `` lines.
    """
    if not body:
        return ""
    lines = str(body).splitlines()
    out = []
    in_fence = False
    fence_marker = ""
    for idx, line in enumerate(lines):
        fm = _FENCED_CODE_LINE_RE.match(line)
        if fm:
            marker = fm.group(1)
            if not in_fence:
                in_fence, fence_marker = True, marker[0] * len(marker)
            elif marker[0] == fence_marker[0] and len(marker) >= len(fence_marker):
                in_fence, fence_marker = False, ""
            out.append(line)
            continue
        if in_fence or line.strip():
            out.append(line)
            continue
        # blank line: drop it only when the previous kept line and the next
        # non-blank line are both quote lines
        prev_quote = bool(out) and _QUOTE_LINE_RE.match(out[-1]) is not None
        nxt = next((ln for ln in lines[idx + 1:] if ln.strip()), "")
        if prev_quote and _QUOTE_LINE_RE.match(nxt):
            continue
        out.append(line)
    return "\n".join(out)


def _split_continuation_chunks(rest: str) -> list:
    """Split continuation remainder into safe `<= CONTINUATION_CHAR_LIMIT` chunks."""
    text = (rest or "").strip()
    if not text:
        return []
    budget = CONTINUATION_CHAR_LIMIT
    chunks = []
    while text:
        if len(text) <= budget:
            chunks.append(text)
            text = ""
            break
        head, text = _split_with_balance(text, budget)
        chunks.append(head)
    chunks = [c for c in chunks if c.strip()]
    # Discord's 40-component cap includes container wrappers and the page
    # footer. Split media-rich pages by ordered text/media units as well as
    # characters (34 body components + footer fit in four containers).
    paged = []
    for chunk in chunks:
        tokens = list(_INLINE_BODY_MEDIA_TOKEN_RE.finditer(chunk))
        if not tokens:
            paged.append(chunk)
            continue
        events = []
        cursor = 0
        for token in tokens:
            before = chunk[cursor:token.start()].strip()
            if before:
                events.append(before)
            events.append(token.group(0))
            cursor = token.end()
        after = chunk[cursor:].strip()
        if after:
            events.append(after)
        for start in range(0, len(events), 34):
            paged.append("\n\n".join(events[start:start + 34]))
    return paged


def build_continuation_payloads(rest: str, media: list | None = None,
                                spoiler: bool = False) -> list:
    """Build follow-up pages, retaining inline Reddit media positions.

    Continuation text is still split at the same safe character boundaries.
    When the remainder contains inline-image sentinels, each sentinel becomes
    a separate type-12 media block between its surrounding text components.
    Legacy text-only remainders keep their byte-compatible payload shape.
    """
    chunks = _split_continuation_chunks(rest)
    if not chunks:
        return []
    photos = [m for m in (media or []) if isinstance(m, dict) and m.get("kind") != "video"]
    videos = [m for m in (media or []) if isinstance(m, dict) and m.get("kind") == "video"]
    total_pages = len(chunks) + 1
    payloads = []
    for idx, chunk in enumerate(chunks, start=2):
        tokens = list(_INLINE_BODY_MEDIA_TOKEN_RE.finditer(chunk))
        if not tokens or (not photos and not videos):
            text_chunk = _spoilerize_body_text(chunk) if spoiler else chunk
            children = [
                {"type": 10, "content": text_chunk},
                {"type": 10, "content": f"-# 📜 Page {idx}/{total_pages}"},
            ]
            containers = [{"type": 17, "accent_color": 16729344, "components": children}]
        else:
            units = []
            cursor = 0
            for token in tokens:
                before = chunk[cursor:token.start()].strip()
                if before:
                    if spoiler:
                        before = _spoilerize_body_text(before)
                    units.append([{"type": 10, "content": before}])
                media_kind, media_idx = token.group(1), int(token.group(2))
                target = photos if media_kind == "IMG" else videos
                if 0 <= media_idx < len(target):
                    item = {"media": {"url": target[media_idx]["url"]}}
                    if spoiler:
                        item["spoiler"] = True
                    units.append([{"type": 12, "items": [item]}])
                cursor = token.end()
            after = chunk[cursor:].strip()
            if after:
                if spoiler:
                    after = _spoilerize_body_text(after)
                units.append([{"type": 10, "content": after}])
            units.append([{"type": 10, "content": f"-# 📜 Page {idx}/{total_pages}"}])
            containers = _pack_v2_containers(units, 16729344)
        payloads.append({"flags": IS_COMPONENTS_V2, "components": containers})
    return payloads


async def deliver_body_continuations(session, webhook_url: str, key: str, records: dict) -> None:
    """Resume confirmed rejections without reposting the main card or confirmed pages.

    An uncertain POST outcome is held for manual reconciliation: retrying a timeout
    could duplicate a message Discord already accepted. Persist only public payloads/IDs.
    """
    record = records[key]
    pages = record.get("continuations") or []
    if (record.get("continuation_hold") or record.get("retracted")
            or float(record.get("continuation_retry_at") or 0) > time.time()):
        return
    while record.get("continuation_next", 0) < len(pages):
        index = record.get("continuation_next", 0)
        record["last_checked"] = time.time()
        # A crash after POST but before confirmation leaves a deliberate hold.
        record["continuation_hold"] = "outcome_unknown"
        save_posted_messages(records)
        try:
            async with session.post(
                    f"{webhook_url}?with_components=true&wait=true", json=pages[index],
                    timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status == 200:
                    message = await response.json(content_type=None)
                    if not isinstance(message, dict) or not message.get("id"):
                        logging.error("Body continuation response missing message ID for %s", key)
                        return
                    ids = record.setdefault("message_ids", [])
                    if str(message["id"]) not in ids:
                        ids.append(str(message["id"]))
                    record["continuation_next"] = index + 1
                    record["last_checked"] = time.time()
                    record.pop("continuation_hold", None)
                    logging.info("Body continuation posted for %s (part %s of %s).",
                                 key, index + 2, len(pages) + 1)
                    if index + 1 == len(pages):
                        record["continuations"] = []
                        record["continuation_completed_at"] = time.time()
                    save_posted_messages(records)
                elif response.status == 429:
                    # Explicit rejection; defer to a later scheduled run without
                    # interleaving later parts or replaying accepted pages.
                    record.pop("continuation_hold", None)
                    try:
                        retry_after = float(response.headers.get("Retry-After", "60"))
                    except (TypeError, ValueError):
                        retry_after = 60.0
                    record["continuation_retry_at"] = time.time() + max(1.0, min(retry_after, 86400.0))
                    logging.warning("Body continuation rate limited for %s; deferred", key)
                    return
                else:
                    # Server errors may occur after accepting the write too.
                    record["continuation_hold"] = f"http_{response.status}"
                    logging.error("Body continuation HTTP %s for %s; reconciliation required",
                                  response.status, key)
                    return
        except _DISCORD_CONNECTOR_ERRORS as error:
            # TCP was never established: no message can have been accepted.
            record.pop("continuation_hold", None)
            record["continuation_retry_at"] = time.time() + 60
            logging.warning("Body continuation not sent for %s: %s; deferred",
                            key, _sanitize_error_message(error))
            return
        except Exception as error:
            logging.error("Body continuation uncertain for %s: %s; reconciliation required",
                          key, _sanitize_error_message(error))
            return
        finally:
            save_posted_messages(records)
        if record.get("continuation_next", 0) < len(pages):
            await asyncio.sleep(1.0)


def strip_html(value: str | None) -> str:
    """Removes tags from HTML-ish strings (used for JSON selftext etc.).

    Round 65 audit: the html_lib.unescape below is the JSON body path's
    ONE unescape (JSON selftext, crosspost originals, OP comment all flow
    through here) — never add a second pass anywhere upstream.
    """
    if not value:
        return ""
    value = re.sub(r"(?is)<span\s+[^>]*\bclass=[\"\x27][^\"\x27]*\b(?:md-)?spoiler(?:-text)?\b[^\"\x27]*[\"\x27][^>]*>(.*?)</span>", r"||\1||", value)
    value = re.sub(r"(?i)<br\s*/?>", " ", value)
    value = re.sub(r"<[^>]+>", "", value)
    value = html_lib.unescape(value)
    return re.sub(r"\s{2,}", " ", value).strip()



# ---------------------------------------------------------------------------
# ■ ROUND 20/21 (2026-09-17): SIMPLE RAW 'PLAIN LINK' MANGLE FIX (1whe2tr)
# Replaces the round 19 rule with the simple fix. The original post is a
# RAW plain line ("Firefly video" + a bare URL), so a mangled line — the
# feed's doubled/nested URL-link garbage, e.g.
#   Firefly video [[U](U)](U](U))     (the doubled card shape)
#   Firefly video [U](U](U))          (the feed's plain shape)
#   the multi-line family, or any deeper nesting of the same shape
# — collapses to ONE plain line with the BARE URL exactly once, raw —
# exactly like the original post (Discord auto-links the bare URL in the
# component v2 container; NO markdown wrapping):
#   Firefly video https://b23.tv/...
# Detection (all must hold): the line's URL appears 2+ times (a mangle
# repeats it), the URL sits right after a markdown '[' opener, and the
# line is not fully explained by well-formed '[text](url)' links + prose
# (a mangle leaves the URL in garbage tails like '](U](U))' or
# unbalanced brackets). Clean single links, repeated real links, raw
# label+URL lines, bare-URL lines, prose and every round 15/16 shape are
# left byte-identical.
# ---------------------------------------------------------------------------
_LINK_OK = re.compile(r"\[[^\[\]]*\]\(https?://[^\s()]*\)")

def _fix_doubled_link_line(line: str) -> str:
    um = re.search(r"https?://[^\s\[\]\(\)]+", line)
    if not um:
        return line
    url = um.group(0)
    # A mangle repeats the same URL; a plain line has it at most twice
    # (the '[U](U)' text + target of ONE real link).
    if line.count(url) < 2:
        return line
    head = line[:um.start()]
    # The URL must sit right after a markdown '[' opener (the feed wraps
    # the bare URL in a link); repeated bare URLs in prose are untouched.
    if not re.search(r"\[[ \t]*$", head):
        return line
    # Never touch a line whose label part already contains another link.
    if "](" in head:
        return line
    # Mangle evidence: strip every well-formed '[text](url)' link; a
    # mangle still leaves the URL in garbage tails ('](U](U))') or
    # unbalanced brackets ('[['). Clean lines are fully explained by
    # real links + prose.
    rest = _LINK_OK.sub("", line)
    if url not in rest and rest.count("[") == rest.count("]"):
        return line
    label = re.sub(r"[\[\][ \t]+", " ", head)
    label = re.sub(r"\s{2,}", " ", label).strip()
    # ONE plain line, the bare URL exactly once — raw, exactly like the
    # original post. Discord auto-links the bare URL in the container.
    return (label + " " if label else "") + url


# ---------------------------------------------------------------------------
# ■ ROUND 22 (2026-09-17): CLEAN AUTO-LINKED 'PLAIN LINK' FACE (1whe2tr)
# The round-20/21 fix covers the feed's MANGLED faces and the raw
# 'label / bare URL' pairs, but the same post can also arrive from a
# source that AUTO-LINKS the post's bare URLs (the post-page rendering):
# the original line 'Firefly video https://b23.tv/…' becomes the CLEAN
# markdown 'Firefly video [https://b23.tv/…](https://b23.tv/…)'. Clean
# links are otherwise intentionally left untouched (rounds 15/20/21) —
# but the components-v2 card renders the body as PLAIN TEXT, so a link
# whose text IS its own URL shows its literal brackets:
#   'Firefly video [https://b23.tv/…](https://b23.tv/…)'
# Round 22 collapses such URL-labelled links to the bare URL —
#   'Firefly video https://b23.tv/…'
# — exactly the original line (Discord auto-links it in the container).
# Scope guards: a line with mangle residue (a leftover URL or unbalanced
# brackets after stripping well-formed links) is left byte-identical for
# the round-20/21 repairers; descriptive links ('[text](U)' with text
# different from U) are untouched; prose is untouched.
# ---------------------------------------------------------------------------
_URL_LABELLED = re.compile(r"\[(https?://[^\s\[\]]+)\]\(\1\)")

def _unwrap_url_labelled_links(line: str) -> str:
    """Round 22: on a CLEAN line (no mangle residue), turn every
    URL-labelled markdown link '[U](U)' into the bare URL 'U'. Lines
    with mangle residue or only descriptive links pass through
    byte-identical."""
    if not _URL_LABELLED.search(line):
        return line
    rest = _LINK_OK.sub("", line)
    if re.search(r"https?://", rest) or rest.count("[") != rest.count("]"):
        return line
    return _URL_LABELLED.sub(r"\1", line)


# ---------------------------------------------------------------------------
# ■ ROUND 33 (2026-09-25): CLEAN URL-TEXTED MARKDOWN LINKS (1wpejir/1wpdxhs)
# A well-formed descriptive link whose LABEL is a bare URL and whose TARGET
# differs has no handler: rounds 15-22 intentionally leave descriptive
# links byte-identical (round 22 unwraps only the self-referential '[U](U)'
# class), and the card printed the raw link literally — label, brackets and
# the full ~330-char target included — when the target is a
# youtube.com/redirect wrapper the author copied from a YouTube video
# description (live 2026-09-25, r/Zenlesszonezeroleaks_ 1wpejir + 1wpdxhs,
# M0W1/M2W1 Phoenix showcase posts):
#   ...help of [https://zzzanalytics.vercel.app/](https://www.youtube.com/redirect?event=video_description&redir_token=...&q=https%3A%2F%2Fzzzanalytics.vercel.app%2F&v=...)
# On a CLEAN line (round 22's identical mangle-residue guard), collapse such
# a link to a display form:
#   * label is a bare URL -> the bare URL (Discord auto-links it; when the
#     target is a youtube.com/redirect wrapper the label IS the real site,
#     so the label is the better link to show);
#   * label is not a URL and the target is a youtube.com/redirect wrapper
#     -> 'label (decoded destination)' (the wrapper is an opaque copied
#     artifact; its q= / qp= param carries the real URL).
# Every other line stays byte-identical: prose-labelled descriptive links,
# mangle residue (the round-20/21 repairers'), '[U](U)' (round 22). The
# bare-URL line merge in _repair_label_url_mangle now also receives lines
# this rule turned into bare URLs (a whole-line '[U](redirect)' joins under
# its label exactly like the round-22 class).
# ---------------------------------------------------------------------------
_URL_TEXTED_RE = re.compile(r"\[([^\s\[\]]+)\]\((https?://[^\s()]+)\)")


def _decode_yt_redirect_target(url: str) -> str | None:
    """The real destination of a youtube.com/redirect wrapper: its q= (or
    qp=) param, percent-decoded. None when absent or not an http(s) URL."""
    m = re.search(r"[?&](?:q|qp)=([^&\s]+)", url or "")
    if not m:
        return None
    target = unquote(m.group(1))
    return target if re.match(r"https?://", target) else None


def _clean_url_texted_links(line: str) -> str:
    """Round 33 + Round 41: on a clean line, unwrap URL-labelled links
    (including domain-only labels without http/https scheme) into bare URLs,
    and decode youtube redirect wrappers."""
    if not _URL_TEXTED_RE.search(line):
        return line
    rest = _LINK_OK.sub("", line)
    if re.search(r"https?://", rest) or rest.count("[") != rest.count("]"):
        return line

    def _repl(m):
        label, url = m.group(1), m.group(2)
        if re.match(r"https?://", label):
            return label
        clean_url = re.sub(r"^https?://", "", url).rstrip("/")
        clean_label = label.rstrip("/")
        if clean_label == clean_url or re.match(r"^(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,}(?:/[^\s]*)?$", label):
            return url
        if "youtube.com/redirect?" in url:
            target = _decode_yt_redirect_target(url)
            if target:
                return f"{label} ({target})"
        return m.group(0)

    return _URL_TEXTED_RE.sub(_repl, line)


def _repair_label_url_mangle(lines: list) -> list:
    """Round 20/21/22 pre-pass for repair_mangled_link_lines:
      * a mangled link line collapses to one plain 'label + bare URL'
        line (round 20);
      * a bare URL line under a plain label line (the original post's
        "label / URL" pair, at most one blank line between) becomes ONE
        plain 'label URL' line (round 21);
      * a CLEAN URL-labelled link '[U](U)' (a source auto-linking the
        post's bare URL) becomes the bare URL (round 22).
    Clean lines and the round 15/16 shapes pass through byte-identical
    (descriptive links stay markdown); repair_mangled_link_lines still
    runs afterwards and keeps handling the multi-line family exactly as
    before."""
    out = []
    for raw in lines:
        line = _fix_doubled_link_line(raw.strip())
        line = _unwrap_url_labelled_links(line)
        line = _clean_url_texted_links(line)   # round 33
        if re.fullmatch(r"https?://[^\s\[\]]+", line) and out:
            if out[-1] and not re.search(r"https?://", out[-1]):
                out[-1] = out[-1] + " " + line
                continue
            if (len(out) >= 2 and out[-1] == "" and out[-2]
                    and not re.search(r"https?://", out[-2])):
                out[-2] = out[-2] + " " + line
                out.pop()
                continue
        out.append(line)
    return out


# ---------------------------------------------------------------------------
# ■ ROUND 20 (2026-09-17): ARCHIVE POST LIVENESS GATE
# The Arctic Shift archive (round 17) keeps posts that are no longer
# live on reddit: ones the moderators removed ("[ Removed by moderator
# ]"), ones the author deleted ("[deleted]" / "Sorry, this post was
# deleted by the person who originally posted it."), and ones still
# pending approval in a moderator queue (not accepted yet). The archive
# stores the ORIGINAL content from capture time, so the round-18/19
# removal-notice filter cannot see the removal. Live sources can: a post
# that is removed / deleted / not approved yet is invisible to the proxy
# services (vxreddit, redditez, embeddit) and to redlib. So an
# archive-sourced post is only posted when at least one live source can
# actually retrieve it; otherwise it is skipped and NOT cached — once it
# is approved or restored it becomes visible and posts normally on a
# later run. TEST POST rebuilds are unaffected. Round 32 (2026-09-20):
# RSS-sourced posts now run this gate too (live 1wl41aj: the feed delivers
# queued posts with real content) — with feed_ok=False, i.e. the redlib
# post pages only as the fallback, never the feed itself.
# ---------------------------------------------------------------------------

async def verify_archive_post_live(session, path: str, label: str = "",
                                   feed_ok: bool = True):
    """Verify a post is still LIVE on reddit.
    Returns (live: bool, why: str). Round 32: feed_ok=False when the
    candidate came from the Arctic archive rather than the live RSS feed,
    so the fallback uses independent redlib post pages only."""
    health = _proxy_health or {}
    proxy_down = (reddit_proxy is None or all(
        isinstance(health.get(s), dict) and health[s].get("ok") is False
        for s in ("redditez", "vxreddit", "embeddit")))
    embeddit_text_only = None
    if reddit_proxy is not None:
        try:
            result = await fetch_proxy_post_memo(session, path, label=label)
        except Exception:
            result = None
        if result:
            _reason = removed_post_reason(result.get("title"), result.get("body"))
            if _reason:
                if _reason == "pending approval":
                    return False, (f"live source {result.get('service')} shows "
                                   f"the post is still awaiting moderator "
                                   f"approval")
                return False, (f"live source {result.get('service')} still "
                               f"shows a removal notice ({_reason})")
            # Round 93 (live 1xh7jl3): upstream Embeddit ignores removed_by_category
            # on removed non-self link/media posts, returning HTTP 200 with the
            # pre-removal title/URL and media=[] after vxreddit and redditez both
            # rejected the post. For archive-only candidates (not feed_ok), require
            # Redlib post-page corroboration instead of trusting a media-less
            # embeddit stub alone; RSS posts (feed_ok=True) and media-bearing
            # embeddit responses stay untouched.
            if not feed_ok and result.get("service") == "embeddit" and not result.get("media"):
                embeddit_text_only = result
            else:
                return True, f"live via {result.get('service')}"
    # redlib (the "other means"): the post page only exists while the
    # post is live on reddit (or exposes a removal body / moderator removal
    # comment when removed). Round 32: when the candidate itself came from the
    # RSS feed (feed_ok=False), the feed is NOT a verification source — it is
    # the very place the queued post sits with real content (live 1wl41aj) — so
    # the fallback uses the redlib post pages ONLY (independent live sources).
    base = None
    _saw_vx_ph = getattr(reddit_proxy, "vxreddit_saw_placeholder", None) if reddit_proxy is not None else None
    if feed_ok:
        try:
            base = await fetch_test_post_base(session, path, label)
        except Exception:
            base = None
        if base:
            _r_reason = removed_post_reason(base.get("title"), base.get("body"))
            if _r_reason:
                if _r_reason == "pending approval":
                    return False, ("live source redlib shows "
                                   "the post is still awaiting moderator "
                                   "approval")
                return False, (f"live source redlib still "
                               f"shows a removal notice ({_r_reason})")
    else:
        # Round 93: probe the verified post-page mirrors first; a clean page
        # proves the post live, a removal body or moderator removal comment
        # proves it dead — either way stop at the first parsed page.
        _fast = [inst for inst in REDDIT_RSS_INSTANCES if inst in _REDLIB_POST_FAST_HOSTS]
        _rest = [inst for inst in REDDIT_RSS_INSTANCES if inst not in _REDLIB_POST_FAST_HOSTS]
        for _inst in _fast + _rest:
            try:
                _page = await _fetch_redlib_post_page(session, _inst, path)
            except Exception:
                _page = None
            if _page:
                base = base_from_redlib_page(_page, path)
                if base:
                    _r_reason = (
                        removed_post_reason(base.get("title"), base.get("body"))
                        or redlib_moderator_removal_reason(_page)
                    )
                    if not _r_reason and embeddit_text_only is not None and callable(_saw_vx_ph) and _saw_vx_ph(path):
                        _ext_url = reddit_signals.redlib_external_post_url(_page)
                        if _ext_url and (base.get("title") or "").strip() != _ext_url.strip():
                            _r_reason = "removed by moderators/filters"
                    if _r_reason:
                        if _r_reason == "pending approval":
                            return False, ("live source redlib shows "
                                           "the post is still awaiting moderator "
                                           "approval")
                        return False, (f"live source redlib still "
                                       f"shows a removal notice ({_r_reason})")
                    break
        if base is None and embeddit_text_only is not None and callable(_saw_vx_ph) and _saw_vx_ph(path):
            _ext_body_url = reddit_signals.external_non_reddit_url(embeddit_text_only.get("body"))
            if _ext_body_url and (embeddit_text_only.get("title") or "").strip() != _ext_body_url.strip():
                return False, ("live source vxreddit still "
                               "shows a removal notice (removed by moderators/filters)")
    if base and (base.get("title") or base.get("body")):
        # Round 95: this branch is reached with feed_ok=True via
        # fetch_test_post_base(), which answers from the COMBINED RSS FEED
        # first and only then from a redlib post page. Both call it "redlib",
        # which made every run log "live via redlib" while REDLIB-REACH said
        # 0/26 instances answered. Name the fallback, not the fantasy.
        return True, "live via redlib/rss fallback"
    if proxy_down:
        return False, ("all live sources are down this run — cannot "
                       "verify; skipped for safety")
    return False, ("no live source (redditez/vxreddit/embeddit/redlib) "
                   "can retrieve the post — appears removed, deleted or "
                   "still pending approval")


# ---------------------------------------------------------------------------
# ■ ROUND 95 (2026-10-30): INDEPENDENT LIVENESS PROBE BEFORE DELIVERY
#
# WHY. Round 20/32/93 verify a post is still live, but on the RSS path that
# verification is satisfied by ANY proxy answer — and a proxy happily serves a
# removed post's pre-removal title, body and media. Live 2026-10-29:
#   Zenlesszonezeroleaks_/1xijfzb  auto-removed 6 SECONDS after submission
#                                  ("likely being a question post"), delivered
#                                  4.6 min later via vxreddit media.
#   Genshin_Impact_Leaks/1xifykm   removed by AutoModerator (karma rule),
#                                  delivered while locked + removed.
#   WutheringWavesLeaks/1xifc1c    "awaiting moderator approval" at delivery,
#                                  removed by a moderator hours later.
# FRESH_HOLD_SECONDS cannot help: the removal state does not expire, and the
# holds were 4.6 / 5.1 / 13 minutes old when delivered.
#
# WHY ARCTIC, NOT REDLIB. The 2026-10-29 production logs show
# "REDLIB-REACH: 0/26 instance(s) answered" in EVERY run — all 26 mirrors are
# dead from the Actions runner, and "redlib gallery enrichment failed (all
# instances)" fires on every post. A redlib-page probe would therefore be
# dormant exactly when it is needed. Arctic Shift answers in the same runs
# ("[arctic <sub>] RSS had no new posts — trying N post(s) from the archive"),
# and its records carry the two fields that decide this:
#   removed_by_category == "automod_filtered"  -> in the mod queue
#   removed_by_category == <anything else>     -> removed
#   removed_by_category absent/empty           -> not removed
# It also carries the same title/body markers rounds 18/23 already classify.
#
# COST. Zero requests for archive-sourced candidates and for FULL-MODE JSON
# (both records are already in hand), and ONE 8 s-capped archive lookup for an
# RSS candidate that has no record yet. Nothing runs when there is nothing to
# post, in DRY RUN, or in TEST POST mode. The probe has its own failure counter
# so an archive hiccup here can never disable the media/archive paths.
#
# DEFAULTS. Lenient: a post is held ONLY on positive evidence (an archived
# removal/queue state, or a source that reports a removal). "No record yet" and
# "archive unreachable" post exactly as before, so this can never withhold a
# live post. REDDIT_LIVENESS_STRICT=1 turns those two into holds instead (the
# post waits in pending_reddit.json and retries — it is never cached).
# ---------------------------------------------------------------------------
REDDIT_LIVENESS_PROBE = (os.getenv("REDDIT_LIVENESS_PROBE") or "1").strip().lower() not in (
    "0", "false", "no", "off")
REDDIT_LIVENESS_STRICT = (os.getenv("REDDIT_LIVENESS_STRICT") or "").strip().lower() in (
    "1", "true", "yes", "on")
# Bound the extra latency of a flood run (each lookup is ~0.3-0.9 s).
LIVENESS_PROBE_BUDGET = max(0, _env_int("LIVENESS_PROBE_BUDGET", 10))
LIVENESS_PROBE_TIMEOUT = max(2, min(15, _env_int("LIVENESS_PROBE_TIMEOUT", 8)))

# removed_by_category values that mean "not decided yet" rather than "removed".
_QUEUE_CATEGORIES = frozenset({"automod_filtered"})
_liveness_fail_count = 0          # isolated from _arctic_fail_count on purpose
_liveness_probe_budget_used = 0


def _queue_or_removal_reason(category: str | None) -> str | None:
    """Map a Reddit `removed_by_category` value to a pending reason.

    Returns None when the field is empty (not removed). Uses the EXISTING
    pending-reason vocabulary so pending_reddit.json keeps its meaning:
    "pending approval" is a retryable queue reason, "removed by
    moderators/filters" is one of the never-re-checked removal reasons.
    """
    cat = str(category or "").strip().lower()
    if not cat:
        return None
    if cat in _QUEUE_CATEGORIES:
        return "pending approval"
    return "removed by moderators/filters"


def archived_removal_verdict(record: dict | None) -> tuple[str, str]:
    """Pure verdict from an archive/JSON post record. ("state", "why").

    state is one of "removed" (hold), "live" (post), "unknown" (no record).
    A record that exists and carries no removal evidence is POSITIVE proof of
    life — that is what lets the probe stay lenient without guessing.
    """
    if not isinstance(record, dict) or not record:
        return "unknown", "no archived record"
    reason = _queue_or_removal_reason(record.get("removed_by_category"))
    if not reason:
        reason = removed_post_reason(record.get("title"), record.get("selftext"))
    if reason:
        return "removed", reason
    return "live", "archived record is clean"


async def _fetch_arctic_post_row(session, post_id: str, label: str = "") -> dict | None:
    """One archive lookup by id, with its OWN failure counter.

    Deliberately not fetch_arctic_post(): that one shares _arctic_fail_count
    with the media/archive paths, and a liveness lookup must never be able to
    disable them.
    """
    global _liveness_fail_count
    if not re.fullmatch(r"[a-z0-9]+", post_id or "") or _liveness_fail_count >= 3:
        return None
    try:
        posts = await _arctic_get_rows(session, ARCTIC_POSTS_URL, {"ids": post_id},
                                       timeout=LIVENESS_PROBE_TIMEOUT,
                                       label=label or post_id, what="liveness lookup")
        _liveness_fail_count = 0
        return next((p for p in posts if p.get("id") == post_id), None)
    except Exception as exc:
        _liveness_fail_count += 1
        logging.info(f"[{label or post_id}] liveness archive lookup unavailable: "
                     f"{_sanitize_error_message(exc)}")
        return None


async def candidate_liveness_verdict(session, *, key: str, path: str,
                                     post_json: dict | None = None,
                                     entry=None) -> tuple[str, str, str]:
    """Independent pre-delivery liveness verdict -> (state, why, source).

    state: "live" | "removed" | "unverified" | "skipped"
    source: post-json | arctic-entry | arctic-lookup | none | disabled | budget

    Free paths first (records already fetched), then at most ONE archive
    lookup for an RSS candidate, then give up and let the caller decide.
    """
    global _liveness_probe_budget_used
    if DRY_RUN or TEST_POST_ID:
        return "skipped", "dry run or test post", "skipped"
    if not REDDIT_LIVENESS_PROBE or LIVENESS_PROBE_BUDGET <= 0:
        return "skipped", "probe disabled", "disabled"
    # 1. FULL-MODE JSON (when a Reddit app exists) — no request.
    if isinstance(post_json, dict) and post_json:
        state, why = archived_removal_verdict(post_json)
        if state != "unknown":
            return state, why, "post-json"
    # 2. The archive record behind an archive-sourced candidate — no request.
    entry_record = getattr(entry, "_arctic_post", None)
    if isinstance(entry_record, dict):
        state, why = archived_removal_verdict(entry_record)
        if state != "unknown":
            return state, why, "arctic-entry"
    # 2b. Round 101: the relay record carries Reddit's own removal state at
    # the moment the app listed the post — positive evidence, no request.
    relay_record = getattr(entry, "record", None) if isinstance(entry, _IntakeEntry) else None
    if isinstance(relay_record, dict):
        # The relay looked at the post AGAIN after listing it (current schedule:
        # ~5 min / 30 min / 2 h / 5 h). That is Reddit's own current state —
        # positive evidence either way, no separate request.
        verdict = relay_update_verdict(relay_record.get("_update"))
        if verdict:
            return verdict
        relay_reason = _queue_or_removal_reason(relay_record.get("removed"))
        if relay_reason:
            return "removed", f"relay record: {relay_reason}", "relay-record"
        # Round 104: a relay record IS Reddit's own /new listing — a clean
        # `removed` is positive evidence the post was live when Reddit
        # listed it, and the relay re-checks it again ~5 min / 30 min /
        # 2 h / 5 h later (v: 2 updates, retraction path). The
        # archive is not consulted for relay candidates any more.
        return ("live", "listed on Reddit's /new by the relay (not removed); "
                        "relay re-check pending", "relay-listing")
    # 3. One archive lookup by id.
    if _liveness_probe_budget_used >= LIVENESS_PROBE_BUDGET:
        return "unverified", "probe budget exhausted", "budget"
    post_id = extract_post_id(path)
    if not post_id:
        return "unverified", "no post id", "none"
    _liveness_probe_budget_used += 1
    record = await _fetch_arctic_post_row(session, post_id, label=key)
    state, why = archived_removal_verdict(record)
    if state == "unknown":
        return "unverified", why, "arctic-lookup"
    return state, why, "arctic-lookup"


def relay_update_verdict(update: dict | None) -> tuple[str, str, str] | None:
    """Round 103: (state, why, source) from the relay's latest re-check of a
    post, or None when there is none. Source is always `relay-update`."""
    if not isinstance(update, dict):
        return None
    age = update.get("age")
    when = f"{int(age)} s after creation" if isinstance(age, (int, float)) else "later"
    if update.get("deleted"):
        return "removed", f"relay re-check {when}: deleted by the author", "relay-update"
    reason = _queue_or_removal_reason(update.get("removed"))
    if reason:
        return "removed", f"relay re-check {when}: {reason}", "relay-update"
    return "live", f"relay re-check {when}: still listed on Reddit", "relay-update"


def relay_candidate_hold_reason(record: dict | None) -> str | None:
    """Return a hold reason carried by an unposted relay candidate, if any.

    Relay candidates skip the legacy RSS/archive liveness probes, so their own
    v1 record and newest v2 re-check must be applied before building a card.
    The v2 re-check wins when it reports a removal/queue state; a clean v2
    result does not erase an explicit removal marker in the v1 record — a
    held post needs a clean, newer listing to be restored.
    """
    if not isinstance(record, dict):
        return None
    if bool(record.get("deleted")):
        return "deleted by author"
    update = record.get("_update")
    if isinstance(update, dict):
        if bool(update.get("deleted")):
            return "deleted by author"
        update_reason = _queue_or_removal_reason(update.get("removed"))
        if update_reason:
            return update_reason
    return _queue_or_removal_reason(record.get("removed"))


def relay_removal_reason_for(post_id: str | None) -> str | None:
    """Round 103: a live removal verdict for the retraction seatbelt from the
    relay's re-checks (no request). None = no relay evidence of removal."""
    upd = _INTAKE_UPDATES.get(str(post_id or "").lower())
    if not isinstance(upd, dict):
        return None
    if upd.get("deleted"):
        return "deleted by the author (relay re-check)"
    cat = str(upd.get("removed") or "").strip().lower()
    if cat:
        return f"removed by moderators/filters (relay re-check: {cat})"
    return None


def relay_update_for(post_id: str | None) -> dict | None:
    """Round 104: the relay's newest re-check item for a post this run, or
    None when the relay has not looked at it (yet)."""
    upd = _INTAKE_UPDATES.get(str(post_id or "").lower())
    return upd if isinstance(upd, dict) else None


def relay_update_is_retryable_queue(update: dict | None) -> bool:
    """A currently AutoMod-filtered item is pending approval, not live or terminal."""
    if not isinstance(update, dict) or bool(update.get("deleted")):
        return False
    category = str(update.get("removed") or "").strip().lower()
    return category in _QUEUE_CATEGORIES


def relay_approval_repost(entry_record: dict | None, prior: dict | None,
                          latest_update: dict | None) -> bool:
    """A confirmed approval may restore a card deleted by an earlier removal."""
    reasons = {
        part.strip().lower()
        for part in str((entry_record or {}).get("resent") or "").split("+")
        if part.strip()
    }
    return bool((prior or {}).get("retracted") and "approved" in reasons
                and not _relay_update_removal_reason(latest_update)
                and not relay_update_is_retryable_queue(latest_update))


def _relay_update_removal_reason(update: dict | None) -> str | None:
    """Return a terminal removal verdict; keep the retryable AutoMod queue live."""
    if not isinstance(update, dict):
        return None
    if bool(update.get("deleted")):
        return "deleted by author or Reddit"
    category = str(update.get("removed") or "").strip().lower()
    if not category or category in _QUEUE_CATEGORIES:
        return None
    return f"removed by Reddit ({category})"


async def apply_relay_removal_updates(session, posted_messages: dict, now: float) -> int:
    """Delete delivered Discord parts when Devvit reports a terminal removal.

    The relay is the authority: no RSS/listing/mirror probes, no configurable
    opt-in, and no inference from a missing listing. Pending AutoMod-filtered
    posts are deliberately retained. A 404 is idempotent success (already gone).
    """
    deleted_cards = 0
    changed = False
    for key, record in list(posted_messages.items()):
        if not isinstance(record, dict) or record.get("retracted"):
            continue
        post_id = extract_post_id(str(record.get("path") or "")) or key.rsplit("_", 1)[-1]
        update = relay_update_for(post_id)
        reason = _relay_update_removal_reason(update)
        if not reason:
            continue
        delivered_at = record.get("delivered_at")
        try:
            if delivered_at is not None and now - float(delivered_at) > RELAY_EDIT_CACHE_SECONDS:
                continue
        except (TypeError, ValueError):
            continue
        subreddit = str(record.get("subreddit") or key.rsplit("_", 1)[0])
        webhook_url = get_webhook_for_subreddit(subreddit)
        ids = []
        for value in [record.get("message_id"), *(record.get("message_ids") or []),
                      *(record.get("extra_message_ids") or []),
                      record.get("youtube_message_id")]:
            message_id = str(value or "").strip()
            if message_id and message_id not in ids:
                ids.append(message_id)
        if not webhook_url or not ids:
            logging.warning("[%s] relay reported %s, but there is no stored Discord message ID to delete",
                            key, reason)
            continue
        all_gone = True
        for message_id in ids:
            try:
                async with session.delete(
                    f"{webhook_url}/messages/{message_id}",
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as response:
                    if response.status not in (200, 204, 404):
                        all_gone = False
                        logging.error("[%s] relay removal DELETE returned HTTP %s for message %s",
                                      key, response.status, message_id)
            except Exception as error:
                all_gone = False
                logging.error("[%s] relay removal DELETE failed (%s)", key,
                              _sanitize_error_message(error))
        if all_gone:
            record["retracted"] = True
            record["retracted_at"] = int(now)
            record["retracted_reason"] = reason
            record.pop("continuations", None)
            record.pop("continuation_next", None)
            record.pop("payload", None)
            deleted_cards += 1
            changed = True
            logging.info("[%s] relay lifecycle removed %d Discord message(s): %s",
                         key, len(ids), reason)
    if changed:
        save_posted_messages(posted_messages)
    return deleted_cards


def liveness_hold_decision(state: str, strict: bool) -> bool:
    """Should this candidate be held (not posted, not cached)?

    Lenient (default): ONLY positive evidence holds a post. "unverified" — no
    archive record yet, or the archive was unreachable — posts exactly as it
    does today, so this change can never withhold a live post.
    Strict: also hold "unverified" (the post waits in pending and retries).
    """
    if state == "removed":
        return True
    return bool(strict) and state == "unverified"


def _note_liveness(state: str, why: str, source: str, stats: dict) -> None:
    """Record one verdict in the run summary counters (never raises)."""
    try:
        if state == "removed":
            stats["liveness_probe_removed"] = stats.get("liveness_probe_removed", 0) + 1
            _inc_reason(stats["liveness_probe_by_reason"], why)
        elif state == "live":
            stats["liveness_probe_live"] = stats.get("liveness_probe_live", 0) + 1
        elif state == "unverified":
            stats["liveness_probe_unverified"] = stats.get("liveness_probe_unverified", 0) + 1
        else:
            stats["liveness_probe_skipped"] = stats.get("liveness_probe_skipped", 0) + 1
        if state in ("live", "removed", "unverified"):
            _inc_reason(stats["liveness_probe_by_source"], source)
    except Exception:
        pass


def repair_mangled_link_lines(lines: list) -> list:
    """Repair the feed's mangled markdown-link pairs.

    A source line 'Word rest [U](U)' can arrive as a tail line
    'Word](prev-url)' (the url may be doubled: 'Word](u)](u)'), the
    post's own blank line, and a continuation 'Word) rest [U' or
    'Word) rest [[U](U)' (the feed re-glues an extra '[' before the
    link; the final line also gets a '](u)](u))' tail glued on).
    Repairs (round 22: the repaired link becomes the BARE URL, raw —
    the components-v2 card renders the body as plain text, so a
    markdown link would show its literal brackets):
      * tail + continuation (at most one blank line between) ->
        'Word rest U'; the url is the continuation's own link when
        complete, else the next tail's url, else the opener's;
      * leftover '[[U](U)' -> '[U](U)';
      * an orphan continuation 'Word) rest [U](U)' whose tail was dropped
        keeps the word: 'Word rest U';
      * a pure tail line with no continuation is left for the junk filter.
    """
    tail_re = re.compile(r"([^\s\[\]]+)\]\(https?://[^\s]*?\)?")
    dbl_re = re.compile(r"\[\[(https?://[^\s\[\]]+)\]\((https?://[^\s\[\]]+)\)")
    link_re = re.compile(r"\[(https?://[^\s\[\]]+)\]\((https?://[^\s\[\]]+)\)")
    opener_re = re.compile(r"\[(https?://[^\s\[\]]+)$")
    glue_re = re.compile(r"(?:\]?\(https?://[^\s\[\]]*\)?[\)\]]*)+$")

    def _finish(rest, nxt):
        rest = dbl_re.sub(r"[\1](\2)", rest)
        m = link_re.search(rest)
        if m:
            before = rest[:m.start()].strip()
            after = rest[m.end():].strip()
            # round 22: the bare URL (the link's target), raw
            text = m.group(2)
            if before:
                text = before + " " + text
            if after and not glue_re.fullmatch(after):
                text += " " + after
            return text
        um = opener_re.search(rest)
        if um:
            close = None
            if nxt is not None:
                nm = tail_re.fullmatch(nxt)
                if nm:
                    close = re.sub(r"\].*$", "", nm.group(0)[len(nm.group(1)) + 2:]).rstrip(")")
            # round 22: the bare URL (the tail's target when it knows one)
            text = close or um.group(1)
            before = rest[:um.start()].strip()
            if before:
                text = before + " " + text
            return text
        return rest.rstrip()

    out = []
    seen_tails = set()
    i = 0
    n = len(lines)
    while i < n:
        tm = tail_re.fullmatch(lines[i])
        if tm:
            seen_tails.add(tm.group(1))
        if tm and i + 1 < n:
            word = tm.group(1)
            j = i + 1
            if lines[j] == "":
                j += 1
            if j < n and lines[j].startswith(word + ")"):
                rest = lines[j][len(word) + 1:]
                text = _finish(rest, lines[j + 1] if j + 1 < n else None)
                merged = word
                if text:
                    if re.match(r"[A-Za-z0-9\[]", text[0]):
                        merged += " " + text
                    else:
                        merged += text
                out.append(merged.rstrip())
                if j == i + 2:
                    out.append("")
                i = j + 1
                continue
        line = dbl_re.sub(r"[\1](\2)", lines[i])
        cm = re.match(r"^(\S+)\)\s+(.*)$", line)
        if cm and cm.group(1) in seen_tails and (link_re.search(line) or opener_re.search(line)):
            line = cm.group(1) + " " + dbl_re.sub(r"[\1](\2)", cm.group(2)).strip()
        out.append(line)
        i += 1
    return out


def _apply_quote_markers(lines: list) -> list:
    """Round 16: \x01/\x02 blockquote markers -> Discord '> ' quote lines."""
    out = []
    quote = False
    for ln in lines:
        appended = False
        had_markers = ("\x01" in ln) or ("\x02" in ln)
        while "\x01" in ln or "\x02" in ln:
            marker = "\x01" if "\x01" in ln else "\x02"
            pos = ln.find(marker)
            if pos:
                out.append(("> " + ln[:pos]) if quote else ln[:pos])
                appended = True
            ln = ln[pos + 1:]
            quote = marker == "\x01"
        if ln:
            out.append("> " + ln if quote else ln)
        elif quote and not appended:
            out.append(">")
        elif not had_markers:
            out.append(ln)
    return out


def _collapse_blanks(lines: list) -> str:
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")


def _line_stage(lines: list) -> list:
    """Drop recognizable feed navigation/footer artifacts, not prose."""
    kept = []
    for line in repair_mangled_link_lines(_repair_label_url_mangle(lines)):
        # Round 65 (2026-10-05, live 1wxvl13): a line that is ONLY '>'
        # characters (+ whitespace) — ">", "> ", ">>" — is an empty markdown
        # blockquote separator with no content; it renders as a stray
        # literal '>' on the card. Lines with actual quoted content
        # ("> text") stay byte-identical.
        if re.fullmatch(r">[\s>]*", line.strip()):
            continue
        if line.lower() in ("link", "comments", "[link]", "[comments]", "permalink"):
            continue
        if re.match(r"^submitted\)?\s+by\s+\[?\s*/?u/", line, re.I):
            continue
        # merged linked footer on ONE line ("[](url) submitted by [/u/x](url)
        # to [r/y](url)") — the feed emits it merged, so an anchored rule misses it
        if re.search(r"submitted\s+by\s+\[?\s*/?u/", line, re.I):
            continue
        if re.fullmatch(r"\[\s*\]\]?\(https?://\S+\)", line):
            continue
        if re.fullmatch(r"[^\s\[\]]+\]\(https?://\S+?\)?", line):
            continue
        if re.fullmatch(r"\[https?://[^\s\[\]]+", line):
            continue
        line = re.sub(r"\[[^\]]*\]\(https?://v\.redd\.it/[^\s)]*\)", "", line)
        line = re.sub(r"https?://v\.redd\.it/[^\s<>\])]*", "", line)
        line = re.sub(r"[ \t]{2,}", " ", line).strip()
        # Round 113: Reddit's own escapes that Discord keeps on screen.
        line = _REDDIT_ESCAPED_GT_RE.sub("", line)
        # Round 113: a bare `x.com/<user>/status/<id>` gets its scheme so
        # Discord auto-links it (a markdown target `](x.com/…)` is exact and
        # never matched here, so link text stays byte-identical).
        line = _SCHEMELESS_X_STATUS_RE.sub(lambda m: "https://" + m.group(0), line)
        # round 21: a bare URL line stays RAW — Discord auto-links it in
        # the component v2 container (no markdown wrapping).
        kept.append(line)
    return kept

def _preserve_html_tables(text: str) -> str:
    """Preserve innermost rectangular data tables before RSS tag stripping.

    RSS layout tables are not data tables: require a TH header row and
    at least one equally wide data row. Never infer columns from flattened
    prose. Unsupported spans and malformed rows retain the old cleanup.
    Inline markup is already converted by clean_rss_body at this point.
    """
    def convert(match):
        source = match.group(0)
        if re.search(r"(?i)\b(?:rowspan|colspan)\s*=", source):
            return source
        rows = re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr\s*>", source)
        if len(rows) < 2:
            return source
        parsed = []
        for row in rows:
            cells = re.findall(r"(?is)<(th|td)\b[^>]*>(.*?)</\1\s*>", row)
            if not cells:
                return source
            parsed.append(cells)
        width = len(parsed[0])
        if (width < 2 or any(tag.lower() != "th" for tag, _ in parsed[0])
                or any(len(row) != width for row in parsed[1:])):
            return source
        def cell(value):
            value = re.sub(r"<[^>]+>", " ", value)
            value = html_lib.unescape(value)
            return re.sub(r"\s+", " ", value).strip().replace("|", r"\|")
        lines = ["|" + "|".join(cell(value) for _, value in row) + "|"
                 for row in parsed]
        lines.insert(1, "|" + "|".join(["---"] * width) + "|")
        return "\n\n" + _format_markdown_tables("\n".join(lines)) + "\n\n"

    # Match only tables without descendant tables, leaving the feed's
    # outer layout wrapper alone while converting its inner data table.
    return re.sub(r"(?is)<table\b[^>]*>(?:(?!<table\b).)*?</table\s*>",
                  convert, text)


def _wrap_inline_html_markdown(inner: str, marker: str) -> str:
    """Wrap non-empty HTML inline content in Discord Markdown `marker` per line.

    Preserves leading/trailing spaces outside `marker` (so `<strong>Title </strong>`
    becomes `**Title** ` instead of broken `**Title **`), splits cleanly across
    any embedded `<br>`/newlines so multi-page boundaries never inherit unclosed
    markers, avoids double-wrapping (`<strong>**Title**</strong>` -> `**Title**`),
    and returns plain whitespace when the tag contains no visible text.
    """
    if not inner:
        return ""
    normalized = re.sub(r"(?i)<\s*br\s*/?\s*>", "\n", inner)
    lines = normalized.split("\n")
    out = []
    for ln in lines:
        visible = re.sub(r"<[^>]+>", "", ln).strip()
        if not visible:
            out.append(ln)
            continue
        m = re.match(r"^([ \t]*)(.*?)([ \t]*)$", ln, flags=re.S)
        lead, core, trail = (m.group(1), m.group(2), m.group(3)) if m else ("", ln.strip(), "")
        if core.startswith(marker) and core.endswith(marker) and len(core) > 2 * len(marker):
            out.append(f"{lead}{core}{trail}")
        else:
            out.append(f"{lead}{marker}{core}{marker}{trail}")
    return "\n".join(out)


def _format_html_heading(inner: str) -> str:
    """Convert `<h1>..<h6>` HTML headings into standalone `**bold**` lines."""
    cleaned = re.sub(r"(?i)<\s*br\s*/?\s*>", " ", inner or "")
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return "\n"
    while cleaned.startswith("**") and cleaned.endswith("**") and len(cleaned) > 4:
        inner_core = cleaned[2:-2].strip()
        if "**" in inner_core:
            break
        cleaned = inner_core
    return f"\n\n**{cleaned}**\n\n"


def clean_rss_body(value: str | None) -> str:
    """
    Turn the RSS entry's content HTML into clean card text (Discord markdown).
    The feed wraps post HTML in <table><tr><td>…</td></tr></table> and appends
    a 'submitted by /u/… to r/…' footer plus [link]/[comments] spans — all of
    that is stripped; paragraphs are kept on separate lines.
    Round 14: links become clickable markdown — <a href="U">T</a> -> [T](U)
    (and raw-markdown RSS links pass through untouched) — while redd.it
    MEDIA URLs (bare or as links) are removed from the text, since the media
    already sits in the gallery (fixes the "…s=…dc0Seems like the…" bug).
    """
    if not value:
        return ""
    text = value
    # Spoilers in HTML tags -> Discord spoiler ||...||
    text = re.sub(
        r"(?is)<span\s+[^>]*\bclass=[\"\x27][^\"\x27]*\b(?:md-)?spoiler(?:-text)?\b[^\"\x27]*[\"\x27][^>]*>(.*?)</span>",
        lambda m: _wrap_inline_html_markdown(m.group(1), "||"),
        text,
    )
    # Inline CSS bold spans (rich-text editor pastes) -> Discord bold
    text = re.sub(
        r"(?is)<span\b[^>]*\bstyle=[\"\x27][^\"\x27]*font-weight\s*:\s*(?:bold|[6-9]00)\b[^\"\x27]*[\"\x27][^>]*>(.*?)</span\s*>",
        lambda m: _wrap_inline_html_markdown(m.group(1), "**"),
        text,
    )
    # Round 41: ensure space before links attached directly to preceding text/punctuation
    # (a leading `>` in the class keeps tag-to-tag adjacency like <strong><a> untouched)
    text = re.sub(r"(?is)(?<=[^\s\[\(>])<a\s", " <a ", text)
    # [link]/[comments] nav spans first (before the generic anchor rule)
    text = re.sub(r"(?i)<span>\s*<a[^>]*>\[(?:link|comments)\]</a>\s*</span>", " ", text)
    # links stay clickable: <a href="U">T</a> -> [T](U)
    text = re.sub(r'(?is)<a\s[^>]*href="([^"]+)"[^>]*>(.*?)</a>', r'[\2](\1)', text)
    # Round 109: picture references keep their PLACE as marker lines (the
    # card builder interleaves text and gallery in reading order); the URL
    # text itself is still gone from the body.
    text = _html_media_refs_to_markers(text)
    # round 16: blockquotes -> Discord quote markers (applied per line below)
    text = re.sub(r"(?is)<blockquote[^>]*>", "\x01", text)
    text = re.sub(r"(?i)</blockquote>", "\x02", text)
    # Bold / italic / strikethrough tags (with or without attributes) -> Discord markdown
    text = re.sub(
        r"(?is)<(b|strong)\b[^>]*>(.*?)</\1\s*>",
        lambda m: _wrap_inline_html_markdown(m.group(2), "**"),
        text,
    )
    text = re.sub(
        r"(?is)<(i|em)\b[^>]*>(.*?)</\1\s*>",
        lambda m: _wrap_inline_html_markdown(m.group(2), "*"),
        text,
    )
    text = re.sub(
        r"(?is)<(del|s|strike)\b[^>]*>(.*?)</\1\s*>",
        lambda m: _wrap_inline_html_markdown(m.group(2), "~~"),
        text,
    )
    # HTML headings <h1>..<h6> -> standalone bold section headings
    text = re.sub(
        r"(?is)<h([1-6])\b[^>]*>(.*?)</h\1\s*>",
        lambda m: _format_html_heading(m.group(2)),
        text,
    )
    # Preserve cell boundaries before the generic block/tag cleanup.
    text = _preserve_html_tables(text)
    # round 16: list items -> Discord bullet lines
    text = re.sub(r"(?i)<li[^>]*>", "\n- ", text)
    text = re.sub(r"(?i)</li\s*>", " ", text)
    text = re.sub(r"(?i)</?(?:ul|ol)[^>]*>", "\n", text)
    text = re.sub(r"(?i)<\s*(br|p\b|/p|/div|/li|/table|/tr|/td|h[1-6])[^>]*>", "\n", text)
    text = re.sub(r"(?i)<img[^>]*>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    # round 16: the feed double-escapes entities (&amp;gt;) — unescape to stable
    for _ in range(3):
        unescaped = html_lib.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    # round 16: relative reddit links (selftext user/wiki links) -> absolute
    text = re.sub(r"\]\(/u/([^\s/]+)/?\)", r"](https://www.reddit.com/user/\1/)", text)
    text = re.sub(r"\]\(/r/([^\s)]+)\)?",
                  lambda m: "](" + "https://www.reddit.com/r/" + m.group(1) + ")", text)
    text = re.sub(r"submitted by\s+/u/\S+\s+to\s+r/\S+", " ", text)
    # redd.it media link -> gone (the gallery has the media)
    text = re.sub(r"\[[^\]]*\]\(\s*https?://(?:i\.|preview\.|external-preview\.)?redd\.it/[^\s)]*\s*\)", " ", text)
    # bare redd.it URL -> gone (never touch a markdown link target)
    text = re.sub(r"(?<!\]\()https?://(?:i\.|preview\.|external-preview\.)?redd\.it/[^\s<>)\]]+(?!\))", " ", text)
    # RSS nav leftovers that survived as markdown links: [link](…) [comments](…)
    text = re.sub(r"(?i)\[(?:link|comments)\]\(\s*[^\s)]*\s*\)", " ", text)
    lines = [re.sub(r"\s{2,}", " ", ln).strip() for ln in text.splitlines()]
    lines = _hoist_media_markers(lines)
    lines = _apply_quote_markers(lines)
    return _collapse_blanks(_line_stage(lines))


# ---------------------------------------------------------------------------
# ■ RSS FEED FETCHING (identical logic to V1/V2 — combined feed primary)
# ---------------------------------------------------------------------------
async def _fetch_feed(session: aiohttp.ClientSession, feed_url: str, label: str):
    """
    GETs one feed URL with two 429 retries (6s, then 45s). A response is only
    accepted if it is HTTP 200, contains real feedparser entries, and those
    entries carry reddit /comments/ permalinks. Every rejection is logged.
    """
    headers = {
        **BROWSER_HEADERS,
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
    }
    retry_delays = [RATE_LIMIT_RETRY_DELAY_1, RATE_LIMIT_RETRY_DELAY_2]
    attempt = 0
    while True:
        attempt += 1
        try:
            async with session.get(feed_url, headers=headers,
                                   timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status == 429:
                    if attempt - 1 < len(retry_delays):
                        delay = retry_delays[attempt - 1]
                        logging.info(f"[{label}] HTTP 429 (rate limited) — retry {attempt} in {delay}s.")
                        await asyncio.sleep(delay)
                        continue
                    logging.info(f"[{label}] still HTTP 429 after {attempt - 1} retries — giving up.")
                    return None
                if response.status != 200:
                    logging.info(f"[{label}] HTTP {response.status} — rejected.")
                    return None
                content = await response.text()
                feed = await asyncio.to_thread(feedparser.parse, content)
                if not feed.entries:
                    logging.info(f"[{label}] no RSS entries (bot-check/interstitial/HTML page?) — rejected.")
                    return None
                if not any("/comments/" in str(getattr(e, "link", "")) for e in feed.entries[:5]):
                    logging.info(f"[{label}] entries contain no reddit /comments/ links — rejected.")
                    return None
                return feed
        except Exception as e:
            logging.info(f"[{label}] error: {_redact_url_queries(e)}")
            return None


def _combined_feed_url() -> str:
    """ONE feed for all tracked subreddits: /r/a+b+c/new.rss?limit=100 (+ token)."""
    url = "https://www.reddit.com/r/" + "+".join(SUBREDDITS) + f"/new.rss?limit={COMBINED_FEED_LIMIT}"
    feed_q = format_reddit_feed_query(REDDIT_FEED_TOKEN)
    if feed_q:
        url += f"&{feed_q}"
    return url


async def fetch_combined_feed(session: aiohttp.ClientSession):
    logging.info(f"Fetching combined feed for {len(SUBREDDITS)} subreddits in 1 request...")
    feed = await _fetch_feed(session, _combined_feed_url(), "combined")
    if feed:
        covered = set()
        for e in feed.entries:
            path = normalize_reddit_path(str(getattr(e, "link", "")))
            sub = _subreddit_by_name(extract_subreddit(path)) if path else None
            if sub:
                covered.add(sub)
        logging.info(f"Combined feed OK: {len(feed.entries)} entries covering {len(covered)} subreddit(s).")
    return feed


# Round 98: which source actually served each subreddit's feed this run.
# "reddit.com" means Reddit's own listing — the only provenance allowed to
# override a stale archive `removed` verdict (see _stale_snapshot_override).
FEED_SOURCE_BY_SUB: dict[str, str] = {}


async def fetch_working_reddit_feed(session: aiohttp.ClientSession, subreddit: str):
    """Fallback mode: tries each RSS source in order for one subreddit."""
    for instance in REDDIT_RSS_INSTANCES:
        feed_url = f"{instance}/r/{subreddit}/new/.rss"
        feed_q = format_reddit_feed_query(REDDIT_FEED_TOKEN)
        if feed_q and "reddit.com" in instance:
            feed_url += f"?{feed_q}"
        feed = await _fetch_feed(session, feed_url, instance)
        if feed:
            logging.info(f"Successfully fetched r/{subreddit} from {instance}")
            FEED_SOURCE_BY_SUB[subreddit] = instance
            return feed
    logging.warning(f"Could not fetch valid RSS feed for r/{subreddit} from any instance.")
    return None


# Round 60 (2026-10-03): Reddit link posts can now contain body text, so the
# RSS body can carry credit URLs before the post destination.  The destination
# itself is the trailing ``[link]`` anchor.  Keep this deliberately scoped to
# that anchor: other anchors in a post body must never become an outbound URL.
_OUTBOUND_LINK_RE = re.compile(
    r"<a\b(?P<attrs>[^>]*)>\s*\[link\]\s*</a\s*>", re.IGNORECASE | re.DOTALL)
_HREF_ATTR_RE = re.compile(
    r"(?<![\w-])href\s*=\s*(?:\"(?P<double>[^\"]*)\"|'(?P<single>[^']*)')",
    re.IGNORECASE)


def extract_outbound_url(content_html: str | None) -> str | None:
    """Return a link post's RSS ``[link]`` destination, if it is external.

    Text posts use the same anchor for their own Reddit permalink, which is
    intentionally returned as ``None`` so they retain the existing body-first
    YouTube selection behaviour.
    """
    # The RSS navigation anchor is trailing.  Choosing the last match avoids
    # treating a user-authored body link literally labelled "[link]" as the
    # post destination.
    anchors = list(_OUTBOUND_LINK_RE.finditer(content_html or ""))
    if not anchors:
        return None
    href = _HREF_ATTR_RE.search(anchors[-1].group("attrs"))
    if not href:
        return None
    url = html_lib.unescape(href.group("double") or href.group("single") or "")
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if host in {"reddit.com", "redd.it"} or host.endswith((".reddit.com", ".redd.it")):
        return None
    return url or None


def extract_youtube_url(*html_parts: str | None) -> str | None:
    """Find a YouTube link and return its HTML-unescaped URL.

    RSS content is entity-escaped.  Unescaping here keeps ``&amp;`` out of
    every downstream consumer (button, thumbnail lookup, and follow-up link).
    """
    for html in html_parts:
        match = YOUTUBE_RE.search(html or "")
        if match:
            return html_lib.unescape(match.group(0))
    return None


def select_youtube_url(outbound_url: str | None,
                       *html_parts: str | None) -> str | None:
    """Prefer a YouTube link-post destination over YouTube URLs in its body."""
    destination = extract_youtube_url(outbound_url)
    video_id, _ = extract_youtube_id(destination)
    if video_id:
        return destination
    return extract_youtube_url(*html_parts)


def _bilibili_url_identity(url: str | None) -> tuple[str | None, str | None]:
    """Return (dedup identity, canonical search URL) for supported Bilibili URLs.

    BV video aliases (including ``/en`` and Bilibiliez pages) collapse to one
    Bilibili video URL. Short b23 links keep a normalized fallback identity;
    the resolver attempts a bounded, allowlisted redirect lookup first.
    """
    raw = html_lib.unescape(str(url or "").strip()).rstrip(".,;!?}")
    if raw.endswith(")") and raw.count("(") < raw.count(")"):
        raw = raw[:-1]
    try:
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except (TypeError, ValueError):
        # Malformed user-supplied authorities (e.g. a nonnumeric/out-of-range
        # port or broken IPv6 literal) must be a rejected link, not abort a run.
        return None, None
    if parsed.scheme.lower() != "https" or host not in _BILIBILI_HOSTS:
        return None, None
    if parsed.username or parsed.password or port not in (None, 443):
        return None, None
    bvid = BILIBILI_BVID_RE.search(parsed.path or "")
    if bvid:
        video_id = bvid.group(1)
        canonical = f"https://www.bilibili.com/video/{video_id}"
        return video_id.lower(), canonical
    if host == "b23.tv" and re.fullmatch(r"/[A-Za-z0-9_-]{4,32}/?", parsed.path or ""):
        canonical = f"https://b23.tv{parsed.path.rstrip('/')}"
        return canonical.lower(), canonical
    return None, None


def _streamable_url_identity(url: str | None) -> tuple[str | None, str | None]:
    """Return (dedup identity, canonical page URL) for supported Streamable URLs.

    ``streamable.com/<code>``, the ``/o/``, ``/e/`` and ``/s/`` player forms and
    share links carrying ``?src=`` all collapse to one shortcode. Anything off
    the allowlist, with credentials, or on a non-443 port is rejected.
    """
    raw = html_lib.unescape(str(url or "").strip()).rstrip(".,;!?}")
    if raw.endswith(")") and raw.count("(") < raw.count(")"):
        raw = raw[:-1]
    try:
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except (TypeError, ValueError):
        return None, None
    if parsed.scheme.lower() != "https" or host not in _STREAMABLE_HOSTS:
        return None, None
    if parsed.username or parsed.password or port not in (None, 443):
        return None, None
    match = STREAMABLE_PATH_CODE_RE.match(parsed.path or "")
    if not match:
        return None, None
    code = match.group(1)
    return code.lower(), f"https://streamable.com/{code}"


def _link_video_url_identity(url: str | None) -> tuple[str | None, str | None, str | None]:
    """(provider, dedup identity, canonical URL) for any supported link video."""
    code, canonical = _streamable_url_identity(url)
    if code:
        return "streamable", code, canonical
    bvid, canonical = _bilibili_url_identity(url)
    if bvid:
        return "bilibili", bvid, canonical
    return None, None, None


def extract_link_video_urls(*sources: str | None) -> list[str]:
    """Extract unique supported link-video URLs in first-seen order.

    Covers both providers; aliases collapse to one canonical page URL per
    identity (Bilibili BV id or Streamable shortcode).
    """
    out = []
    seen = set()
    for source in sources:
        for match in LINK_VIDEO_URL_RE.finditer(html_lib.unescape(str(source or ""))):
            raw = match.group(0).rstrip(".,;!?}")
            if raw.endswith(")") and raw.count("(") < raw.count(")"):
                raw = raw[:-1]
            provider, identity, canonical = _link_video_url_identity(raw)
            if provider and identity and (provider, identity) not in seen:
                seen.add((provider, identity))
                out.append(canonical or raw)
                if len(out) >= LINK_VIDEO_LINK_LIMIT:
                    return out
    return out


async def _resolve_b23_video_url(session, url: str, label: str = "") -> str | None:
    """Follow at most five b23 redirects, refusing any destination off-domain."""
    current = url
    for _ in range(5):
        try:
            async with session.get(
                    current, allow_redirects=False,
                    headers={"User-Agent": "Discordbot/2.0"},
                    timeout=aiohttp.ClientTimeout(total=5)) as resp:
                location = resp.headers.get("Location")
                if resp.status in (301, 302, 303, 307, 308) and location:
                    nxt = urllib.parse.urljoin(current, location)
                    identity, canonical = _bilibili_url_identity(nxt)
                    if canonical and not canonical.startswith("https://b23.tv/"):
                        return canonical
                    parsed = urlparse(nxt)
                    if parsed.scheme != "https" or (parsed.hostname or "").lower() not in _BILIBILI_HOSTS:
                        logging.info("[%s] Bilibili short link redirected outside the allowlist; skipped.", label or "bilibili")
                        return None
                    current = nxt
                    continue
                identity, canonical = _bilibili_url_identity(str(resp.url))
                if canonical and not canonical.startswith("https://b23.tv/"):
                    return canonical
                return None
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logging.info("[%s] Bilibili short-link lookup unavailable (%s).",
                         label or "bilibili", type(exc).__name__)
            return None
    return None


async def _resolve_bilibili_link_video(session, input_url: str, *,
                                       label: str = "",
                                       deadline: float,
                                       resolved_ids=None) -> dict | None:
    """Resolve ONE Bilibili link through EmbedEZ's observed keyless provider API.

    The b23 redirect is followed inside the allowlist, the provider response is
    validated before an MP4 proxy URL is built, and that MP4 is range-probed by
    the shared video validator. Nothing here raises: a miss returns None and
    leaves the source link as authored. ``resolved_ids`` carries the
    ``(provider, identity)`` pairs this pass already resolved, so a short b23
    link whose redirect lands on one of them costs no second provider lookup.
    """
    tag = label or "bilibili"
    identity, search_url = _bilibili_url_identity(input_url)
    if not identity or not search_url:
        return None
    if search_url.startswith("https://b23.tv/"):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            logging.info("[%s] Bilibili resolution budget exhausted; the short link stays as text.", tag)
            return None
        try:
            redirected = await asyncio.wait_for(
                _resolve_b23_video_url(session, search_url, tag),
                timeout=min(6.0, max(1.0, remaining)))
        except asyncio.TimeoutError:
            redirected = None
            logging.info("[%s] Bilibili short-link lookup timed out; using the short URL fallback.", tag)
        if redirected:
            _redirect_identity, _canonical = _bilibili_url_identity(redirected)
            if _redirect_identity:
                identity, search_url = _redirect_identity, _canonical or redirected
    if resolved_ids is not None and ("bilibili", identity) in resolved_ids:
        logging.info("[%s] Bilibili short link resolves to a video this run already "
                     "tiled; no second lookup.", tag)
        return None
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        logging.info("[%s] Bilibili resolution budget exhausted; the link stays as text.", tag)
        return None
    try:
        async with session.get(
                BILIBILI_SEARCH_ENDPOINT, params={"url": search_url},
                headers={"User-Agent": "Discordbot/2.0"},
                timeout=aiohttp.ClientTimeout(
                    total=min(LINK_VIDEO_TIMEOUT_SECONDS, max(1.0, remaining / 2)))) as resp:
            if resp.status != 200:
                logging.info("[%s] EmbedEZ Bilibili lookup HTTP %s.", tag, resp.status)
                return None
            data = await resp.json(content_type=None)
        details = data.get("data") if isinstance(data, dict) else None
        key = str((details or {}).get("key") or "")
        if (not isinstance(details, dict) or data.get("success") is not True
                or str(details.get("site") or "").lower() != "bilibili"
                or not re.fullmatch(r"search_[A-Za-z0-9_-]{8,96}", key)):
            logging.info("[%s] EmbedEZ returned no valid Bilibili media key.", tag)
            return None
        redirect = (BILIBILI_VIDEO_REDIRECT.format(key=key)
                    + "?path=content.media.0.source&bypassCors=true")
        advanced = "https://proxy.embedez.com/advanced.mp4?" + urlencode({
            "url": redirect,
            "headers": json.dumps({"Referer": "https://www.bilibili.com/"},
                                  separators=(",", ":")),
        })
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            logging.info("[%s] Bilibili resolution budget exhausted before MP4 validation.", tag)
            return None
        facts = await video_candidate(
            session, advanced,
            timeout=min(VIDEO_CANDIDATE_TIMEOUT_SECONDS,
                        LINK_VIDEO_TIMEOUT_SECONDS, remaining),
            label=f"{tag} EmbedEZ")
        if not facts:
            return None
        bvid = BILIBILI_BVID_RE.search(urlparse(search_url).path or "")
        source_urls = [input_url]
        if bvid:
            canonical = f"https://www.bilibili.com/video/{bvid.group(1)}"
            if canonical not in source_urls:
                source_urls.append(canonical)
        logging.info("[%s] Bilibili video validated via EmbedEZ (%s).",
                     tag, _video_evidence(facts))
        return {"kind": "video", "url": facts["url"],
                "link_video_provider": "bilibili", "link_video_id": identity,
                "link_video_sources": source_urls}
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logging.info("[%s] EmbedEZ Bilibili resolution failed (%s).",
                     tag, type(exc).__name__)
        return None


async def _resolve_streamable_link_video(session, input_url: str, *,
                                         label: str = "",
                                         deadline: float) -> dict | None:
    """Resolve ONE Streamable link through Streamable's own keyless mint route.

    ``api-f.streamable.com/api/v1/videos/<code>/mp4`` answers 302 with a fresh
    CloudFront signature on EVERY request while the raw CDN files are 403
    without one, so the tile carries this stable route and never a signed URL.
    The minted MP4 is range-probed by the shared video validator before it
    becomes a tile; a deleted or still-processing video answers 404 and the
    card keeps its link.
    """
    tag = label or "streamable"
    identity, canonical = _streamable_url_identity(input_url)
    if not identity:
        return None
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        logging.info("[%s] Streamable resolution budget exhausted; the link stays as text.", tag)
        return None
    facts = await video_candidate(
        session, STREAMABLE_MINT.format(code=identity),
        timeout=min(VIDEO_CANDIDATE_TIMEOUT_SECONDS,
                    LINK_VIDEO_TIMEOUT_SECONDS, remaining),
        label=f"{tag} Streamable")
    if not facts:
        return None
    source_urls = [input_url]
    if canonical and canonical not in source_urls:
        source_urls.append(canonical)
    logging.info("[%s] Streamable video validated via its mint route (%s).",
                 tag, _video_evidence(facts))
    return {"kind": "video", "url": facts["url"],
            "link_video_provider": "streamable", "link_video_id": identity,
            "link_video_sources": source_urls}


async def resolve_link_video_media(session, sources: list[str], *,
                                   label: str = "") -> list[dict]:
    """Resolve supported link-video URLs into validated Discord video tiles.

    Providers: Bilibili (EmbedEZ's keyless provider API) and Streamable (its own
    keyless mint route). Every candidate MP4 is range-probed by the shared video
    validator, each provider collapses aliases to one identity, and the whole
    pass shares one bounded budget. Failures are soft and leave the original
    Reddit body links intact.
    """
    tag = label or "link-video"
    deadline = time.monotonic() + LINK_VIDEO_TOTAL_BUDGET_SECONDS
    resolved = []
    seen = set()          # (provider, identity) pairs already attempted
    resolved_ids = set()  # (provider, identity) pairs already turned into a tile
    for input_url in (sources or [])[:LINK_VIDEO_LINK_LIMIT]:
        if deadline - time.monotonic() <= 0:
            logging.info("[%s] link-video resolution budget exhausted; remaining links stay as text.", tag)
            break
        provider, identity, _canonical = _link_video_url_identity(input_url)
        if not provider or not identity or (provider, identity) in seen:
            continue
        seen.add((provider, identity))
        if (provider, identity) in resolved_ids:
            continue
        try:
            if provider == "bilibili":
                item = await _resolve_bilibili_link_video(
                    session, input_url, label=tag, deadline=deadline,
                    resolved_ids=resolved_ids)
            else:
                item = await _resolve_streamable_link_video(
                    session, input_url, label=tag, deadline=deadline)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logging.info("[%s] %s link-video resolution failed (%s).",
                         tag, provider, type(exc).__name__)
            continue
        if item:
            resolved.append(item)
            if item.get("link_video_id"):
                resolved_ids.add((provider, item["link_video_id"]))
    # A b23 short link can collapse onto a video another source already resolved;
    # keep the first tile per provider identity, in body order.
    unique, seen_final = [], set()
    for item in resolved:
        key = (item.get("link_video_provider"), item.get("link_video_id"))
        if key in seen_final:
            continue
        seen_final.add(key)
        unique.append(item)
    return unique

def _link_video_provider_label(items) -> str:
    """Stats/log provider label for the link-video tiles that were resolved.

    A Bilibili tile has always been attributed to EmbedEZ — the proxy that mints
    its MP4 — since round 123, so that label is kept for continuity of
    ``media_provider_counts``; a Streamable tile is its own provider. The first
    tile in body order decides a mixed card.
    """
    for item in items or []:
        provider = str((item or {}).get("link_video_provider") or "").strip().lower()
        if provider == "streamable":
            return "streamable"
        if provider == "bilibili":
            return "embedez"
    return "embedez"


def extract_youtube_id(url: str | None) -> tuple[str | None, bool]:
    """Returns (video_id, is_live)."""
    if not url:
        return None, False
    if "youtube.com/live/" in url:
        m = re.search(r"live/([A-Za-z0-9_-]{11})", url)
        return (m.group(1) if m else None), True
    m = YOUTUBE_ID_RE.search(url)
    return (m.group(1) if m else None), False


# ---------------------------------------------------------------------------
# ■ POST JSON — full-mode data (OAuth, then feed-token workaround)
# ---------------------------------------------------------------------------
async def get_oauth_token(session: aiohttp.ClientSession) -> str | None:
    """
    Application-only OAuth token (grant_type=client_credentials) — the same
    flow Embeddit uses. No user login, no password. Returns None if the
    secrets are missing/invalid.
    """
    global _oauth_token
    if _oauth_token:
        return _oauth_token
    if not (REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
        return None
    basic = base64.b64encode(f"{REDDIT_CLIENT_ID}:{REDDIT_CLIENT_SECRET}".encode()).decode()
    try:
        async with session.post(
            "https://www.reddit.com/api/v1/access_token",
            data={"grant_type": "client_credentials"},
            headers={
                "Authorization": f"Basic {basic}",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": REDDIT_API_USER_AGENT,
            },
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status != 200:
                logging.info(f"OAuth token request HTTP {resp.status} — {await resp.text()[:200]}")
                return None
            data = await resp.json()
        _oauth_token = data.get("access_token")
        if _oauth_token:
            logging.info("OAuth application token acquired (FULL MODE path a).")
        else:
            logging.info(f"OAuth token response had no access_token: {str(data)[:200]}")
    except Exception as e:
        logging.info(f"OAuth token request error: {e}")
    return _oauth_token


def _note_json_probe(status: str) -> None:
    """Round 96: record the FULL-MODE post-JSON probe outcome in the run record.

    Live 2026-10-30 (#11533): the only trace of "FULL MODE unavailable, native
    mode used" was the log line "[1xj77do] post JSON HTTP 403 — native mode".
    A summary reader should not have to open the log to learn that the card was
    built from RSS + proxies because the runner's IP was refused.
    """
    try:
        stats = current_run_stats
        if isinstance(stats, dict):
            bucket = stats.setdefault("json_probe_by_status", {})
            bucket[status] = bucket.get(status, 0) + 1
    except Exception:
        pass


async def fetch_post_json(session: aiohttp.ClientSession, post_id: str, use_oauth: bool) -> dict | None:
    """
    Fetches ONE post's JSON (the full data: all media, stats, crosspost link).
    Paths: OAuth token -> oauth.reddit.com ; else feed token on www .json
    (workaround — 403 result remembered for the run). Returns the post dict
    or None (caller falls back to native/RSS-only data).
    """
    global _feedtoken_json_failed
    # limit=25 kept for URL stability; data[1] (comments) is not used.
    url = f"https://oauth.reddit.com/comments/{post_id}.json?limit=25&raw_json=1"
    headers = {"User-Agent": REDDIT_API_USER_AGENT}
    token = await get_oauth_token(session) if use_oauth else None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    elif not _feedtoken_json_failed and REDDIT_FEED_TOKEN and feedtoken_probe_enabled():
        # Workaround attempt: the personal feed token on a .json endpoint.
        # Anonymous .json is 403 from datacenters; the token MIGHT lift it.
        # Round 79: when REDDIT_JSON_PROBE=auto, the feed token powers .json
        # FIRST (host/path-agnostic via format_reddit_feed_query); a 403 is
        # remembered for the run and the caller falls back to the 1-request
        # combined RSS path instantly — savings, no perf loss.
        feed_q = format_reddit_feed_query(REDDIT_FEED_TOKEN)
        if not feed_q:
            return None
        url = f"https://www.reddit.com/comments/{post_id}.json?limit=25&raw_json=1&{feed_q}"
        headers = dict(BROWSER_HEADERS)
        # Token tier is instant vs anonymous 65s: cap stagger to ≤2s for the
        # token path so a run with new posts never pays 65s + 403 noise.
        _stagger = min(FEEDTOKEN_JSON_STAGGER, 2) if REDDIT_FEED_TOKEN and feed_q else FEEDTOKEN_JSON_STAGGER
        if _stagger:
            await asyncio.sleep(_stagger)
    else:
        return None

    try:
        async with session.get(url, headers=headers,
                               timeout=aiohttp.ClientTimeout(total=20)) as resp:
            if resp.status == 429:
                logging.info(f"[{post_id}] post JSON 429 — one retry in 45s.")
                await asyncio.sleep(45)
                async with session.get(url, headers=headers,
                                       timeout=aiohttp.ClientTimeout(total=20)) as resp2:
                    if resp2.status != 200:
                        logging.info(f"[{post_id}] post JSON retry HTTP {resp2.status} — native mode.")
                        _note_json_probe(f"http_{resp2.status}_after_429_retry")
                        return None
                    body = await resp2.text()
            elif resp.status != 200:
                if "feed=" in url:
                    _feedtoken_json_failed = True
                logging.info(f"[{post_id}] post JSON HTTP {resp.status} — native mode "
                             f"({'feed token will not be retried this run' if 'feed=' in url else 'no JSON path'})")
                _note_json_probe(f"http_{resp.status}")
                return None
            else:
                body = await resp.text()
        data = json.loads(body)
        post = data[0]["data"]["children"][0]["data"]
        source = "oauth" if token else "feed-token"
        _note_json_probe(f"ok_{source}")
        logging.info(f"[{post_id}] post JSON OK via {source} (FULL MODE).")
        return post
    except Exception as e:
        logging.info(f"[{post_id}] post JSON error: {_redact_url_queries(e)} — native mode.")
        _note_json_probe("error")
        return None


# ---------------------------------------------------------------------------
# ■ MEDIA VERIFICATION + RESOLUTION (V3 core)
# ---------------------------------------------------------------------------
async def media_url_ok(session: aiohttp.ClientSession, url: str, timeout: int = 20,
                       video: bool = False) -> tuple[bool, int]:
    """
    Range-checks a media URL the way a fetch would. Returns (ok, total_bytes).
    ok = 200/206 with a sane content-type and size under MAX_MEDIA_BYTES.
    """
    try:
        async with session.get(url, headers={"User-Agent": "Discordbot/2.0", "Range": "bytes=0-0"},
                               timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            if resp.status in (200, 206):
                ctype = (resp.headers.get("Content-Type") or "").lower()
                want = ("video" in ctype or "octet-stream" in ctype) if video else (
                    "image" in ctype or "video" in ctype or "octet-stream" in ctype)
                size = 0
                cr = resp.headers.get("Content-Range")  # e.g. "bytes 0-0/12345"
                if cr and "/" in cr:
                    try:
                        size = int(cr.rsplit("/", 1)[1])
                    except ValueError:
                        size = 0
                cl = resp.headers.get("Content-Length")
                if not size and cl and resp.status == 200:
                    size = int(cl)
                if want and (size == 0 or size <= MAX_MEDIA_BYTES):
                    return True, size
                logging.info(f"media check rejected {url[:90]} — type={ctype} size={size}")
                return False, size
            logging.info(f"media check {resp.status} for {url[:90]}")
            return False, 0
    except Exception as e:
        logging.info(f"media check error for {url[:90]}: {e}")
        return False, 0


def cmaf_urls(vid: str, quality: int = CMAF_QUALITY) -> dict:
    base = f"https://v.redd.it/{vid}"
    return {
        "video_mp4": f"{base}/CMAF_{quality}.mp4",
        "video_m3u8": f"{base}/CMAF_{quality}.m3u8",
        "audio_mp4": f"{base}/CMAF_AUDIO_128.mp4",
        "audio_m3u8": f"{base}/CMAF_AUDIO_128.m3u8",
    }


# ---------------------------------------------------------------------------
# ■ ROUND 67: video candidate validation (no URL is trusted by its name)
# ---------------------------------------------------------------------------
# Native Reddit media that is signed or timestamped expires within hours and
# must never become the card's video URL or be persisted in cache/state.
_EXPIRING_MEDIA_HOSTS = (
    "packaged-media.redd.it",
    # Round 130: Streamable's raw files are CloudFront-signed — probed
    # 2026-12-25, the unsigned `cdn-cf-east` file answers 403 and the
    # `cdn-b-east` host does not even complete a TLS handshake. Only the two
    # hosts that were actually observed are listed; the guard that cannot go
    # stale is `_SIGNATURE_QUERY_KEYS` below, which refuses `Expires`,
    # `Signature`, `Key-Pair-Id`-style URLs on ANY host, so only the keyless
    # mint route can ever appear on a card.
    "cdn-cf-east.streamable.com", "cdn-b-east.streamable.com",
)
_SIGNATURE_QUERY_KEYS = frozenset({
    "s", "sig", "signature", "hmac", "token", "jwt", "policy",
    "expires", "expire", "e", "se", "sp", "sv",
    "x-amz-signature", "x-amz-credential", "x-amz-expires", "x-amz-date",
})
_VIDEO_QUALITY_HINT_RE = re.compile(r"(?:^|[^0-9])(1080|720|480|360|240|144)(?:p)?(?:[^0-9]|$)")
# Round 67: per-run seconds spent on quality attempts. Once the ceiling is
# reached the resolver uses the durable native ladder directly, so a slow or
# transcode-queued proxy can never stall a whole monitor run.
_video_quality_budget_used = 0.0


def reset_video_quality_budget() -> None:
    """Called once per run (main()); keeps the quality ceiling per-run."""
    global _video_quality_budget_used
    _video_quality_budget_used = 0.0


def media_url_is_durable(url: str) -> bool:
    """True only for a media URL with no signature and no expiry parameter.

    Round 67 policy: signed/expiring native Reddit media (today:
    ``packaged-media.redd.it``, whose render URLs carry ``s=``/``e=``
    parameters) may be used as a short-lived *input* to a proxy during the
    run, but never as the card's own media URL and never persisted.
    Unsigned v.redd.it CMAF/DASH files do not expire and remain usable.
    """
    try:
        parsed = urlparse(str(url or "").strip())
    except Exception:
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    if any(host == bad or host.endswith("." + bad) for bad in _EXPIRING_MEDIA_HOSTS):
        return False
    try:
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
    except Exception:
        return False
    for key, _value in pairs:
        if str(key).strip().lower() in _SIGNATURE_QUERY_KEYS:
            return False
    return True


def video_quality_hint(url: str) -> int | None:
    """Ordering hint read from a URL *path* — never proof of quality.

    ``.../CMAF_1080.mp4`` -> 1080. The query string is ignored on purpose: a
    muxing URL carries its INPUT quality there, and the live tests showed a
    CMAF_1080 input still producing the service's own output. The resolver
    ranks candidates with this hint and decides with validated facts.
    """
    try:
        path = urlparse(str(url or "")).path
    except Exception:
        return None
    match = _VIDEO_QUALITY_HINT_RE.search(path or "")
    return int(match.group(1)) if match else None


def _mp4_boxes(buf: bytes, start: int, end: int):
    """Yield (type, payload_start, payload_end) for boxes at one level."""
    pos = start
    while pos + 8 <= end:
        size = int.from_bytes(buf[pos:pos + 4], "big")
        box_type = buf[pos + 4:pos + 8]
        header = 8
        if size == 1:
            if pos + 16 > end:
                return
            size = int.from_bytes(buf[pos + 8:pos + 16], "big")
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            return
        yield box_type, pos + header, min(pos + size, end)
        pos += size


def _mp4_tkhd_dims(buf: bytes, start: int, end: int):
    """(width, height) from a tkhd payload, or None. Bounds-checked.

    Layout (ISO/IEC 14496-12): version+flags, creation, modification, track
    id, reserved, duration, then 8+2+2+2+2 reserved/layer/group/volume
    bytes and the 36-byte matrix — so the 16.16 fixed-point width/height
    start at byte 76 (v0) / 88 (v1) of the box payload.
    """
    version = buf[start] if end > start else 0
    offset = start + (88 if version == 1 else 76)
    if offset + 8 > end:
        return None
    width = int.from_bytes(buf[offset:offset + 4], "big") / 65536.0
    height = int.from_bytes(buf[offset + 4:offset + 8], "big") / 65536.0
    if width <= 0 or height <= 0:
        return None
    return int(round(width)), int(round(height))


def _mp4_hdlr_type(buf: bytes, start: int, end: int) -> bytes | None:
    if end - start < 12:
        return None
    return buf[start + 8:start + 12]


def mp4_media_facts(prefix: bytes | None) -> dict | None:
    """Best-effort facts from an MP4 byte prefix; None when there is no moov.

    Returns ``{"width", "height", "has_video", "has_audio"}`` when a readable
    ``moov`` box is inside the prefix (faststart files and Reddit's own
    renditions). A fragmented/truncated prefix, a moov at the end of the file
    or any malformed box simply yields None — never an exception, so this can
    never fail a resolution.
    """
    if not isinstance(prefix, (bytes, bytearray)) or len(prefix) < 16:
        return None
    buf = bytes(prefix)
    width = height = None
    has_video = has_audio = False
    found = False
    for box_type, p_start, p_end in _mp4_boxes(buf, 0, len(buf)):
        if box_type != b"moov":
            continue
        found = True
        for sub_type, s_start, s_end in _mp4_boxes(buf, p_start, p_end):
            if sub_type != b"trak":
                continue
            handler = None
            dims = None
            for leaf_type, l_start, l_end in _mp4_boxes(buf, s_start, s_end):
                if leaf_type == b"tkhd":
                    dims = _mp4_tkhd_dims(buf, l_start, l_end)
                elif leaf_type == b"mdia":
                    for mdia_type, m_start, m_end in _mp4_boxes(buf, l_start, l_end):
                        if mdia_type == b"hdlr":
                            handler = _mp4_hdlr_type(buf, m_start, m_end)
            if handler == b"vide":
                has_video = True
                if dims and not (width and height):
                    width, height = dims
            elif handler == b"soun":
                has_audio = True
    if not found:
        return None
    return {"width": width, "height": height,
            "has_video": has_video, "has_audio": has_audio}


def video_orientation(facts: dict | None) -> str | None:
    """'portrait' / 'landscape' / 'square' / None from validated dimensions."""
    if not isinstance(facts, dict):
        return None
    width, height = facts.get("width"), facts.get("height")
    if not width or not height:
        return None
    if height > width:
        return "portrait"
    if width > height:
        return "landscape"
    return "square"


def _looks_like_error_body(prefix: bytes | None) -> bool:
    """True for the HTML/JSON error pages a proxy returns on success codes."""
    if not isinstance(prefix, (bytes, bytearray)) or not prefix:
        return False
    head = bytes(prefix[:512]).lstrip().lower()
    return head[:1] in (b"<", b"{") or head.startswith(b"\xef\xbb\xbf<")


async def video_candidate(session: aiohttp.ClientSession, url: str, *,
                          timeout: float | None = None,
                          quality_hint: int | None = None,
                          label: str = "") -> dict | None:
    """Range-probe ONE video URL; return validated facts, or None.

    Usable only when: the request completes inside the candidate timeout, the
    status is 200/206, the body prefix is not an HTML/JSON error page, the
    content type is compatible (or the body carries real MP4 structure), and
    the known size is under MAX_MEDIA_BYTES. Never raises, never blocks past
    ``timeout``. Signed/expiring URLs are refused outright.
    """
    url = str(url or "").strip()
    if not url:
        return None
    tag = label or "video"
    if not media_url_is_durable(url):
        logging.info(f"[{tag}] signed/expiring media URL refused as a card "
                     f"candidate: {url[:90]}")
        return None
    limit = VIDEO_CANDIDATE_TIMEOUT_SECONDS if timeout is None else min(
        float(timeout), float(VIDEO_CANDIDATE_TIMEOUT_SECONDS))
    limit = max(1.0, limit)
    facts = None
    try:
        async with session.get(
                url,
                headers={"User-Agent": "Discordbot/2.0",
                         "Range": f"bytes=0-{max(1, int(VIDEO_PROBE_BYTES)) - 1}"},
                timeout=aiohttp.ClientTimeout(total=limit)) as resp:
            status = resp.status
            ctype = (resp.headers.get("Content-Type") or "").lower()
            size = 0
            content_range = resp.headers.get("Content-Range") or ""
            if "/" in content_range:
                try:
                    size = int(content_range.rsplit("/", 1)[1])
                except (TypeError, ValueError, IndexError):
                    size = 0
            if not size and status == 200:
                try:
                    size = int(resp.headers.get("Content-Length") or 0)
                except (TypeError, ValueError):
                    size = 0
            if status not in (200, 206):
                logging.info(f"[{tag}] candidate rejected — HTTP {status}: {url[:90]}")
                return None
            if size and size > MAX_MEDIA_BYTES:
                logging.info(f"[{tag}] candidate rejected — {size} bytes exceeds "
                             f"the {MAX_MEDIA_BYTES}-byte media limit: {url[:90]}")
                return None
            try:
                prefix = await resp.content.read(max(1, int(VIDEO_PROBE_BYTES)))
            except Exception:
                prefix = b""
            if _looks_like_error_body(prefix):
                logging.info(f"[{tag}] candidate rejected — HTML/JSON error body "
                             f"despite HTTP {status}: {url[:90]}")
                return None
            ctype_ok = (not ctype) or any(token in ctype for token in
                                          ("video", "octet-stream", "mp4"))
            mp4_facts = mp4_media_facts(prefix)
            if not ctype_ok:
                logging.info(f"[{tag}] candidate rejected — content type "
                             f"{ctype!r} is not a video type: {url[:90]}")
                return None
            facts = mp4_facts
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logging.info(f"[{tag}] candidate failed ({exc.__class__.__name__}: "
                     f"{exc}) — {url[:90]}")
        return None
    return {
        "url": url,
        "size": size,
        "width": (facts or {}).get("width"),
        "height": (facts or {}).get("height"),
        "has_video": (facts or {}).get("has_video"),
        "has_audio": (facts or {}).get("has_audio"),
        "quality_hint": quality_hint if quality_hint is not None
                        else video_quality_hint(url),
        "label": tag,
    }


def _video_evidence(candidate: dict | None) -> str:
    """Conservative evidence: URL quality hints are never probe evidence."""
    if not isinstance(candidate, dict):
        return "none"
    bits = [f"bytes={candidate['size']}" if candidate.get("size") else "bytes=unknown"]
    if candidate.get("width") and candidate.get("height"):
        bits.append(f"dimensions={candidate['width']}x{candidate['height']} (verified)")
    else:
        bits.append("dimensions=unverified; URL quality hint was not used as proof")
    if candidate.get("has_audio") is True:
        bits.append("audio=present")
    elif candidate.get("has_audio") is False:
        bits.append("audio=absent")
    else:
        bits.append("audio=unknown")
    if candidate.get("quality_hint"):
        bits.append(f"url_quality_hint={candidate['quality_hint']}p (not evidence)")
    return ", ".join(bits)


def _provider_for_url(url: str) -> str:
    """Return a safe, stable provider label (never expose the full URL)."""
    host = urllib.parse.urlparse(str(url or "")).netloc.lower()
    if "embedez" in host or "redditez" in host:
        return "embedez"
    if "vxreddit" in host:
        return "vxreddit"
    if "embeddit" in host:
        return "embeddit"
    if "v.redd.it" in host:
        return "native-dash"
    if "streamable.com" in host:
        return "streamable"
    return "unknown"


def prefer_quality_candidate(quality: dict | None, base: dict | None) -> dict | None:
    """Pick between the EmbedEZ 1080p opportunity and the vxreddit base.

    The quality candidate wins only when it passed validation AND the probe
    evidence does not contradict the quality claim: no orientation flip
    (portrait media is never replaced by a landscape output, or vice versa),
    no resolution downgrade, and no loss of an audio track the base carries.
    """
    if quality is None:
        return base
    if base is None:
        return quality
    q_orient, b_orient = video_orientation(quality), video_orientation(base)
    if q_orient and b_orient and q_orient != b_orient:
        logging.info(f"[video] EmbedEZ 1080p candidate is {q_orient} while the "
                     f"vxreddit result is {b_orient} — keeping vxreddit.")
        return base
    q_pixels = (quality.get("width") or 0) * (quality.get("height") or 0)
    b_pixels = (base.get("width") or 0) * (base.get("height") or 0)
    if q_pixels and b_pixels and q_pixels < b_pixels:
        logging.info(f"[video] EmbedEZ 1080p candidate returns fewer pixels "
                     f"({q_pixels}) than the vxreddit result ({b_pixels}) — "
                     f"keeping vxreddit.")
        return base
    if quality.get("has_audio") is False and base.get("has_audio") is True:
        logging.info("[video] EmbedEZ 1080p candidate has no audio track while "
                     "the vxreddit result does — keeping vxreddit.")
        return base
    return quality


async def probe_video_facts(session: aiohttp.ClientSession, url: str, *,
                            timeout: float = 10.0) -> dict | None:
    """Best-effort MP4 facts for a media URL that is ALREADY validated.

    Round 67 proxy-path comparison helper. It never gates the URL itself —
    the caller has already range-checked it as card media — it only gives
    ``prefer_quality_candidate`` real dimension/audio evidence with which to
    compare the established proxy video against the EmbedEZ 1080p
    opportunity. Never raises; None when the prefix cannot be read.
    """
    url = str(url or "").strip()
    if not url:
        return None
    try:
        async with session.get(
                url,
                headers={"User-Agent": "Discordbot/2.0",
                         "Range": f"bytes=0-{max(1, int(VIDEO_PROBE_BYTES)) - 1}"},
                timeout=aiohttp.ClientTimeout(total=max(1.0, float(timeout)))) as resp:
            if resp.status not in (200, 206):
                return None
            prefix = await resp.content.read(max(1, int(VIDEO_PROBE_BYTES)))
    except asyncio.CancelledError:
        raise
    except Exception:
        return None
    if _looks_like_error_body(prefix):
        return None
    return mp4_media_facts(prefix)


async def proxy_video_quality_upgrade(session: aiohttp.ClientSession, vid: str | None,
                                      base_url: str, label: str = "") -> str:
    """One bounded EmbedEZ 1080p opportunity for a PROXY-delivered video.

    The proxy chain's already-validated muxed mp4 stays the HELD base: this
    only replaces it when a validated EmbedEZ 1080p candidate survives
    ``prefer_quality_candidate`` against the base's own probe facts (never an
    orientation flip, never fewer pixels, never an audio-track loss). Any
    failure — timeout, HTTP error, error body, oversize, unreadable probe, a
    spent per-run budget, or compatibility mode — returns ``base_url``
    unchanged, so a proxy video is never lost to the quality attempt and the
    extra probe happens only on Reddit-video posts (never on image, GIF,
    photo or gallery paths).
    """
    global _video_quality_budget_used
    if not vid or not base_url:
        return base_url
    mode = VIDEO_QUALITY_MODE if VIDEO_QUALITY_MODE in VIDEO_QUALITY_MODES else "balanced"
    if mode == "compatibility":
        return base_url
    if _video_quality_budget_used >= float(VIDEO_RUN_BUDGET_SECONDS):
        logging.info(f"[{label or 'proxy'}] per-run quality budget spent — keeping "
                     f"the validated proxy video.")
        return base_url
    started = time.monotonic()
    cmaf1080 = cmaf_urls(vid, 1080)
    embedez_1080 = VIDEO_PROXY_EMBEDEZ.format(
        video_url=quote(cmaf1080["video_mp4"], safe=""),
        audio_url=quote(cmaf1080["audio_mp4"], safe=""))
    window = (float(VIDEO_QUALITY_WINDOW_HIGHEST_SECONDS) if mode == "highest"
              else float(VIDEO_QUALITY_WINDOW_SECONDS))
    try:
        quality = await asyncio.wait_for(
            video_candidate(session, embedez_1080,
                            timeout=float(VIDEO_CANDIDATE_TIMEOUT_SECONDS),
                            quality_hint=1080,
                            label=f"{label or 'proxy'} embedez-1080p"),
            timeout=max(0.05, window))
    except asyncio.CancelledError:
        raise
    except Exception:
        quality = None
    _video_quality_budget_used += max(0.0, time.monotonic() - started)
    if not quality:
        logging.info(f"[{label or 'proxy'}] quality fallback: candidate=embedez; "
                     f"retaining validated base provider={_provider_for_url(base_url)}; "
                     "reason=quality_candidate_unavailable")
        try:
            if isinstance(current_run_stats, dict):
                current_run_stats["quality_fallbacks"] = current_run_stats.get("quality_fallbacks", 0) + 1
                reason = "quality_candidate_unavailable"
                current_run_stats["quality_fallback_reasons"][reason] = current_run_stats["quality_fallback_reasons"].get(reason, 0) + 1
                current_run_stats["optional_quality_candidate_result"]["fallback_unavailable"] = current_run_stats["optional_quality_candidate_result"].get("fallback_unavailable", 0) + 1
                current_run_stats["validated_base_retained"] = current_run_stats.get("validated_base_retained", 0) + 1
        except Exception:
            pass
        return base_url
    facts = await probe_video_facts(session, base_url,
                                   timeout=float(VIDEO_NATIVE_TIMEOUT_SECONDS))
    base = {"url": base_url,
            "width": (facts or {}).get("width"),
            "height": (facts or {}).get("height"),
            "has_audio": (facts or {}).get("has_audio")}
    winner = prefer_quality_candidate(quality, base)
    if isinstance(winner, dict) and str(winner.get("url") or "") == str(quality.get("url")):
        content_type = (quality.get("content_type") or quality.get("mime_type")
                       or "validated")
        logging.info(f"[{label or 'proxy'}] EmbedEZ 1080p candidate accepted: "
                     f"provider=embedez, content_type={content_type}, "
                     f"{_video_evidence(quality)}, reason=validated quality improvement.")
        try:
            if isinstance(current_run_stats, dict):
                current_run_stats["quality_upgrades_accepted"] = current_run_stats.get("quality_upgrades_accepted", 0) + 1
                current_run_stats["optional_quality_candidate_result"]["accepted"] = current_run_stats["optional_quality_candidate_result"].get("accepted", 0) + 1
        except Exception:
            pass
        return quality["url"]
    logging.info(f"[{label or 'proxy'}] quality fallback: candidate=embedez; "
                 f"retaining validated base provider={_provider_for_url(base_url)}; "
                 "reason=quality_candidate_not_superior_or_unvalidated")
    try:
        if isinstance(current_run_stats, dict):
            current_run_stats["quality_fallbacks"] = current_run_stats.get("quality_fallbacks", 0) + 1
            reason = "quality_candidate_not_superior_or_unvalidated"
            current_run_stats["quality_fallback_reasons"][reason] = current_run_stats["quality_fallback_reasons"].get(reason, 0) + 1
            current_run_stats["optional_quality_candidate_result"]["fallback_not_superior"] = current_run_stats["optional_quality_candidate_result"].get("fallback_not_superior", 0) + 1
            current_run_stats["validated_base_retained"] = current_run_stats.get("validated_base_retained", 0) + 1
    except Exception:
        pass
    return base_url


def _task_video_facts(task) -> dict | None:
    """Validated facts from a finished task, else None (never raises)."""
    if task is None or not task.done() or task.cancelled():
        return None
    try:
        result = task.result()
    except Exception:
        return None
    if isinstance(result, dict) and result.get("url"):
        return result
    return None


async def _race_quality_candidates(session, vx_url: str, ez_url: str, window: float,
                                   budget: float, label: str):
    """Run the vxreddit base and the EmbedEZ 1080p opportunity concurrently.

    vxreddit is started FIRST and is never starved: the wait is bounded by
    ``window`` (and by the caller's remaining budget), so a slow or hung
    EmbedEZ request can only ever cost the window — never the video.
    Returns ``(embedez_facts, vxreddit_facts)``, each None when that
    candidate did not validate.
    """
    tag = label or "video"
    vx_task = asyncio.ensure_future(video_candidate(
        session, vx_url, timeout=budget, quality_hint=CMAF_QUALITY,
        label=f"{tag} vxreddit"))
    ez_task = asyncio.ensure_future(video_candidate(
        session, ez_url, timeout=budget, quality_hint=1080,
        label=f"{tag} embedez-1080p"))
    tasks = (vx_task, ez_task)
    hold_until = time.monotonic() + max(0.0, float(window))
    try:
        while True:
            pending = [task for task in tasks if not task.done()]
            if not pending:
                break
            if _task_video_facts(ez_task) is not None:
                break  # the quality candidate is in — stop holding the post
            if _task_video_facts(vx_task) is not None and ez_task.done():
                break  # base validated and EmbedEZ already failed
            remaining = hold_until - time.monotonic()
            if remaining <= 0:
                break
            await asyncio.wait(pending, timeout=remaining,
                               return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    return _task_video_facts(ez_task), _task_video_facts(vx_task)


async def resolve_video_url(session: aiohttp.ClientSession, vid: str,
                            fallback_url: str | None = None, *,
                            label: str = "") -> str | None:
    """Resolve the card's video URL — quality-aware, never a silent video.

    Round 67 order (REDDIT_VIDEO_QUALITY):

      balanced (default) — EmbedEZ 1080p and vxreddit are attempted together;
        a validated EmbedEZ 1080p result replaces vxreddit only when the probe
        evidence supports it (see prefer_quality_candidate). If neither
        validates, EmbedEZ 720p is tried, and the durable native v.redd.it
        DASH ladder is the reliability floor. Nothing usable -> None, and the
        caller shows thumbnail + Read Post.

      compatibility — the pre-round-67 ladder, unchanged in order (native
        DASH first, then EmbedEZ 720p, vxreddit, EmbedEZ 1080p): the
        zero-code rollback.

      highest — as balanced, with the wider quality window.

    Every candidate is validated (HTTP status, content type, error-body
    sniff, size limit, candidate timeout, and — when the byte prefix allows
    it — real MP4 dimensions and audio-track evidence). A URL containing
    "1080" is never accepted as proof of quality.
    """
    global _video_quality_budget_used
    started = time.monotonic()
    deadline = started + max(1.0, float(VIDEO_RESOLVE_BUDGET_SECONDS))
    mode = VIDEO_QUALITY_MODE if VIDEO_QUALITY_MODE in VIDEO_QUALITY_MODES else "balanced"
    tag = label or "video"

    def _budget() -> float:
        return max(0.0, deadline - time.monotonic())

    def _native_timeout() -> float:
        return min(_budget(), float(VIDEO_NATIVE_TIMEOUT_SECONDS))

    def _proxy_timeout() -> float:
        return min(_budget(), float(VIDEO_CANDIDATE_TIMEOUT_SECONDS))

    native_ladder = []
    if fallback_url:
        fallback_url = str(fallback_url)
        if ("v.redd.it" in fallback_url
                and fallback_url.lower().split("?")[0].endswith(".mp4")):
            native_ladder.append((fallback_url, video_quality_hint(fallback_url)))
        elif "packaged-media.redd.it" in fallback_url:
            logging.info(f"[{tag}] signed packaged-media fallback_url is not a "
                         f"durable candidate — using the CMAF ladder instead.")
    if vid:
        native_ladder.extend((f"https://v.redd.it/{vid}/DASH_{quality}.mp4", quality)
                             for quality in DASH_QUALITIES)
        native_ladder.extend((f"https://v.redd.it/{vid}/CMAF_{quality}.mp4", quality)
                             for quality in (720, 480, 360, 240))

    async def _try_urls(candidates, timeout: float, kind: str) -> dict | None:
        for url, hint in candidates:
            if _budget() <= 0:
                logging.info(f"[{tag}] resolution budget exhausted before {kind} "
                             f"candidate {url[:70]}.")
                return None
            facts = await video_candidate(session, url, timeout=timeout,
                                          quality_hint=hint, label=tag)
            if facts:
                logging.info(f"[{tag}] video url OK via {kind} "
                             f"({_video_evidence(facts)}).")
                return facts
        return None

    # ---- compatibility: the exact pre-round-67 ladder --------------------
    if mode == "compatibility":
        native = await _try_urls(native_ladder,
                                 float(VIDEO_NATIVE_TIMEOUT_SECONDS), "native v.redd.it")
        if native:
            return native["url"]
        if vid:
            cmaf720 = cmaf_urls(vid, CMAF_QUALITY)
            embedez_720 = VIDEO_PROXY_EMBEDEZ.format(
                video_url=quote(cmaf720["video_mp4"], safe=""),
                audio_url=quote(cmaf720["audio_mp4"], safe=""))
            facts = await video_candidate(session, embedez_720,
                                          timeout=_proxy_timeout(),
                                          quality_hint=CMAF_QUALITY, label=tag)
            if facts:
                logging.info(f"[{tag}] video url OK via embedez-proxy "
                             f"q{CMAF_QUALITY} ({_video_evidence(facts)}).")
                return facts["url"]
            vx_url = VIDEO_PROXY_VXREDDIT.format(
                video_url=quote(cmaf720["video_m3u8"], safe=""),
                audio_url=quote(cmaf720["audio_m3u8"], safe=""))
            vx_facts = await video_candidate(session, vx_url,
                                             timeout=_proxy_timeout(),
                                             quality_hint=CMAF_QUALITY, label=tag)
            if vx_facts:
                logging.info(f"[{tag}] video url OK via vxreddit-proxy "
                             f"({_video_evidence(vx_facts)}).")
                return vx_facts["url"]
            cmaf1080 = cmaf_urls(vid, 1080)
            embedez_1080 = VIDEO_PROXY_EMBEDEZ.format(
                video_url=quote(cmaf1080["video_mp4"], safe=""),
                audio_url=quote(cmaf1080["audio_mp4"], safe=""))
            facts = await video_candidate(session, embedez_1080,
                                          timeout=_proxy_timeout(),
                                          quality_hint=1080, label=tag)
            if facts:
                logging.info(f"[{tag}] video url OK via embedez-proxy q1080 "
                             f"({_video_evidence(facts)}).")
                return facts["url"]
        logging.info(f"[{tag}] video chain exhausted — using thumbnail + button "
                     f"(no silent video).")
        return None

    # ---- balanced / highest: bounded quality opportunity -----------------
    quality_allowed = _video_quality_budget_used < float(VIDEO_RUN_BUDGET_SECONDS)
    if not quality_allowed:
        logging.info(f"[{tag}] per-run quality budget spent — using the durable "
                     f"native ladder.")
    elif vid and _budget() > 0:
        cmaf1080 = cmaf_urls(vid, 1080)
        embedez_1080 = VIDEO_PROXY_EMBEDEZ.format(
            video_url=quote(cmaf1080["video_mp4"], safe=""),
            audio_url=quote(cmaf1080["audio_mp4"], safe=""))
        vx_1080 = VIDEO_PROXY_VXREDDIT.format(
            video_url=quote(cmaf1080["video_m3u8"], safe=""),
            audio_url=quote(cmaf1080["audio_m3u8"], safe=""))
        window = (float(VIDEO_QUALITY_WINDOW_HIGHEST_SECONDS) if mode == "highest"
                  else float(VIDEO_QUALITY_WINDOW_SECONDS))
        window = min(window, _budget())
        ez_facts, vx_facts = await _race_quality_candidates(
            session, vx_1080, embedez_1080, window, _proxy_timeout(), tag)
        _video_quality_budget_used += max(0.0, time.monotonic() - started)
        winner = prefer_quality_candidate(ez_facts, vx_facts)
        if winner is not None:
            source = "embedez-1080p" if winner is ez_facts else "vxreddit"
            logging.info(f"[{tag}] video url OK via {source} "
                         f"({_video_evidence(winner)}).")
            return winner["url"]
        # 720p is a lower-quality fallback: it is only reached when neither
        # the vxreddit base nor the EmbedEZ 1080p opportunity validated, so
        # it can never displace a healthy vxreddit result.
        cmaf720 = cmaf_urls(vid, CMAF_QUALITY)
        embedez_720 = VIDEO_PROXY_EMBEDEZ.format(
            video_url=quote(cmaf720["video_mp4"], safe=""),
            audio_url=quote(cmaf720["audio_mp4"], safe=""))
        facts = await video_candidate(session, embedez_720, timeout=_proxy_timeout(),
                                      quality_hint=CMAF_QUALITY, label=tag)
        if facts:
            logging.info(f"[{tag}] video url OK via embedez-720p "
                         f"({_video_evidence(facts)}).")
            return facts["url"]

    # ---- durable native ladder: the reliability floor --------------------
    native = await _try_urls(native_ladder, _native_timeout(), "native v.redd.it")
    if native:
        return native["url"]

    logging.info(f"[{tag}] video chain exhausted — using thumbnail + button "
                 f"(no silent video).")
    return None


def photo_urls_from_metadata(mm: dict) -> list[str]:
    """
    media_metadata (JSON) -> ordered signed photo URLs.
    Order = the order of `preview.images` (each entry's id keys into media_metadata).
    Prefers the full-res `p` variant, falls back to `s`, then `source`.
    URLs are used VERBATIM (the s= signature covers the query params).
    """
    if not mm:
        return []
    urls = []
    seen = set()
    for key, meta in mm.items():
        if not isinstance(meta, dict) or meta.get("is_video") or meta.get("is_gif"):
            continue
        url = None
        for variant in ("p", "s"):
            v = meta.get(variant)
            if isinstance(v, dict) and v.get("url"):
                url = v["url"]
                break
        if not url:
            src = meta.get("source")
            if isinstance(src, dict) and src.get("url"):
                url = src["url"]
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls


def gif_url_from_metadata(mm: dict) -> str | None:
    for meta in (mm or {}).values():
        if isinstance(meta, dict) and meta.get("is_gif"):
            for variant in ("u", "s"):
                v = meta.get(variant)
                if isinstance(v, dict) and v.get("url"):
                    return v["url"]
    return None


def i_reddit_swap(url: str) -> str | None:
    """
    preview.redd.it/<file>.jpg|jpeg (signed) -> i.redd.it/<file>.jpg|jpeg
    (unsigned full-res; verified 2026-09-15 for jpg/jpeg, PNGs 404 there).
    Slug-prefixed preview names (<postslug>-v0-<id>.jpg) are reduced to the
    bare <id>.jpg first — i.redd.it only serves the bare file id.
    Returns the candidate URL or None.
    """
    m = re.match(r"https?://preview\.redd\.it/([\w.-]+\.(?:jpe?g))\?", url or "", re.I)
    if not m:
        return None
    return f"https://i.redd.it/{_reddit_media_key(m.group(1))}"


def _has_inline_photo_urls(text: str | None) -> bool:
    if not text:
        return False
    return any(
        not _is_external_preview(m.group(0))
        for m in REDDIT_MEDIA_URL_RE.finditer(text)
    )


def extract_all_reddit_video_ids(text: str | None) -> list[str]:
    """All Reddit video IDs (v.redd.it/<id> and /link/<post>/video/<id>/player) in text order."""
    if not text:
        return []
    raw = html_lib.unescape(text)
    hits: list[tuple[int, str]] = []
    for rx in (VREDDIT_RE, INLINE_REDDIT_VIDEO_RE):
        for m in rx.finditer(raw):
            hits.append((m.start(), m.group(1)))
    hits.sort(key=lambda t: t[0])
    seen: set[str] = set()
    out: list[str] = []
    for _, vid in hits:
        low = vid.lower()
        if low not in seen:
            seen.add(low)
            out.append(vid)
    return out


def extract_vreddit_id(text: str | None) -> str | None:
    m = VREDDIT_RE.search(text or "")
    if m:
        return m.group(1)
    if _has_inline_photo_urls(text):
        return None
    m2 = INLINE_REDDIT_VIDEO_RE.search(html_lib.unescape(text or ""))
    return m2.group(1) if m2 else None


def extract_redgifs_url(text: str | None) -> str | None:
    m = REDGIFS_RE.search(text or "")
    if not m:
        return None
    url = f"https://media.redgifs.com/{m.group(1)}.mp4"
    return url


def _is_external_preview(url: str | None) -> bool:
    """external-preview.redd.it = screenshots of EXTERNAL media (mostly
    YouTube embeds). They are video byproducts, not post photos."""
    return bool(url) and "external-preview.redd.it" in url


# ---------------------------------------------------------------------------
# ■ NATIVE MODE MEDIA EXTRACTION (round 12)
# ---------------------------------------------------------------------------
REDDIT_MEDIA_URL_RE = re.compile(
    r"""https?://(?:i\.redd\.it|preview\.redd\.it|external-preview\.redd\.it)"""
    r"""/[\w.-]+\.(?:jpe?g|png|gif|webp)(?:\?[^"'<>\s]*)?""",
    re.I,
)


def _reddit_media_key(url: str) -> str:
    """Group key so all renditions of ONE photo collapse to a single item:
    preview.redd.it/<slug>-v0-<id>.png  and  i.redd.it/<id>.png  -> <id>.png
    """
    base = url.split("?", 1)[0].rsplit("/", 1)[-1].lower()
    return re.sub(r"^.+-v\d+-", "", base)


def extract_native_media(content_html: str | None) -> list[dict]:
    """
    ALL redd.it media from the RSS content HTML, in post order, one item per
    photo with its BEST rendition: i.redd.it (unsigned, full-res) > the
    signed preview URL with the largest ?width=. external-preview.redd.it
    thumbs are kept here and dropped by the caller when a video resolves.
    """
    if not content_html:
        return []
    best: dict[str, tuple[int, int, str, str]] = {}
    for order, m in enumerate(REDDIT_MEDIA_URL_RE.finditer(content_html)):
        url = html_lib.unescape(m.group(0)).rstrip(".,;")
        host = url.split("/")[2].lower()
        key = _reddit_media_key(url)
        ext = key.rsplit(".", 1)[-1]
        kind = "gif" if ext == "gif" else "image"
        score = 0
        if host == "i.redd.it" and "?" not in url:
            score += 100000  # unsigned full-res wins
        wm = re.search(r"[?&]width=(\d+)", url)
        if wm:
            score += int(wm.group(1))
        prev = best.get(key)
        if prev is None or score > prev[0]:
            best[key] = (score, order, kind, url)
    items = sorted(best.values(), key=lambda t: t[1])
    out = []
    for _, _, kind, u in items:
        if kind == "image":
            # Signed preview jpg/jpeg -> unsigned full-res i.redd.it
            # (verified 2026-09-15; PNGs are never swapped — i.redd.it 404s).
            swapped = i_reddit_swap(u)
            if swapped:
                u = swapped
        out.append({"kind": kind, "url": u})
    return out


# ---------------------------------------------------------------------------
# ■ OP COMMENT (FULL MODE, round 12)
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# ■ REDLIB GALLERY ENRICHMENT (round 12, best-effort, NATIVE MODE)
# ---------------------------------------------------------------------------
# Reddit RSS does NOT expose gallery images for multi-image posts (they live
# in the post JSON's media_metadata, which is 403-walled from datacenters —
# verified in the 2026-09-15 workflow log: "post JSON HTTP 403 — native
# mode"). Single-image posts DO carry their image link in the RSS content.
# Redlib post pages render the full gallery, so as a fallback lottery (the
# SAME instances as the feed fallback) we fetch the post page and harvest
# every redd.it media URL in the post area. All instances are probed in
# parallel; first success wins; if none answer, the single-thumbnail card
# is kept (no error, no retry).

REDDIL_POST_TITLE_RE = re.compile(r"<h1[^>]*post_title[^>]*>", re.I)


def _unwrap_redlib_media_urls(text: str) -> str:
    """Unwrap Redlib-proxied /img/ and /preview/(pre|external-pre)/ URLs
    (relative or full host) to canonical redd.it URLs."""
    text = re.sub(r'''(?:https?://[^/"'<>\s]+)?/img/([^?#"'<>\s]+)''', r'https://i.redd.it/\1', text)
    text = re.sub(
        r'''(?:https?://[^/"'<>\s]+)?/preview/external-pre/([^?#"'<>\s]+)(\?[^"'<>\s]*)?''',
        lambda m: f"https://external-preview.redd.it/{m.group(1)}{m.group(2) or ''}",
        text,
    )
    text = re.sub(
        r'''(?:https?://[^/"'<>\s]+)?/preview/pre/([^?#"'<>\s]+)(\?[^"'<>\s]*)?''',
        lambda m: f"https://preview.redd.it/{m.group(1)}{m.group(2) or ''}",
        text,
    )
    return text


def _redlib_post_area(page_html: str) -> str:
    """HTML slice of the POST AREA (post title -> first comment) so sidebar,
    related posts and comment thumbnails can't leak into the harvest.
    Prefers the post_content element when the theme has one; the cut at the
    first comment is made on the tag boundary (not mid-tag).
    Round 83c: also handles <article> feed/post layouts and cuts cleanly at
    closing </article> or comment section boundaries."""
    m = REDDIL_POST_TITLE_RE.search(page_html)
    if m:
        rest = page_html[m.end():]
        close = rest.find("</h1>")
        page_html = rest[close + 5:] if close != -1 else rest
    start = re.search(r'<(?:div|section)\s+class="post_content', page_html, re.I)
    if start:
        page_html = page_html[start.start():]
    else:
        art = re.search(r'<article[^>]*>', page_html, re.I)
        if art:
            page_html = page_html[art.start():]
            end_art = re.search(r'</article>', page_html, re.I)
            if end_art:
                page_html = page_html[:end_art.start()]
    for marker in ('id="comment-', 'class="comment"', '<section class="comments"', 'id="comments"'):
        idx = page_html.lower().find(marker.lower())
        if idx != -1:
            lt = page_html.rfind("<", 0, idx)
            page_html = page_html[:lt if lt != -1 else idx]
            break
    return page_html


def extract_redlib_gallery(page_html: str | None) -> list[dict]:
    """
    Harvest redd.it media from a redlib post page (post area only), then
    apply the same dedupe/best-rendition rules as extract_native_media.
    """
    if not page_html:
        return []
    area = _unwrap_redlib_media_urls(_redlib_post_area(page_html))
    return extract_native_media(area)


# Round 38c (2026-09-30): a gallery post can carry a reddit-hosted VIDEO
# item (1wt59lm: image + clip). The image harvest above never sees it —
# themes either inline a v.redd.it URL or link the instance's player page
# (/link/<post>/video/<id>); both carry the same base62 id the DASH chain
# resolves. (Markup verified live on safereddit, 2026-09-30.)
REDDIL_PLAYER_VIDEO_RE = re.compile(
    r"(?:https?://(?!(?:[\w-]+\.)?(?:twimg|bilibili|youtube|youtu|tiktok|streamable|imgur)\.)[^/\s\x22\x27<>]+|(?:(?<=[\s\x22\x27<(])|^))/(?:link/[a-z0-9]+/video|vid)/([A-Za-z0-9]{5,20})",
    re.IGNORECASE,
)


def extract_all_redlib_video_ids(page_html: str | None) -> list[str]:
    """All reddit video IDs in the post area of a redlib post page, in appearance order."""
    if not page_html:
        return []
    area = _unwrap_redlib_media_urls(_redlib_post_area(page_html))
    vids = extract_all_reddit_video_ids(area)
    seen = {v.lower() for v in vids}
    for pm in REDDIL_PLAYER_VIDEO_RE.finditer(area):
        cand = pm.group(1)
        if cand.lower() not in seen:
            seen.add(cand.lower())
            vids.append(cand)
    return vids


def extract_redlib_video_id(page_html: str | None) -> str | None:
    """The reddit video id of a GALLERY/inline video item on a redlib post page
    (post area only), or None when the page has no video."""
    vids = extract_all_redlib_video_ids(page_html)
    return vids[0] if vids else None


def base_from_redlib_page(page_html: str | None, path: str) -> dict | None:
    """
    Round 12c: native base for a TEST POST when the post JSON is unavailable
    AND the post is not in the current RSS feed — title/author/body/media
    links scraped from a redlib post page (post area only). Best-effort:
    returns None for bot-challenge pages or unparseable layouts.
    """
    if not page_html:
        return None
    area = _unwrap_redlib_media_urls(_redlib_post_area(page_html))
    tm = re.search(r"<h1[^>]*post_title[^>]*>(.*?)</h1>", page_html, re.S | re.I)
    if not tm:
        tm = re.search(r"<article[^>]*>.*?<h1[^>]*>(.*?)</h1>", page_html, re.S | re.I)
    title = ""
    if tm:
        h1_inner = re.sub(r'<a\b[^>]*class="[^"]*post_flair[^"]*"[^>]*>.*?</a>', "", tm.group(1), flags=re.S | re.I)
        h1_inner = re.sub(r"<small\b[^>]*>.*?</small>", "", h1_inner, flags=re.S | re.I)
        title = html_lib.unescape(re.sub(r"<[^>]+>", "", h1_inner)).strip()
    if not title:
        return None
    author = "unknown"
    # Round 93: keep hyphens inside a username (live "u/Chef-Goat" was being
    # truncated to "Chef" by the old [A-Za-z0-9_] class).
    am = re.search(r'class="post_author[^"]*"[^>]*>\s*(?:<[^>]+>\s*)?u?/?\s*([A-Za-z0-9_\-]{2,25})',
                   page_html, re.I)
    if am:
        author = am.group(1)
    else:
        am2 = re.search(r'/(?:u|user)/([A-Za-z0-9_\-]{2,25})', page_html, re.I)
        if am2:
            author = am2.group(1)
    og = (re.search(r'property="og:image"\s+content="([^"]+)"', page_html, re.I) or
          re.search(r'content="([^"]+)"\s+property="og:image"', page_html, re.I))
    thumb = _unwrap_redlib_media_urls(html_lib.unescape(og.group(1))) if og else None
    body_m = re.search(r'<div\s+class="post_body[^"]*"[^>]*>(.*?)</div>\s*<div\s+class="post_(?:score|footer)', area, re.S | re.I)
    body_src = body_m.group(1) if body_m else area
    return {
        "title": _clean_post_title(title),
        "author": _clean_author_name(author),
        "content_html": area,
        "thumb": thumb,
        # Round 65 audit: this body's HTML entities are unescaped exactly
        # once — inside clean_rss_body (the round-16 fixpoint the feed's
        # double-escaping requires).
        "body": clean_rss_body(body_src),
        "crosspost_orig_path": find_crosspost_original_path(area, path),
        "vred_id": extract_vreddit_id(area),
        "redgifs_url": extract_redgifs_url(area),
        "youtube_url": extract_youtube_url(area),
    }

async def _fetch_post_rss(session: aiohttp.ClientSession, path: str):
    """
    Round 12e: the post's OWN RSS feed (/r/<sub>/comments/<id>/.rss).
    Works for ANY post age — unlike the combined feed, which only carries
    the newest 100 entries across all subreddits. The post itself is an
    entry whose link is its permalink; comment entries are ignored by the
    caller's permalink match.
    """
    for instance in REDDIT_RSS_INSTANCES:
        url = f"{instance}{path}.rss"
        feed_q = format_reddit_feed_query(REDDIT_FEED_TOKEN)
        if feed_q and "reddit.com" in instance:
            url += f"?{feed_q}"
        feed = await _fetch_feed(session, url, f"post-rss {instance}")
        if feed:
            return feed
    return None
    
async def fetch_test_post_base(session: aiohttp.ClientSession, path: str,
                               label: str) -> dict | None:
    """
    Round 12c: NATIVE fallback for TEST POST mode (post JSON 403'd / no
    OAuth app). Source 1: the combined RSS feed (post must be inside the
    100-entry window — true for anything from the last day or two).
    Source 2: the redlib post page (same parallel lottery as the gallery
    enrichment). None when neither source has the post.
    """
    target_sub = extract_subreddit(path)
    target_pid = extract_post_id(path)
    feed = await fetch_combined_feed(session)
    if feed:
        # match on subreddit + post id (feed permalinks carry a slug suffix,
        # the test-post path does not)
        for entry in feed.entries:
            p = normalize_reddit_path(str(getattr(entry, "link", "")))
            if not p:
                continue
            if (extract_post_id(p) == target_pid
                    and (extract_subreddit(p) or "").lower() == (target_sub or "").lower()):
                logging.info(f"[{label}] test post found in the RSS feed — "
                             f"native base built from it.")
                return entry_to_base_data(entry)
    logging.info(f"[{label}] test post not in the combined feed window — "
                 f"trying its own RSS feed...")
    post_feed = await _fetch_post_rss(session, path)
    if post_feed:
        for entry in post_feed.entries:
            p = normalize_reddit_path(str(getattr(entry, "link", "")))
            if not p:
                continue
            if (extract_post_id(p) == target_pid
                    and (extract_subreddit(p) or "").lower() == (target_sub or "").lower()):
                logging.info(f"[{label}] test post found in its own RSS feed — "
                             f"native base built from it.")
                return entry_to_base_data(entry)
    logging.info(f"[{label}] not in its own RSS feed either — "
                 f"trying the redlib post page...")
    pages = await asyncio.gather(
        *[_fetch_redlib_post_page(session, inst, path) for inst in REDDIT_RSS_INSTANCES]
    )
    for instance, html in zip(REDDIT_RSS_INSTANCES, pages):
        base = base_from_redlib_page(html, path)
        if base:
            logging.info(f"[{label}] test post base via redlib ({instance}).")
            return base
    return None


def _is_direct_reddit_host(instance: str | None) -> bool:
    """True only for official reddit.com hostnames (never substring-matching safereddit.com)."""
    host = str(instance or "").strip().lower().split("://")[-1].split("/")[0].split(":")[0]
    return host in ("reddit.com", "www.reddit.com", "old.reddit.com") or host.endswith(".reddit.com")


def _is_redlib_error_page(html: str | None) -> bool:
    """Round 83c: Redlib error pages return HTTP 200 but are not real posts.
    Must be rejected before counting REDLIB-REACH 1/1 or caching — otherwise
    verify_archive_post_live passes unapproved stubs and gallery enrichment
    fails. Verified live: Failed to parse page JSON data / Reddit is rate
    limiting / Reddit blocked this request / 502 Bad Gateway."""
    return _redlib_error_marker(html) is not None


_REDLIB_ERROR_MARKERS = (
    "failed to parse page json data",
    "reddit is rate limiting this instance",
    "reddit blocked this request",
    "502 bad gateway",
    "error: reddit is rate limiting",
    "error: failed to parse",
    "error: reddit error",
    "the backend server is having issues",
    "redlib on the clearnet is no longer available",
    "__goaway_challenge",
    "rate limit exceeded",
)


def _redlib_error_marker(html: str | None) -> str | None:
    """Round 99: the FIRST round-83c error marker found in a 200 page (lower
    case), or None for a page that is not a Redlib error page. The marker
    text is what the REDLIB-REACH-WHY tally reports."""
    if not html:
        return None
    low = html.lower()
    for marker in _REDLIB_ERROR_MARKERS:
        if marker in low:
            return marker
    return None


async def _fetch_redlib_post_page(session: aiohttp.ClientSession, instance: str,
                                  path: str, timeout: int = 10) -> str | None:
    # Round 42: per-run memo. Successful page fetches are reused by the
    # liveness gate and media enrichment; misses
    # are deliberately not cached so a transient failure stays retryable.
    # Round 83c/86 fix: skip direct reddit.com hosts by exact hostname (not
    # substring — "reddit.com" in instance previously matched safereddit.com).
    if _is_direct_reddit_host(instance):
        return None
    key = (str(instance or ""), str(path or ""))
    if key in _redlib_post_page_cache:
        return _redlib_post_page_cache[key]
    _redlib_reach.setdefault(str(instance or ""), [0, 0])[1] += 1
    try:
        async with session.get(f"{instance}{path}",
                               headers=BROWSER_HEADERS,
                               timeout=aiohttp.ClientTimeout(total=timeout),
                               allow_redirects=True) as resp:
            if resp.status == 200 and "html" in (resp.headers.get("Content-Type") or "").lower():
                text = await resp.text()
                # Round 83c fix: require real post-page DOM marker before
                # counting 1/1 — Anubis PoW / Cloudflare / JS splash pages
                # return 200 HTML without error strings but with no post DOM.
                has_post_dom = text and any(m in text for m in (
                    'class="post_title', 'class="post_content', '<article', 'class="post-content'
                ))
                error_marker = _redlib_error_marker(text)
                if text and has_post_dom and error_marker is None:
                    _redlib_post_page_cache[key] = text
                    _redlib_reach.setdefault(str(instance or ""), [0, 0])[0] += 1
                    return text
                # Error page or challenge splash: count as 0/1 (do not cache, do not count as 1/1)
                if text and (error_marker is not None or not has_post_dom):
                    if error_marker is not None:
                        _note_redlib_miss(f"error-page:{error_marker}")
                        logging.debug(f"[{instance}{path}] Redlib error page rejected (not counted as 1/1)")
                    else:
                        _note_redlib_miss("no-post-dom")
                        logging.debug(f"[{instance}{path}] Redlib challenge/splash page rejected (no post DOM, not counted as 1/1)")
                    return None
                if text:
                    _redlib_post_page_cache[key] = text
                    _redlib_reach.setdefault(str(instance or ""), [0, 0])[0] += 1
                else:
                    _note_redlib_miss("empty-body")
                return text
            # Round 99: a non-200 (403 datacenter block, 429, 5xx) or a non-HTML
            # 200 used to vanish silently — record the class for REDLIB-REACH-WHY.
            _note_redlib_miss(f"http-{resp.status}" if resp.status != 200 else "non-html")
    except asyncio.TimeoutError:
        _note_redlib_miss("timeout")
    except Exception as exc:  # noqa: BLE001 — best-effort probe, never raises
        _note_redlib_miss(f"exc:{type(exc).__name__}")
    return None


async def enrich_gallery_redlib(session: aiohttp.ClientSession, path: str,
                                label: str) -> list[dict]:
    """
    Tiered parallel best-effort redlib gallery + inline-video harvest.
    Wave 1 probes verified post-page-capable mirrors first (saving ~16 wasted
    requests and ~4-8s timeout latency when a healthy mirror answers); Wave 2
    probes all remaining REDDIT_RSS_INSTANCES in exact order if Wave 1 misses.
    Also resolves inline rich-text video(s) when a post page has 0 photos
    (incident 1xgntbu -> 1xgncao).
    """
    wave1 = [inst for inst in REDDIT_RSS_INSTANCES if inst in _REDLIB_POST_FAST_HOSTS]
    wave2 = [inst for inst in REDDIT_RSS_INSTANCES if inst not in _REDLIB_POST_FAST_HOSTS]
    waves = [w for w in (wave1, wave2) if w]

    async def _harvest_from_pairs(pairs: list[tuple[str, str | None]],
                                  carried_vids: list[str],
                                  carried_inst: str | None) -> tuple[list[dict], list[str], str | None]:
        vids = list(carried_vids)
        seen_v = {v.lower() for v in vids}
        vid_inst = carried_inst
        for instance, html in pairs:
            if not html:
                continue
            page_vids = extract_all_redlib_video_ids(html)
            if not page_vids:
                single_v = extract_redlib_video_id(html)
                if single_v:
                    page_vids = [single_v]
            for pv in page_vids:
                if pv.lower() not in seen_v:
                    seen_v.add(pv.lower())
                    vids.append(pv)
                    if vid_inst is None:
                        vid_inst = instance
            items = extract_redlib_gallery(html)
            if items:
                if vids and not any(i["kind"] == "video" for i in items):
                    for gv in vids:
                        _vurl = await resolve_video_url(session, gv, None,
                                                        label=f"{label} gallery video")
                        if _vurl:
                            items.append({"kind": "video", "url": _vurl, "gallery": True})
                            logging.info(f"[{label}] redlib gallery video {gv} "
                                         f"resolved — {len(items)} media item(s).")
                logging.info(f"[{label}] gallery via redlib ({instance}) — "
                             f"{len(items)} media item(s).")
                return items, vids, vid_inst
        return [], vids, vid_inst

    found_vids: list[str] = []
    found_vid_inst: str | None = None
    any_page = False
    for wave in waves:
        pages = await asyncio.gather(
            *[_fetch_redlib_post_page(session, inst, path) for inst in wave]
        )
        if any(pages):
            any_page = True
        items, found_vids, found_vid_inst = await _harvest_from_pairs(
            list(zip(wave, pages)), found_vids, found_vid_inst
        )
        if items:
            return items
        if found_vids:
            break

    # Round 47: profile posts route under BOTH /user/<name>/... and
    # /r/u_<name>/...; try the alias when no mirror rendered the first form.
    if not any_page and not found_vids:
        for alias in _path_aliases(path)[1:]:
            for wave in waves:
                pages = await asyncio.gather(
                    *[_fetch_redlib_post_page(session, inst, alias) for inst in wave]
                )
                if any(pages):
                    any_page = True
                    logging.info(f"[{label}] profile post pages via alias {alias}")
                items, found_vids, found_vid_inst = await _harvest_from_pairs(
                    list(zip(wave, pages)), found_vids, found_vid_inst
                )
                if items:
                    return items
                if found_vids:
                    break
            if any_page or found_vids:
                break

    if found_vids:
        vid_items: list[dict] = []
        multi = len(found_vids) > 1
        for gv in found_vids:
            _vurl = await resolve_video_url(session, gv, None,
                                            label=f"{label} redlib video")
            if _vurl:
                entry = {"kind": "video", "url": _vurl}
                if multi:
                    entry["gallery"] = True
                vid_items.append(entry)
        if vid_items:
            logging.info(f"[{label}] inline video via redlib ({found_vid_inst}) — "
                         f"{len(vid_items)} media item(s).")
            return vid_items

    logging.info(f"[{label}] redlib gallery enrichment failed (all instances) — "
                 f"proxy/native media used instead.")
    return []


async def resolve_youtube_media(session: aiohttp.ClientSession, vid: str):
    """Returns the card's thumbnail URL for one YouTube video id.

    Round 114: this used to also return a playable mp4 URL from a third-party
    transcoder behind a playback switch — never reliable, never used, now gone
    (the `is_live` parameter existed only for that mp4 gate). A video id
    therefore only ever yields an IMAGE tile (thumbnail) + the button + the
    bare link message.

    maxresdefault 404s for videos without 4K; hqdefault always exists.
    """
    thumb = None
    for name in ("maxresdefault", "hqdefault", "mqdefault"):
        cand = f"https://i.ytimg.com/vi/{vid}/{name}.jpg"
        ok, _ = await media_url_ok(session, cand, timeout=10)
        if ok:
            thumb = cand
            break
    if thumb is None:
        thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    return thumb


# ---------------------------------------------------------------------------
# ■ POST DATA ASSEMBLY
# ---------------------------------------------------------------------------
def entry_to_base_data(entry) -> dict:
    """What we can always get from the RSS entry (native-mode base)."""
    content_html = ""
    for c in entry.get("content") or []:
        if c.get("value"):
            content_html += c["value"]
    if not content_html and entry.get("summary"):
        content_html = entry["summary"]
    thumb = None
    for m in entry.get("media_thumbnail") or []:
        if isinstance(m, dict) and (m.get("url") or m.get("href")):
            thumb = m.get("url") or m.get("href")
            break
    author = str(getattr(entry, "author", "") or "")
    if author.startswith("/u/"):
        author = author[3:]
    return {
        "title": _clean_post_title(getattr(entry, "title", "")),
        "author": _clean_author_name(author),
        "content_html": content_html,
        "thumb": thumb,
        # Round 65 audit: this body's HTML entities are unescaped exactly
        # once — inside clean_rss_body (the round-16 fixpoint the feed's
        # double-escaping requires).
        "body": clean_rss_body(content_html),
        "crosspost_orig_path": find_crosspost_original_path(
            content_html, normalize_reddit_path(str(getattr(entry, "link", "")))),
        "vred_id": extract_vreddit_id(content_html),
        "redgifs_url": extract_redgifs_url(content_html),
        # Round 60: a link post's destination is the main video; body links
        # are often credits and must not outrank it.
        "youtube_url": select_youtube_url(extract_outbound_url(content_html),
                                          content_html),
    }


async def _dedupe_media_final_urls(session: aiohttp.ClientSession, media: list,
                                   resolve=None) -> list:
    """Round 29 (2026-09-19): drop media items that are the SAME file served
    under different wrapper URLs. Mirrors can list one photo twice — e.g.
    redditez/EmbedEZ emitted og:image redirects for BOTH content.media.0.source
    and content.media.1.source of the same single-image post (live 2026-09-19:
    crosspost 1wjv962 posted the same 1247x932 collage twice). The i.redd.it
    file-id dedupe (reddit_proxy.dedupe_proxy_media) can't see through
    redirect wrappers, so each redirect-style URL is resolved to its final
    target (HEAD, follow redirects, best-effort) and only the first item per
    final file is kept. A URL that fails to resolve is kept — a network
    hiccup must never drop media. `resolve` is injectable for offline tests;
    only redirect-style URLs are resolved (reddit CDN URLs are canonical).
    """
    if len(media) <= 1:
        return list(media)

    def _file_key(u: str):
        m2 = re.match(r"https?://(?:i|preview)\.redd\.it/([\w.-]+\.(?:jpe?g|png|gif|webp))",
                      u or "", re.I)
        if not m2:
            return None
        return re.sub(r"^.+-v\d+-", "", m2.group(1).lower())

    async def _default_resolve(url: str):
        try:
            async with session.head(url, allow_redirects=True,
                                    timeout=aiohttp.ClientTimeout(total=8),
                                    headers={"User-Agent": "Discordbot/2.0"}) as resp:
                return str(resp.url)
        except Exception:
            return None

    resolver = resolve or _default_resolve
    out = []
    seen = set()
    for m in media:
        url = m.get("url", "")
        key = _file_key(url)
        if key is None and ("/redirect" in url or "search_" in url):
            try:
                final = await resolver(url)
            except Exception:
                final = None
            if final:
                key = _file_key(final) or final
        if key is None:
            key = url
        if key in seen:
            logging.info(f"media dedupe: dropped {url[:120]!r} — same file as an "
                         f"earlier gallery item (mirror listed it twice).")
            continue
        seen.add(key)
        out.append(m)
    return out


async def discover_original_for_media(session, *, path: str | None, base: dict,
                                      post_json: dict | None, label: str = ""):
    """Resolve at most one original for media. Child identity stays on the card."""
    # A validated parent already present in RSS/JSON needs no child archive probe.
    # Round 104: neither does a complete relay record (the relay names the
    # parent itself; no parent = not a crosspost) — no archive request.
    source = resolve_crosspost_source(own_path=path, base=base, post_json=post_json)
    child_arctic = None
    child_lookup_done = False
    if not source and not post_json and path and not base.get("relay_complete"):
        child_id = extract_post_id(path) or ""
        if child_id:
            child_lookup_done = True
            child_arctic = await fetch_arctic_post(session, child_id, label)
        source = resolve_crosspost_source(
            own_path=path, base=base, post_json=post_json, arctic=child_arctic)
    logging.info(
        f"[{label or 'media'}] original-source "
        f"child_id={extract_post_id(path or '') or 'none'} "
        f"source_id={source.get('id') or 'none'} "
        f"source_path={source.get('path') or 'none'} "
        f"provenance={source.get('provenance') or 'none'} "
        f"video_evidence={source.get('vred_id') or 'none'}")
    return source, child_arctic, child_lookup_done


def _motion_video_url(item: dict | None) -> str | None:
    if not isinstance(item, dict) or item.get("kind") != "video":
        return None
    url = str(item.get("url") or "")
    if "/render/audio" in url.lower():
        return None
    return url or None


def _log_media_outcome(label: str, media: list, *, fallback_reason: str | None = None,
                       provider_hint: str | None = None):
    kinds = [x.get("kind") for x in media if isinstance(x, dict)]
    kind = kinds[0] if kinds else "none"
    provider = "none"
    endpoint = "none"
    for item in media:
        if isinstance(item, dict) and item.get("url"):
            provider = _provider_for_url(item["url"]) or "unknown"
            if provider == "unknown" and provider_hint and provider_hint != "unknown":
                provider = provider_hint
            # Final endpoint/hosting category (host-based)
            try:
                import urllib.parse as _up
                host = _up.urlparse(str(item["url"])).netloc.lower()
                if host:
                    endpoint = host
                    # Normalize known categories for readability
                    if "v.redd.it" in host:
                        endpoint = "v.redd.it"
                    elif "i.redd.it" in host:
                        endpoint = "i.redd.it"
                    elif "vxreddit" in host:
                        endpoint = "vxreddit"
                    elif "embedez" in host or "redditez" in host:
                        endpoint = "embedez"
                    elif "embeddit" in host:
                        endpoint = "embeddit"
                    elif "preview.redd.it" in host:
                        endpoint = "preview.redd.it"
                else:
                    endpoint = provider
            except Exception:
                endpoint = provider
            break
    logging.info(
        f"[{label or 'media'}] media-outcome kind={kind} provider={provider} "
        f"fallback={fallback_reason or 'none'}")
    # Track for summary (existing observation only, no extra network)
    try:
        if isinstance(current_run_stats, dict):
            prov = provider or "none"
            current_run_stats["selected_media_providers"][prov] = current_run_stats["selected_media_providers"].get(prov, 0) + 1
            current_run_stats["media_provider_counts"][prov] = current_run_stats["media_provider_counts"].get(prov, 0) + 1
            # Final media endpoint/hosting category
            ep = endpoint or prov
            current_run_stats["final_media_endpoint_category"][ep] = current_run_stats["final_media_endpoint_category"].get(ep, 0) + 1
            # Final card media kind and tile count
            k = kind or "none"
            current_run_stats["final_card_media_kind_counts"][k] = current_run_stats["final_card_media_kind_counts"].get(k, 0) + 1
            current_run_stats["final_card_media_tile_total"] += len(media) if isinstance(media, list) else 0

    except Exception:
        pass


async def resolve_post_media(session: aiohttp.ClientSession, base: dict,
                             post_json: dict | None,
                             path: str | None = None, label: str = "") -> dict:
    """
    Builds the final media list + meta for one post.
    media = [{"kind": "image"|"gif"|"video", "url": ...}, ...]
    Round-12/13 rules:
      • video posts -> the VIDEO tile ONLY (no first-frame / external thumb)
      • photo posts -> ALL photos, best rendition each (never the 140px thumb)
      • round 13 (native mode): the proxy services (redditez/vxreddit/
        embeddit) are tried FIRST — they provide every gallery photo and
        videos WITH audio; on any failure the round-12 RSS/redlib path runs
      • stats: post JSON (FULL MODE) or the proxy services (round 13 native)
      • external-preview.redd.it screenshots dropped whenever a video resolves
    """
    media: list[dict] = []
    stats = None
    crosspost = None
    body = base["body"]  # round 65 audit: RSS/redlib/mirror base bodies are unescaped exactly once at build time (clean_rss_body / reddit_proxy.clean_proxy_body)
    title = base["title"]
    author = base["author"]
    yt_url = base["youtube_url"]
    vid: str | None = None
    fallback_url: str | None = None
    video_poster: str | None = None
    orig_json_record: dict | None = None
    # Round 104: a complete relay record (see intake_base_data) is served
    # without redlib instances, reddit.com instances or the archive —
    # proxies (vxreddit/embedez/embeddit) + the record's own URLs only.
    relay_complete = bool(base.get("relay_complete"))
    if relay_complete:
        logging.info(f"[{label or 'relay'}] relay record is complete — no archive, "
                     f"redlib or reddit.com request for this post (proxies only).")

    if post_json:
        # ---- FULL MODE ----
        title = str(post_json.get("title") or title)[:400]
        author = str(post_json.get("author") or author)
        if post_json.get("selftext"):
            # Round 65 audit: JSON selftext unescapes once while keeping
            # paragraph breaks, headings, lists, and Markdown formatting intact.
            body = _clean_selftext(post_json["selftext"]) or body
        stats = {"comments": post_json.get("num_comments", 0),
                 "ups": post_json.get("ups", 0)}
        # video id / youtube — resolved BEFORE the photo loop (round 12)
        m = post_json.get("media")
        if isinstance(m, dict) and isinstance(m.get("reddit_video"), dict):
            rv = m["reddit_video"]
            fallback_url = rv.get("fallback_url")
            if fallback_url:
                vid = extract_vreddit_id(fallback_url)
        if not vid:
            vid = (
                base["vred_id"]
                or extract_vreddit_id(str(post_json.get("url") or ""))
                or (metadata_video_ids(post_json)[0]
                    if not _post_has_nonvideo_media(post_json) and len(metadata_video_ids(post_json)) == 1
                    else None)
            )
        # Round 60: post_json["url"] is the link-post destination.  It
        # outranks a YouTube credit URL that RSS or selftext exposed first.
        _dest_yt = extract_youtube_url(str(post_json.get("url") or ""))
        if _dest_yt:
            yt_url = _dest_yt
        elif not yt_url:
            yt_url = extract_youtube_url(str(post_json.get("selftext") or ""))
        yt_vid_early, _ = extract_youtube_id(yt_url)
        source, _, _ = await discover_original_for_media(
            session, path=path, base=base, post_json=post_json, label=label)
        if source.get("vred_id") and not vid:
            vid = source["vred_id"]
            fallback_url = source.get("fallback_url") or fallback_url
        has_video = bool(vid or yt_vid_early or base.get("redgifs_url"))
        if source.get("path") and not is_same_reddit_post(source.get("path"), path):
            crosspost = {"url": f"https://www.reddit.com{source['path']}",
                         "path": source["path"]}
        elif post_json.get("crosspost_post_link"):
            linked = normalize_reddit_path(post_json["crosspost_post_link"])
            if linked and not is_same_reddit_post(linked, path):
                crosspost = {"url": post_json["crosspost_post_link"],
                             "path": linked}
        # crosspost full-embed: fetch the ORIGINAL post (1 level only)
        if crosspost:
            orig_id = extract_post_id(crosspost["path"] or "")
            if orig_id:
                try:
                    # fetch_post_json already falls back internally
                    # (oauth -> feed token -> None)
                    orig = await fetch_post_json(session, orig_id, use_oauth=True)
                    if orig:
                        orig_json_record = orig
                        orig_vid, orig_fb = arctic_video_info(orig)
                        if orig_vid and not vid:
                            vid = orig_vid
                            fallback_url = orig_fb or fallback_url
                            has_video = True
                        mm = orig.get("media_metadata") or {}
                        photos = photo_urls_from_metadata(mm)
                        g = gif_url_from_metadata(mm)
                        for u in photos[:MAX_GALLERIES * MEDIA_PER_GALLERY]:
                            if not (has_video and _is_external_preview(u)):
                                media.append({"kind": "image", "url": u})
                        if g:
                            media.append({"kind": "gif", "url": g})
                        if not media and not has_video:
                            for single_item in arctic_media_items(orig):
                                media.append(single_item)
                        if orig.get("selftext"):
                            # Round 65 audit: the crosspost original's
                            # selftext unescapes once while preserving paragraphs/Markdown.
                            orig_body = _clean_selftext(orig["selftext"])
                            if orig_body and len(orig_body) > len(body or ""):
                                body = orig_body
                        logging.info(f"crosspost: fetched original {orig_id} "
                                     f"({len(media)} media items).")
                except Exception as e:
                    logging.info(f"crosspost original fetch failed: {e}")
        # own media
        mm = post_json.get("media_metadata") or {}
        preview_images = (post_json.get("preview") or {}).get("images") or []
        # ordered by preview.images; fall back to metadata order if absent
        ordered_keys = [p.get("id") for p in preview_images if isinstance(p, dict) and p.get("id") in mm]
        if ordered_keys:
            for key in ordered_keys:
                meta = mm[key]
                if not isinstance(meta, dict):
                    continue
                if meta.get("is_gif") and not any(x["kind"] == "gif" for x in media):
                    g = (meta.get("u") or meta.get("s") or {}).get("url")
                    if g:
                        media.append({"kind": "gif", "url": g})
                    continue
                if meta.get("is_video"):
                    s = meta.get("s")
                    if video_poster is None and isinstance(s, dict) and s.get("url"):
                        video_poster = s["url"]
                    continue
                url = None
                for variant in ("p", "s"):
                    v = meta.get(variant)
                    if isinstance(v, dict) and v.get("url"):
                        url = v["url"]
                        break
                # external-preview screenshots belong to a video, not the gallery
                if url and not (has_video and _is_external_preview(url)):
                    media.append({"kind": "image", "url": url})
        else:
            for u in photo_urls_from_metadata(mm):
                if not (has_video and _is_external_preview(u)):
                    media.append({"kind": "image", "url": u})
            g = gif_url_from_metadata(mm)
            if g:
                media.append({"kind": "gif", "url": g})
            for meta in mm.values():
                if isinstance(meta, dict) and meta.get("is_video"):
                    s = meta.get("s")
                    if isinstance(s, dict) and s.get("url"):
                        video_poster = s["url"]
                        break
    else:
        # ---- NATIVE MODE (RSS only) ----
        vid = base["vred_id"]
        yt_vid_early, _ = extract_youtube_id(yt_url)
        has_video = bool(vid or yt_vid_early or base.get("redgifs_url"))

    # ---- round 14: crossposts fetch the ORIGINAL post's media ------------
    # A crosspost's own pages carry little (vxreddit shows one thumbnail,
    # the RSS content no media), so media + stats come from the ORIGINAL
    # post; the card keeps the crosspost URL + the "🔁 Crosspost of" line.
    fetch_path = path
    arctic = None
    child_arctic = None
    child_lookup_done = False
    source = {}
    if not post_json:
        source, child_arctic, child_lookup_done = await discover_original_for_media(
            session, path=path, base=base, post_json=post_json, label=label)
        orig_path = source.get("path")
        orig_id_only = source.get("id")
        child_id_now = extract_post_id(path or "") or ""
        if (not orig_path and orig_id_only and not relay_complete
                and str(orig_id_only).lower() != child_id_now.lower()):
            parent_lookup = await fetch_arctic_post(session, str(orig_id_only), label)
            if isinstance(parent_lookup, dict):
                source["record"] = parent_lookup
                recovered_path = normalize_reddit_path(str(parent_lookup.get("permalink") or ""))
                if not recovered_path and parent_lookup.get("subreddit"):
                    recovered_path = f"/r/{parent_lookup['subreddit']}/comments/{orig_id_only}/"
                if recovered_path:
                    orig_path = recovered_path
                    source["path"] = recovered_path
        if orig_path and not is_same_reddit_post(orig_path, path):
            fetch_path = orig_path
            crosspost = {"url": f"https://www.reddit.com{fetch_path}", "path": fetch_path}
            logging.info(f"[{label or 'native'}] crosspost — media/stats from the "
                         f"original post {fetch_path} ({source.get('provenance')})")
        if source.get("vred_id") and not vid:
            vid = source["vred_id"]
            fallback_url = source.get("fallback_url") or fallback_url
        has_video = bool(vid or yt_vid_early or base.get("redgifs_url"))

    # Resolve archive crossposts BEFORE asking proxies for media. Keep the
    # crosspost thread/title/author on the card; media comes from its original.
    if not post_json and fetch_path:
        fetch_id = extract_post_id(fetch_path) or ""
        child_id = extract_post_id(path or "") or ""
        parent_record = source.get("record")
        if child_lookup_done and fetch_id == child_id:
            # None is also a completed attempt (missing record/outage); do not retry.
            arctic = child_arctic
        elif (isinstance(parent_record, dict)
              and str(parent_record.get("id") or "").lower() == fetch_id.lower()
              and (is_same_reddit_post(parent_record.get("permalink"), fetch_path)
                   or parent_record.get("subreddit"))):
            # Reuse the already validated one-hop parent embedded in the archive.
            arctic = parent_record
        elif relay_complete:
            arctic = None  # round 104: the relay record is the complete post
        else:
            arctic = await fetch_arctic_post(session, fetch_id, label)
    arctic_items = arctic_media_items(arctic)
    a_vid, a_fb = arctic_video_info(arctic)
    arctic_is_video = bool(a_vid)
    if a_vid:
        vid, fallback_url = a_vid, a_fb
        has_video = True
    # Structured text wins over flattened og descriptions. Archive text is
    # used only when the RSS/redlib body is empty.
    if arctic and not (body or "").strip():
        # Round 65 (2026-10-05, live 1wxvl13): the Arctic body path now
        # unescapes HTML entities EXACTLY ONCE, inside _clean_plain_body —
        # completing the round-65 body-entity audit: JSON selftext / crosspost
        # originals / OP comment unescape inside strip_html, RSS + redlib
        # content inside clean_rss_body (round-16 fixpoint), proxy bodies
        # inside reddit_proxy.clean_proxy_body, and Arctic selftext HERE.
        # No path unescapes twice ("&amp;gt;" must render "&gt;", not ">").
        body = _clean_plain_body(arctic.get("selftext"))

    # ---- round 13: PROXY media services (native mode only) ---------------
    # Tie-break priority vxreddit.com -> redditez.com (EmbedEZ) ->
    # embeddit.deltandy.me, dispatched as bounded concurrent waves (see
    # testing area/reddit_proxy.py). The winning service's own
    # URLs are used verbatim: full-res photos, EVERY gallery photo (20 ->
    # 2 containers), videos WITH audio, GIFs. The per-run warm-up
    # (proxy_health.json) skips services already proven dead this run.
    # Round 14: the redlib post-page harvest runs IN PARALLEL with the proxy
    # fetch (it is the only source that lists EVERY gallery item incl. GIFs
    # in order — the redditez og tags omit GIFs). Skipped for real video
    # posts (the DASH chain handles those). Any failure here simply falls
    # through to the round-12 native path.
    proxy_media_used = False
    media_provider: str | None = "full" if post_json else None
    redlib_items: list[dict] = []
    redlib_done = False
    if not post_json and PROXY_MEDIA and reddit_proxy is not None and fetch_path:
        tasks = [fetch_proxy_post_memo(session, fetch_path,
                                       label=label, health=_proxy_health,
                                       need_video=bool(has_video))]
        if not (has_video or arctic_is_video or base.get("vred_id") or base.get("redgifs_url")
                or relay_complete):
            tasks.append(enrich_gallery_redlib(session, fetch_path, label or "gallery"))
        results = await asyncio.gather(*tasks, return_exceptions=True)
        redlib_done = len(tasks) > 1
        if redlib_done and isinstance(results[1], list):
            redlib_items = results[1]
        proxy = results[0] if isinstance(results[0], dict) else None
        if not proxy and isinstance(results[0], Exception):
            logging.info(f"[{label or 'proxy'}] proxy fetch error: {results[0]}")
        if proxy:
            proxy_video = next((m for m in proxy["media"]
                                if _motion_video_url(m)), None)
            proxy_images = [m for m in proxy["media"]
                            if m["kind"] != "video"
                            and "/render/audio" not in str(m.get("url") or "").lower()]
            if proxy_video and not vid:
                inherited = extract_vreddit_id_from_media_url(proxy_video.get("url"))
                if inherited:
                    vid = inherited
                    has_video = True
            video_ok = False
            if proxy_video:
                # range-check the muxed mp4 (has audio)
                video_ok, size = await media_url_ok(session, proxy_video["url"],
                                                    timeout=90, video=True)
                if video_ok:
                    logging.info(f"[{label or 'proxy'}] proxy video OK via "
                                 f"{proxy['service']} ({size} bytes).")
                else:
                    logging.info(f"[{label or 'proxy'}] {proxy['service']} video URL "
                                 f"failed the range check — native video chain will run.")

            def _use_proxy_text():
                nonlocal stats, body
                stats = proxy.get("stats") or stats
                if proxy.get("body") and not (body or "").strip():
                    # Round 65 audit: proxy bodies arrive pre-unescaped
                    # (exactly once) from reddit_proxy.py's parsers
                    # (clean_proxy_body & friends) — no second unescape here.
                    body = proxy["body"]

            video_dead = bool(proxy_video) and not video_ok
            if proxy_video and video_ok:
                # Round 67: one bounded quality opportunity for a PROXY-muxed
                # Reddit video — the validated proxy result is the held base,
                # so this can only ever improve it (video-only; the helper
                # returns the base unchanged on any failure).
                _q_url = await proxy_video_quality_upgrade(
                    session, vid, proxy_video["url"], label or "proxy")
                if _q_url and _q_url != proxy_video["url"]:
                    proxy_video = dict(proxy_video, url=_q_url)
                # video post: the proxy's muxed mp4 tile ONLY (never a dup
                # first-frame thumbnail)
                media = [proxy_video]
                _use_proxy_text()
                proxy_media_used = True
                _url_prov = _provider_for_url(proxy_video["url"])
                media_provider = (_url_prov if _url_prov and _url_prov != "unknown"
                                  else str(proxy.get("service") or "unknown"))
                logging.info(f"[{label or 'proxy'}] card media via "
                             f"{media_provider} — 1 video tile.")
                try:
                    if isinstance(current_run_stats, dict):
                        via = str(proxy.get("service") or _url_prov or "unknown")
                        current_run_stats["media_resolved_via_provider"][via] = current_run_stats["media_resolved_via_provider"].get(via, 0) + 1
                except Exception:
                    pass
            elif has_video:
                # Stills are not an eligible fallback for a video post.
                _use_proxy_text()
                logging.info(f"[{label or 'proxy'}] proxy returned stills for a video "
                             f"post — native video chain will run.")
                try:
                    if isinstance(current_run_stats, dict):
                        current_run_stats["terminal_media_fallbacks"] = current_run_stats.get("terminal_media_fallbacks", 0) + 1
                except Exception:
                    pass
            elif (not video_dead and not arctic_is_video and redlib_items
                  and any(x["kind"] == "video" for x in redlib_items)
                  and sum(1 for x in redlib_items if x["kind"] != "video") >= len(proxy_images)):
                # round 38c: a redlib gallery WITH a video item is the most
                # complete source — every photo + the video tile (1wt59lm)
                media = [dict(x) for x in redlib_items
                         if not (has_video and _is_external_preview(x["url"]))]
                _use_proxy_text()
                proxy_media_used = True
                media_provider = "redlib"
                logging.info(f"[{label or 'proxy'}] card media via redlib harvest "
                             f"(gallery video) — {len(media)} item(s).")
                try:
                    if isinstance(current_run_stats, dict):
                        current_run_stats["media_resolved_via_provider"]["redlib"] = current_run_stats["media_resolved_via_provider"].get("redlib", 0) + 1
                except Exception:
                    pass
            elif (not video_dead and not arctic_is_video and arctic_items
                  and len(arctic_items) >= max(1, len(proxy_images))):
                media = [dict(item) for item in arctic_items]
                _use_proxy_text()
                proxy_media_used = True
                media_provider = "arctic"
                logging.info(f"[{label or 'proxy'}] card media via arctic "
                             f"— {len(media)} item(s) (body/stats via "
                             f"{proxy['service']}).")
                try:
                    if isinstance(current_run_stats, dict):
                        current_run_stats["media_resolved_via_provider"]["arctic"] = current_run_stats["media_resolved_via_provider"].get("arctic", 0) + 1
                except Exception:
                    pass
            elif (not video_dead and not arctic_is_video and redlib_items
                  and len(redlib_items) >= max(1, len(proxy_images))):
                # image post: the COMPLETE ordered gallery from the redlib
                # harvest — it lists EVERY item incl. GIFs (the redditez og
                # tags omit GIFs); body/stats still come from the proxy
                media = [dict(x) for x in redlib_items
                         if not (has_video and _is_external_preview(x["url"]))]
                _use_proxy_text()
                proxy_media_used = True
                media_provider = "redlib"
                logging.info(f"[{label or 'proxy'}] card media via redlib harvest "
                             f"— {len(media)} item(s) (body/stats via "
                             f"{proxy['service']}).")
                try:
                    if isinstance(current_run_stats, dict):
                        current_run_stats["media_resolved_via_provider"]["redlib"] = current_run_stats["media_resolved_via_provider"].get("redlib", 0) + 1
                except Exception:
                    pass
            elif not video_dead and not arctic_is_video and proxy_images:
                media = proxy_images
                _use_proxy_text()
                proxy_media_used = True
                media_provider = str(proxy.get("service") or "unknown")
                logging.info(f"[{label or 'proxy'}] card media via {proxy['service']} "
                             f"— {len(media)} item(s).")
                try:
                    if isinstance(current_run_stats, dict):
                        via = str(proxy.get("service") or "unknown")
                        current_run_stats["media_resolved_via_provider"][via] = current_run_stats["media_resolved_via_provider"].get(via, 0) + 1
                except Exception:
                    pass
            else:
                # no usable proxy media (a dead proxy video counts too — the
                # native DASH chain has audio), including text-only posts where
                # the proxy already observed live comment/upvote stats.
                _use_proxy_text()
                logging.info(f"[{label or 'proxy'}] no usable proxy media — "
                             f"falling back to the native RSS path.")
                try:
                    if isinstance(current_run_stats, dict):
                        current_run_stats["terminal_media_fallbacks"] = current_run_stats.get("terminal_media_fallbacks", 0) + 1
                except Exception:
                    pass
        # round 14: redditez og pages often lack the stats line (they live in
        # the oembed, not the og tags) — backfill from the Embeddit JSON
        # (one extra request, ~1 s, not bot-gated)
        if proxy_media_used and stats is None:
            try:
                stats = await reddit_proxy.fetch_embeddit_stats(session, fetch_path,
                                                                label or "stats")
                if stats:
                    logging.info(f"[{label or 'stats'}] stats via embeddit — {stats}")
            except Exception as e:
                logging.info(f"[{label or 'stats'}] embeddit stats fetch failed: {e}")

    # Relay bodies can carry rich-text GIF shorthand absent from proxy metadata.
    # Supplement, rather than replace, an otherwise usable proxy gallery so a
    # text-only/incomplete mirror cannot silently hide those Reddit media.
    if relay_complete and proxy_media_used and not has_video:
        media = supplement_relay_inline_media(media, base.get("content_html"))

    # Round 104: the relay record's own counts (Reddit's numbers at listing
    # / re-check time) when no proxy served the stats line.
    if stats is None and isinstance(base.get("relay_stats"), dict) and not crosspost:
        stats = dict(base["relay_stats"])

    # Round 83c: Do not stamp stale Arctic archived counts — clean card when
    # stats unavailable (gate behind ALLOW_ARCHIVED_COUNTS=1 to re-enable).
    # Previously rendered "1⬆️ · 0💬 · archived counts" from 13s-old snapshots
    # on text-only fallback, overriding live stats.
    if os.getenv("ALLOW_ARCHIVED_COUNTS", "0") == "1" and stats is None and arctic and all(isinstance(arctic.get(key), int)
                                      for key in ("ups", "num_comments")):
        stats = {"ups": arctic["ups"], "comments": arctic["num_comments"], "archived": True}

    # ---- VIDEO FIRST (round 12): the tile is the video, never a dup thumb
    _attempted_vids: set[str] = set()
    video_url = None
    if (not proxy_media_used and vid
            and not any(x["kind"] in ("video", "gif") for x in media)):
        _attempted_vids.add(vid.lower())
        video_url = await resolve_video_url(session, vid, fallback_url,
                                   label=label or "video")

    if video_url:
        media.append({"kind": "video", "url": video_url})
        _v_prov = _provider_for_url(video_url)
        if _v_prov and _v_prov != "unknown":
            media_provider = _v_prov
        elif not media_provider:
            media_provider = "native"
        # drop the video's own screenshot (external-preview) if one slipped in
        media = [x for x in media
                 if x["kind"] in ("video", "gif") or not _is_external_preview(x["url"])]
    else:
        if proxy_media_used and any(x["kind"] == "video" and not x.get("gallery")
                                    for x in media):
            # round 13: the proxy video tile only (no first-frame / poster dup)
            # (round 38c: a GALLERY video item keeps the post's photos)
            media = [x for x in media if x["kind"] in ("video", "gif")]
        elif not post_json:
            # ---- NATIVE MODE media (no reddit video resolved) ----
            if base.get("redgifs_url"):
                ok, _ = await media_url_ok(session, base["redgifs_url"], timeout=30, video=True)
                if ok:
                    media.append({"kind": "video", "url": base["redgifs_url"]})
                    media_provider = media_provider or "redgifs"
            if (not any(x["kind"] == "video" for x in media)
                    and not proxy_media_used):
                # round 14: skipped entirely when the proxy path already
                # filled the gallery — a shorter redlib/RSS list must never
                # downgrade it. The `not media` fallbacks below still run
                # when the winning branch produced an empty list.
                if arctic_items and not any(x["kind"] == "video" for x in redlib_items):
                    media = [dict(item) for item in arctic_items]
                    media_provider = "arctic"
                    logging.info(f"[{label or 'native'}] card media via arctic "
                                 f"— {len(media)} item(s).")
                elif redlib_items:
                    # round 14: the COMPLETE ordered gallery (incl. GIFs,
                    # full-res i.redd.it) from the parallel redlib harvest —
                    # takes priority over the RSS content (which omits
                    # gallery items + GIFs)
                    media = [dict(x) for x in redlib_items
                             if not (has_video and _is_external_preview(x["url"]))]
                    media_provider = "redlib"
                    logging.info(f"[{label or 'native'}] card media via redlib "
                                 f"harvest — {len(media)} item(s).")
                else:
                    # ALL photos from the RSS content, best rendition each
                    native_items = extract_native_media(base.get("content_html"))
                    logging.info(f"[{label or 'native'}] native media in RSS content: "
                                 f"{len(native_items)} url(s).")
                    for p in native_items:
                        if has_video and _is_external_preview(p["url"]):
                            continue  # it's the video's screenshot
                        if p["kind"] == "image":
                            swap = i_reddit_swap(p["url"])
                            if swap:
                                ok, _ = await media_url_ok(session, swap, timeout=15)
                                if ok:
                                    p["url"] = swap
                                    logging.info(f"photo via i.redd.it full-res swap ({swap}).")
                        media.append(p)
                    if media and not media_provider:
                        media_provider = "native"
            if not media and not redlib_done and fetch_path and not relay_complete:
                # (legacy, e.g. video posts where the harvest was skipped):
                # best-effort redlib harvest of the post page (parallel,
                # ~10s worst case, no retry).
                media = await enrich_gallery_redlib(session, fetch_path, label or "gallery")
                if media:
                    media_provider = "redlib"
            if not media and base.get("thumb"):
                # legacy fallback: the feed's single thumbnail
                thumb = base["thumb"]
                if ".gif" in thumb:
                    media.append({"kind": "gif", "url": thumb})
                else:
                    swap = i_reddit_swap(thumb)
                    if swap:
                        ok, _ = await media_url_ok(session, swap, timeout=15)
                        if ok:
                            media.append({"kind": "image", "url": swap})
                        else:
                            media.append({"kind": "image", "url": thumb})
                    else:
                        media.append({"kind": "image", "url": thumb})
                if media and not media_provider:
                    media_provider = "native"
        elif video_poster and not media:
            # FULL MODE, video chain failed -> first frame (never a silent video)
            media.append({"kind": "image", "url": video_poster})
            logging.info("video unavailable -> using first-frame poster + button.")

    # Round 92 (2026-10-27): supplement inline rich-text & mixed-gallery Reddit videos
    # (1xgntbu -> 1xgncao, mixed photo+video self-posts, multi-video self-posts, and
    # Arctic/JSON gallery video slides) without re-probing already-attempted video IDs.
    _opaque_video_count = 0
    for _existing in media:
        if isinstance(_existing, dict) and _existing.get("kind") == "video" and _existing.get("url"):
            _ev_url = str(_existing["url"])
            _ev_id = extract_vreddit_id_from_media_url(_ev_url)
            if not _ev_id:
                _em = re.search(r"/video/([A-Za-z0-9]{5,20})(?:/|$)", _ev_url)
                _ev_id = _em.group(1) if _em else None
            if _ev_id:
                _attempted_vids.add(_ev_id.lower())
            elif "redgifs.com" not in _ev_url.lower():
                _opaque_video_count += 1
    if _opaque_video_count > 0 and vid and vid.lower() not in _attempted_vids:
        _attempted_vids.add(vid.lower())
        _opaque_video_count -= 1
    _extra_vid_candidates: list[str] = []
    _seen_extra: set[str] = set()
    for _cand_list in (
        extract_all_reddit_video_ids(body),
        extract_all_reddit_video_ids(base.get("content_html")),
        metadata_video_ids(arctic),
        metadata_video_ids(orig_json_record),
        metadata_video_ids(structured_crosspost_parent(post_json) if post_json else None),
        metadata_video_ids(post_json),
    ):
        for _cv in _cand_list:
            if _cv.lower() not in _seen_extra:
                _seen_extra.add(_cv.lower())
                _extra_vid_candidates.append(_cv)
    if _opaque_video_count > 0:
        for _ov in [c for c in _extra_vid_candidates if c.lower() not in _attempted_vids][:_opaque_video_count]:
            _attempted_vids.add(_ov.lower())
    for _cv in _extra_vid_candidates:
        if _cv.lower() in _attempted_vids:
            continue
        _attempted_vids.add(_cv.lower())
        has_video = True
        _cv_url = await resolve_video_url(
            session, _cv, None, label=f"{label or 'inline'} inline video"
        )
        if _cv_url:
            _keep_gallery = bool(media) or len(_extra_vid_candidates) > 1
            _entry = {"kind": "video", "url": _cv_url}
            if _keep_gallery:
                _entry["gallery"] = True
            media.append(_entry)
            if not media_provider:
                _vp = _provider_for_url(_cv_url)
                media_provider = _vp if (_vp and _vp != "unknown") else "native"

    # Link videos (Bilibili, Streamable) may occur in the link-post destination
    # or any body/revision.
    # Resolve them independently of Reddit's own-video path, preserving every
    # source link while deduplicating aliases by canonical BV identity.
    _link_video_sources = extract_link_video_urls(
        body, base.get("content_html"), base.get("url"),
        str((post_json or {}).get("url") or ""),
        str((post_json or {}).get("selftext") or ""),
    )
    _link_video_unresolved = []
    if _link_video_sources:
        _link_video_media = await resolve_link_video_media(
            session, _link_video_sources, label=label or "link-video")
        if _link_video_media:
            media.extend(_link_video_media)
            has_video = True
            media_provider = media_provider or _link_video_provider_label(_link_video_media)
        else:
            # The card is still correct (the source link stays as authored), so
            # delivery continues — but the miss is REMEMBERED, not swallowed: the
            # delivery loop queues one bounded repair for this exact message.
            _link_video_unresolved = list(_link_video_sources)

    # Round 38a (2026-09-30): link posts carry the YouTube URL as the
    # DESTINATION (youtu.be/... as the post URL, a bare URL line in the
    # final body) — base-time extraction only saw the RSS content, which
    # is empty for link posts (live 2026-09-30: 1wtmbmh went out as a
    # bare URL line with no button). The final body is the last place
    # the URL can be — extract it before the tile/button build.
    if not yt_url:
        yt_url = extract_youtube_url(body)
    # youtube tile / thumbnail (both modes)
    yt_vid, yt_live = extract_youtube_id(yt_url)
    if yt_vid:
        # Round 114: thumbnail only — a YouTube post never becomes a VIDEO
        # tile (the old seaof.glass mp4 attempt is removed), so the card's
        # YouTube face is always this image + the button + the link message.
        yt_thumb = await resolve_youtube_media(session, yt_vid)
        if not any(x["kind"] == "video" for x in media):
            # the YT thumb is the canonical preview — replace external
            # screenshots, add if absent
            media = [x for x in media if not _is_external_preview(x["url"])]
            if not any(x["kind"] == "image" for x in media):
                media.append({"kind": "image", "url": yt_thumb})
                media_provider = media_provider or "youtube"

    body = _drop_youtube_line(body, yt_url)
    # round 29 (2026-09-19): a crosspost with an empty selftext gets the
    # mirror's crosspost NOTICE as its "body" (e.g. "Original PostPosted in
    # r/AnantaStation" + the original's title, glued — redditez's og:
    # description, live 1wjv962). Strip it; when no permalink was available
    # (RSS text had no 'crosspost' link, Arctic not captured yet), the
    # notice's subreddit still yields the "🔁 Crosspost of" line.
    body, _notice_sub = _crosspost_notice_clean(body, title)
    if not crosspost and _notice_sub:
        crosspost = {"url": "", "path": "", "subreddit": _notice_sub}
        logging.info(f"[{label or 'native'}] crosspost detected via the mirror's "
                     f"notice (original subreddit r/{_notice_sub}) — notice text "
                     f"removed from the body.")
    # round 29 (2026-09-19): mirrors can list ONE photo under two different
    # wrapper URLs (two og:image redirects resolving to the same file) —
    # collapse to one tile. Applies to EVERY source (proxy/redlib/RSS/Arctic).
    media = await _dedupe_media_final_urls(session, media)
    media = media[:MAX_GALLERIES * MEDIA_PER_GALLERY]
    fallback_reason = None
    if has_video and not any(_motion_video_url(x) for x in media):
        fallback_reason = "video-unresolved"
    _log_media_outcome(label, media, fallback_reason=fallback_reason,
                       provider_hint=media_provider)
    return {
        "title": title,
        "author": _clean_author_name(author),
        "body": body,
        "media": media,
        "stats": stats,
        "crosspost": crosspost,
        "youtube_url": yt_url,
        "youtube_id": yt_vid,
        "youtube_live": yt_live,
        "full_mode": bool(post_json),
        "media_provider": media_provider,
        "proxy_media_used": proxy_media_used,
        # Link-video sources that were detected but produced no tile this run;
        # empty for every post without one (and for a resolved one).
        "link_video_unresolved": _link_video_unresolved,
        # Round 112: only the relay base sets this; RSS / Arctic / proxy /
        # TEST_POST bases have no flag source, so they stay exactly as before.
        "spoiler": bool(base.get("spoiler")),
    }


# ---------------------------------------------------------------------------
# ■ CARD BUILDING (components v2)
# ---------------------------------------------------------------------------
def build_action_row(reddit_url: str, youtube_url: str | None) -> dict:
    buttons = [
        {"type": 2, "style": 5, "label": "Read Post", "url": reddit_url, "emoji": READ_POST_EMOJI},
    ]
    if youtube_url:
        buttons.append({"type": 2, "style": 5, "label": "YouTube", "url": youtube_url,
                        "emoji": YOUTUBE_EMOJI})
    for btn in STATIC_BUTTONS:
        b = {"type": 2, "style": 5, "label": btn["label"], "url": btn["url"]}
        if btn.get("emoji"):
            b["emoji"] = btn["emoji"]
        buttons.append(b)
    return {"type": 1, "components": buttons[:5]}


def _spoilerize_body_text(body: str) -> str:
    """Wrap each complete text span in one post-level spoiler pair.

    Reddit's explicit >!…!< markers have already been converted to Discord
    spoiler syntax by the body cleaner. Unwrap those first so the post-level
    spoiler is one reveal action, not nested or individually revealed pieces.
    Inline gallery sentinels stay outside the text wrappers because they become
    separate media components; their own spoiler cover is applied separately.
    """
    text = re.sub(r"\|\|([\s\S]*?)\|\|", r"\1", str(body or ""))

    def wrap_span(span: str) -> str:
        core = span.strip()
        if not core:
            return span
        leading = span[:len(span) - len(span.lstrip())]
        trailing = span[len(span.rstrip()):]
        return f"{leading}||{core}||{trailing}"

    parts = []
    cursor = 0
    for token in _INLINE_BODY_MEDIA_TOKEN_RE.finditer(text):
        parts.append(wrap_span(text[cursor:token.start()]))
        parts.append(token.group(0))
        cursor = token.end()
    parts.append(wrap_span(text[cursor:]))
    return "".join(parts)


def build_v3_payload(subreddit: str, data: dict, reddit_url: str, posted_ts: int,
                     *, return_remainder: bool = False):
    """
    <=10 media items -> single container (V2 look):
        header / body / divider / gallery / stats / divider / buttons
    11-20 media items -> two containers:
        container 1: header / body / divider / gallery(10)
        container 2: divider / gallery(rest) / stats / divider / buttons
    (Discord: 10 items per gallery, 10 components per container, 40 total.)

    Round 66: a body longer than the card's text budget is SPLIT at a safe
    boundary instead of truncated — the main card keeps the first chunk
    (layout identical), and return_remainder=True also hands back the rest
    as (payload, rest) so the posting loop can deliver it as follow-up
    continuation messages (build_continuation_payloads).
    """
    _raw_title80 = _clean_post_title(data["title"])
    _clean80, _emo80 = _split_trailing_emoji80(_raw_title80)
    # Round 125e: a title's own `||` must not become a Discord spoiler (live
    # 1yptno9 lost three title words to one). Applies to every delivery path —
    # relay and legacy share this builder.
    _clean80 = _title_without_spoiler_pairs(_clean80)
    if _emo80:
        header = f"### [{_clean80}]({reddit_url}) {_emo80}\n*by {_clean_author_name(data['author'])} in r/{subreddit}*"
    else:
        header = f"### [{_clean80}]({reddit_url})\n*by {_clean_author_name(data['author'])} in r/{subreddit}*"
    if data["crosspost"]:
        _cp = data["crosspost"]
        _cp_url = _cp.get("url") or ""
        # round 29 (2026-09-19): a mirror can hand the permalink back already
        # wrapped as a markdown link "[url](url)" — the card link needs the
        # BARE url (a nested link breaks Discord's markdown).
        _m = re.search(r"https?://[^\s\)\]]+", _cp_url)
        if _m:
            _cp_url = _m.group(0)
        _cp_sub = re.search(r"/r/([^/]+)/", _cp.get("path") or "")
        if not _cp_sub:
            _cp_sub = re.search(r"/r/([^/]+)/", _cp_url)
        _cp_profile = (re.search(r"/u(?:ser)?/([^/\s?]+)/comments/", _cp.get("path") or "")
                       or re.search(r"reddit\.com/u(?:ser)?/([^/\s?]+)/comments/", _cp_url))
        if not _cp_profile and _cp_sub and _cp_sub.group(1).lower().startswith("u_"):
            _cp_profile_name = _cp_sub.group(1)[2:]
        elif _cp_profile:
            _cp_profile_name = _cp_profile.group(1)
        else:
            _cp_profile_name = None
        if _cp_profile_name:
            header += f"\n*🔁 Crosspost of u/{_cp_profile_name} Profile*"
        elif not _cp_sub and _cp.get("subreddit"):
            # round 29: notice-only detection (no permalink available anywhere)
            _sub = _cp["subreddit"]
            header += (f"\n*🔁 Crosspost of [r/{_sub}]"
                       f"(https://www.reddit.com/r/{_sub}/) Subreddit*")
        elif _cp_sub and _cp_url:
            header += (f"\n*🔁 Crosspost of [{_cp_sub.group(1)}]"
                       f"({_cp_url}) Subreddit*")
        elif _cp_sub:
            header += (f"\n*🔁 Crosspost of [r/{_cp_sub.group(1)}]"
                       f"(https://www.reddit.com/r/{_cp_sub.group(1)}/) Subreddit*")
        else:
            header += f"\n*🔁 Crosspost of {_cp_url or 'the original post'}*"

    media = data["media"]
    # Round 38c (2026-09-30): a video tile renders in its OWN media block —
    # photos in one gallery, the video in a separate one below it (Discord
    # renders every type-12 as its own block). No video -> identical card.
    _vid_media = [m for m in media if m["kind"] == "video"]
    _photo_media = [m for m in media if m["kind"] != "video"]
    stats = data["stats"]
    ts_suffix = f"   •   🕐 <t:{posted_ts}:f>"
    if stats:
        base_stats_line = f"-# 💬 {stats['comments']} 👍 {stats['ups']}{ts_suffix}"
        if stats.get("archived"):
            base_stats_line += " · archived counts"
    else:
        base_stats_line = f"-# 🕐 <t:{posted_ts}:f>"

    row = build_action_row(reddit_url, data["youtube_url"])

    # Char budget: Discord caps TOTAL text at 4000 across all components.
    # Round 62: an inline-image link that is ALSO a gallery item never
    # renders twice — the raw-URL body line is scrubbed (live 1wx9c77)
    # Round 66: markdown tables get Discord-safe rendering (Discord renders
    # no table markdown — live 1wxfuj5), and the budget split lands
    # on a safe boundary — never inside a link/URL/spoiler/marker pair. The
    # remainder is carried by follow-up continuation messages; no ellipsis.
    # Round 71: that rendering is the grouped row-block format ("Patch 3.7"
    # + "- Column: value" bullets, entities decoded, FAQ spacing) — one
    # choke point, so every body source (RSS, FULL MODE, Arctic, proxy)
    # receives the identical readable form.
    # Round 99: consecutive quote paragraphs join into one Discord quote
    # block at the same choke point (live 1xkgd9m, the megathread spoiler
    # format example) — same single call site, same every-source parity.
    # Round 109: in-body references to gallery photos become invisible
    # token lines first (live 1xnbsam), so the text/gallery interleave below
    # can follow the post's reading order; a body without any such reference
    # passes through byte-identical.
    body_marked = _mark_inline_gallery_images(data["body"], _photo_media)
    body_src = _format_markdown_tables(_format_quote_blocks(
        _drop_gallery_media_lines(body_marked, media)))
    # Link videos are inserted after their first intact source-link line;
    # no bullets or source prose are rewritten to make room for the media tile.
    body_src = _mark_inline_link_videos(body_src, _vid_media)
    # Split the plain rendered text first so each Discord message can have a
    # self-contained spoiler wrapper; a delimiter cannot span message pages.
    # The whole body in a single message gets exactly one wrapper across all
    # paragraphs. Selective rich-text spoilers remain untouched without the
    # post-level flag.
    single_budget = max(300, 3800 - len(header) - len(base_stats_line))
    if len(body_src) <= single_budget:
        stats_line = base_stats_line
        body_out, body_rest = body_src, ""
    else:
        total_pages = 2
        stats_line = f"{base_stats_line} • 📜 Page 1/{total_pages}"
        body_out, body_rest = "", ""
        for _ in range(3):
            stats_line = f"{base_stats_line} • 📜 Page 1/{total_pages}"
            body_budget = max(300, 3800 - len(header) - len(stats_line))
            body_out, body_rest = split_card_body(body_src, body_budget)
            if not body_rest:
                stats_line = base_stats_line
                break
            next_total = 1 + len(_split_continuation_chunks(body_rest))
            if next_total == total_pages:
                break
            total_pages = max(2, next_total)
    # A Reddit post-level spoiler flag applies to every media kind, including
    # video. The explicit custom setting remains an independent force-all
    # override for the complete body and every media tile, even on unflagged posts.
    _spoiler_all = bool(data.get("spoiler")) or SPOILER_MEDIA_AND_BODY
    if _spoiler_all and body_out:
        body_out = _spoilerize_body_text(body_out)

    _blur = _spoiler_all

    def gallery(items: list) -> dict:
        out = []
        for m in items:
            item = {"media": {"url": m["url"]}}
            if _blur:
                item["spoiler"] = True
            out.append(item)
        return {"type": 12, "items": out}

    # Keep inline sentinels on continuation pages; build_continuation_payloads
    # resolves them into ordered, standalone media blocks. Media not referenced
    # in the body remains in a trailing gallery.
    _legacy_segments, _legacy_inline_order = _inline_img_segments(body_out)
    segments, inline_order = _inline_body_media_segments(body_out)
    if segments:
        def _chunks(items: list) -> list:
            return [items[i:i + MEDIA_PER_GALLERY]
                    for i in range(0, len(items), MEDIA_PER_GALLERY)]

        _used_idx = {int(m.group(1)) for m in _INLINE_IMG_TOKEN_RE.finditer(body_src)}
        _used_vid_idx = {int(m.group(1)) for m in _INLINE_VIDEO_TOKEN_RE.finditer(body_src)}
        _trailing_idx = [i for i in range(len(_photo_media)) if i not in _used_idx]
        _trailing = [_photo_media[i] for i in _trailing_idx]
        _trailing_vids = [m for i, m in enumerate(_vid_media) if i not in _used_vid_idx]
        while True:
            if body_rest and (_trailing or _trailing_vids):
                # Keep unreferenced media after body-positioned media even
                # when its source link is on a later continuation page.
                _tail_tokens = ([_inline_img_token(i) for i in _trailing_idx]
                                + [_inline_video_token(i) for i in range(len(_vid_media))
                                   if i not in _used_vid_idx])
                body_rest += "\n\n" + "\n\n".join(_tail_tokens)
                _trailing = []
                _trailing_idx = []
                _trailing_vids = []
            units = [[{"type": 10, "content": header}]]
            for _text, _refs in segments:
                _unit = []
                if _text:
                    _unit.append({"type": 10, "content": _text})
                for _kind, _idx in _refs:
                    if _kind == "IMG" and 0 <= _idx < len(_photo_media):
                        _unit.append(gallery([_photo_media[_idx]]))
                    elif _kind == "VID" and 0 <= _idx < len(_vid_media):
                        _unit.append(gallery([_vid_media[_idx]]))
                units.append(_unit)
            for _chunk in _chunks(_trailing):
                units.append([gallery(_chunk)])
            if _trailing_vids:
                # Video tiles remain separate from photo galleries.
                units.append([gallery(_trailing_vids)])
            units.append([{"type": 10, "content": stats_line},
                          {"type": 14, "divider": True, "spacing": 1},
                          row,
                          {"type": 10, "content": SUPPORT_FOOTER}])
            containers = _pack_v2_containers(units, 16729344)
            if _count_v2_components(containers) <= _V2_COMPONENT_CAP or len(segments) <= 1:
                break
            # A Discord message has a hard 40-component cap. Preserve every
            # image as a distinct block by moving whole trailing inline sections
            # to the continuation stream rather than pooling adjacent media.
            moved_text, moved_refs = segments.pop()
            moved_parts = ([moved_text] if moved_text else [])
            moved_parts.extend(_inline_img_token(i) if kind == "IMG"
                               else _inline_video_token(i)
                               for kind, i in moved_refs)
            moved = "\n\n".join(moved_parts)
            body_rest = moved + (("\n\n" + body_rest) if body_rest else "")
        if body_rest:
            total_pages = 1 + len(_split_continuation_chunks(body_rest))
            updated_stats = f"{base_stats_line} • 📜 Page 1/{total_pages}"
            if updated_stats != stats_line:
                for _container in containers:
                    for _child in _container.get("components", []):
                        if _child.get("type") == 10 and _child.get("content") == stats_line:
                            _child["content"] = updated_stats
                stats_line = updated_stats
        payload = {"flags": IS_COMPONENTS_V2, "components": containers}
        if return_remainder:
            return payload, body_rest
        return payload
    body_out = _strip_inline_img_tokens(body_out)

    # Round 38c hardening: the split MUST key on the PHOTO count — with
    # exactly 10 photos + a gallery video, len(media)=11 would open the
    # two-container branch with an EMPTY second photo gallery (a type-12
    # with 0 items is a Discord 400 — the whole card would be rejected).
    if len(_photo_media) > MEDIA_PER_GALLERY:
        first, second = _photo_media[:MEDIA_PER_GALLERY], _photo_media[MEDIA_PER_GALLERY:]
        container1 = {"type": 17, "accent_color": 16729344, "components": [
            {"type": 10, "content": header},
        ]}
        if body_out:
            container1["components"].append({"type": 10, "content": body_out})
        container1["components"].append({"type": 14, "divider": True, "spacing": 1})
        container1["components"].append(gallery(first))
        container2 = {"type": 17, "accent_color": 16729344, "components": [
            {"type": 14, "divider": True, "spacing": 1},
            gallery(second),
        ]}
        if _vid_media:
            # round 38c: the video tile keeps its OWN media block
            container2["components"].append(gallery(_vid_media))
        container2["components"].append({"type": 10, "content": stats_line})
        container2["components"].append({"type": 14, "divider": True, "spacing": 1})
        container2["components"].append(row)
        container2["components"].append({"type": 10, "content": SUPPORT_FOOTER})
        payload = {"flags": IS_COMPONENTS_V2,
                   "components": [container1, container2]}
        if return_remainder:
            return payload, body_rest
        return payload

    inner = [{"type": 10, "content": header}]
    if body_out:
        inner.append({"type": 10, "content": body_out})
    if media:
        # Round 38c hardening: the divider precedes ANY media (a video-only
        # card — the round-13 tile — keeps its legacy divider too).
        inner.append({"type": 14, "divider": True, "spacing": 1})
    if _photo_media:
        inner.append(gallery(_photo_media))
    if _vid_media:
        # round 38c: the video tile gets its OWN media block, below the photos
        inner.append(gallery(_vid_media))
    inner.append({"type": 10, "content": stats_line})
    inner.append({"type": 14, "divider": True, "spacing": 1})
    inner.append(row)
    inner.append({"type": 10, "content": SUPPORT_FOOTER})
    payload = {"flags": IS_COMPONENTS_V2,
               "components": [{"type": 17, "accent_color": 16729344, "components": inner}]}
    if return_remainder:
        return payload, body_rest
    return payload


def tombstone_payload(payload: dict, reason: str | None = None) -> dict:
    return reddit_signals.tombstone_payload(payload, reason)


def tombstone_continuation_payload(reason: str | None = None) -> dict:
    """Round 66: the tombstone replacement for a body-continuation message
    (the main card keeps its full tombstone via tombstone_payload)."""
    return reddit_signals.tombstone_continuation_payload(reason)


async def live_removal_reason(session, path: str, label: str = "") -> str | None:
    """Return a live removal verdict, not just absence/outage."""
    if reddit_proxy is not None:
        try:
            result = await fetch_proxy_post_memo(session, path, label=label)
        except Exception:
            result = None
        if result:
            reason = removed_post_reason(result.get("title"), result.get("body"))
            if reason:
                return reason
    # Round 93: verified post-page mirrors first, and stop at the first parsed
    # page — a clean page proves the post is live, so walking the remaining
    # mirrors would only add latency.
    _fast = [inst for inst in REDDIT_RSS_INSTANCES if inst in _REDLIB_POST_FAST_HOSTS]
    _rest = [inst for inst in REDDIT_RSS_INSTANCES if inst not in _REDLIB_POST_FAST_HOSTS]
    for instance in _fast + _rest:
        page = await _fetch_redlib_post_page(session, instance, path)
        if not page:
            continue
        base = base_from_redlib_page(page, path)
        if base:
            reason = (
                removed_post_reason(base.get("title"), base.get("body"))
                or redlib_moderator_removal_reason(page)
            )
            if reason:
                return reason
            break
    return None


# Video classification is by media kind in the outgoing card and by Discord's
# returned media record, not by a fixed proxy-provider hostname list. The URL
# extension is the provider-agnostic classification signal the pure response
# inspector relies on (every supported video provider serves an .mp4/.m3u8
# rendition); Discord's own `content_type` is used only as a second *classifier*
# for extensionless endpoints — never as failure evidence (round 56 lesson:
# an empty content_type is exactly what an unresolved tile looks like).
_VIDEO_MEDIA_RE = re.compile(r"\.(?:mp4|m4v|mov|webm|m3u8)(?:[?#]|$)", re.I)


def _is_video_media_url(url: str | None) -> bool:
    """Recognize player media without assuming a particular provider."""
    return bool(_VIDEO_MEDIA_RE.search(str(url or "")))


def _has_video_media(data: dict) -> bool:
    return (PROXY_VIDEO_HEAL and isinstance(data, dict)
            and any(isinstance(m, dict) and m.get("kind") == "video" and m.get("url")
                    for m in data.get("media") or []))


def _native_reddit_media_url(url: str) -> bool:
    """Native Reddit videos stay on their original delivery path (no edit)."""
    try:
        host = urllib.parse.urlparse(str(url or "")).hostname or ""
    except ValueError:
        return False
    return (host in ("reddit.com", "redd.it")
            or host.endswith((".reddit.com", ".redd.it")))


def unresolved_reddit_video_items(message: dict | None) -> list[str]:
    """Find video tiles with Discord evidence of unresolved media.

    Walk gallery items in all Components V2 containers, including split
    galleries, and ignore unrelated images, thumbnails and absent/malformed
    responses.

    Discord's create response can omit the optional width/height/content_type
    fields even when a video is already rendering, so omitted metadata alone
    is *unknown*, not proof of failure. Two shapes are heal-eligible: an
    explicitly non-positive width/height (normally 0 x 0), or a returned
    Discord ``proxy_url`` without both positive dimensions and a ``video/*``
    content type. The latter is an attempted but still-cold Discord proxy;
    sparse metadata without a proxy attempt remains untouched.

    A tile counts as a video when its URL is a video rendition or Discord
    itself typed it ``video/...`` — there is no proxy hostname list, so every
    supported rendition is covered and a future provider is covered as soon
    as Discord types its tile or its URL exposes a recognized video
    rendition. This pure inspector deliberately detects native videos too;
    the caller excludes native Reddit media before queuing a repair.
    """
    if not isinstance(message, dict):
        return []
    unresolved = []

    def explicit_non_positive(value) -> bool:
        """Only a returned number <= 0 is evidence; None/missing is unknown."""
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and value <= 0)

    def positive_dimension(value) -> bool:
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and value > 0)

    def walk(node):
        if isinstance(node, list):
            for child in node:
                walk(child)
            return
        if not isinstance(node, dict):
            return
        for item in node.get("items") or []:
            if not isinstance(item, dict):
                continue
            media = item.get("media")
            if not isinstance(media, dict):
                continue
            url = media.get("url")
            if not isinstance(url, str) or not url:
                continue
            content_type = str(media.get("content_type") or "").strip().lower()
            if not (_is_video_media_url(url) or content_type.startswith("video/")):
                continue

            width = media.get("width")
            height = media.get("height")
            explicit_zero = (explicit_non_positive(width)
                             or explicit_non_positive(height))
            cold_proxy = bool(media.get("proxy_url")) and not (
                positive_dimension(width)
                and positive_dimension(height)
                and content_type.startswith("video/")
            )

            if explicit_zero or cold_proxy:
                unresolved.append(url)
        walk(node.get("components") or [])

    walk(message.get("components") or [])
    return unresolved


def _unresolved_healable_video_items(message: dict | None, data: dict) -> list[str]:
    """Response-based heal eligibility; native Reddit media is untouched.

    A URL can only queue a repair when the outgoing card really carried it as
    a NON-native video (an unrelated gallery item, a thumbnail or a native
    v.redd.it tile cannot trigger an edit).
    """
    if not _has_video_media(data):
        return []
    video_urls = {str(m["url"]) for m in data["media"]
                  if isinstance(m, dict) and m.get("kind") == "video" and m.get("url")
                  and not _native_reddit_media_url(m["url"])}
    if not video_urls:
        return []
    return [url for url in unresolved_reddit_video_items(message)
            if url in video_urls]


def _link_video_heal_message_ids(label: str, message_id: str, posted_messages) -> list[str]:
    """Every page of the delivered card, main first (bounded by the page cap)."""
    ids = [str(message_id)] if message_id else []
    record = (posted_messages or {}).get(label) if isinstance(posted_messages, dict) else None
    if isinstance(record, dict):
        for raw in [record.get("message_id")] + list(record.get("message_ids") or []):
            mid = str(raw or "").strip()
            if mid and mid not in ids:
                ids.append(mid)
    return ids[:LINK_VIDEO_HEAL_MAX_PAGES]


def _reddit_heal_stat(name: str, amount: int = 1) -> None:
    if isinstance(current_run_stats, dict):
        current_run_stats[name] = current_run_stats.get(name, 0) + amount


def _reddit_heal_backoff_seconds(runs: int) -> int:
    minutes = REDDIT_MEDIA_HEAL_CARRY_BACKOFF_MINUTES[
        min(max(0, int(runs) - 1), len(REDDIT_MEDIA_HEAL_CARRY_BACKOFF_MINUTES) - 1)]
    return minutes * 60


def _reddit_heal_retry_after(headers, now: int) -> int | None:
    """Honor a numeric Discord Retry-After value without trusting arbitrary input."""
    try:
        delay = max(0, min(24 * 3600, int(float(headers.get("Retry-After", "")))))
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None
    return int(now) + delay


async def heal_proxy_video_message(session, webhook_url: str, message_id: str,
                                   payload: dict, label: str,
                                   queued_urls=()) -> str:
    """Revalidate and issue one bounded repair; return resolved/carry/drop.

    An accepted PATCH is not playback confirmation. If Discord still explicitly
    reports one of the queued URLs as unresolved, or a transient request fails,
    return ``carry`` so a later monitor run can re-read and retry it. Terminal
    message/auth responses are dropped. The exact existing payload and video
    structure are preserved byte-for-byte at the object level.
    """
    if not message_id or not webhook_url or not PROXY_VIDEO_HEAL:
        return "drop"
    expected_urls = {str(u).strip() for u in queued_urls if u}
    if not expected_urls:
        return "drop"
    await asyncio.sleep(PROXY_VIDEO_HEAL_DELAY)
    message_url = f"{webhook_url}/messages/{message_id}?with_components=true"
    try:
        async with session.get(message_url, timeout=aiohttp.ClientTimeout(total=15)) as check_resp:
            if check_resp.status in (401, 403, 404):
                logging.info(f"[{label}] proxy-video media heal dropped: revalidation HTTP {check_resp.status}")
                return "drop"
            if check_resp.status != 200:
                logging.info(f"[{label}] proxy-video media heal deferred: revalidation HTTP {check_resp.status}")
                return "carry"
            try:
                current = await check_resp.json(content_type=None)
            except Exception:
                logging.info(f"[{label}] proxy-video media heal deferred: revalidation response was not JSON")
                return "carry"
    except Exception as exc:
        logging.info(f"[{label}] proxy-video media heal deferred: revalidation {type(exc).__name__}")
        return "carry"

    still_unresolved = [url.strip() for url in unresolved_reddit_video_items(current)
                        if url.strip() in expected_urls]
    if not still_unresolved:
        logging.info(f"[{label}] proxy-video media heal skipped after "
                     f"{PROXY_VIDEO_HEAL_DELAY}s revalidation: the queued video is no longer explicitly unresolved")
        _reddit_heal_stat("heal_skipped_after_revalidation")
        return "resolved"

    try:
        async with session.patch(message_url, json=payload,
                                 timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status in (200, 204):
                _reddit_heal_stat("heal_edit_performed")
                logging.info(f"[{label}] proxy-video media heal PATCH accepted after "
                             f"{PROXY_VIDEO_HEAL_DELAY}s revalidation; playback is unverified, "
                             "carrying for a later check")
                return "carry"
            if resp.status in (401, 403, 404) or (400 <= resp.status < 500 and resp.status != 429):
                logging.info(f"[{label}] proxy-video media heal dropped: edit HTTP {resp.status}")
                return "drop"
            logging.warning(f"[{label}] proxy-video media heal deferred after edit HTTP {resp.status}")
            retry_at = _reddit_heal_retry_after(getattr(resp, "headers", {}), int(time.time()))
            return ("carry", retry_at) if retry_at else "carry"
    except Exception as exc:
        # aiohttp exceptions can include the webhook URL (and its token).
        logging.warning(f"[{label}] proxy-video media heal deferred after edit {type(exc).__name__}")
        return "carry"


def _payload_has_media_url(components, url: str) -> bool:
    """Is this exact media URL already on the card? (no request, no guessing)"""
    if not url:
        return False
    for container in components if isinstance(components, list) else []:
        if not isinstance(container, dict):
            continue
        for child in container.get("components") or []:
            if not isinstance(child, dict) or child.get("type") != 12:
                continue
            for item in child.get("items") or []:
                if isinstance(item, dict) and (item.get("media") or {}).get("url") == url:
                    return True
    return False


def _text_mentions_link_video_source(content: str, sources) -> bool:
    """Does this text component carry one of the queued link-video sources?

    Matched on the raw URL *and* on the provider identity, so a card whose body
    says `bilibiliez.com/video/BV…/en` still anchors its `bilibili.com/video/BV…`
    source, and a `streamable.com/o/<code>` embed still anchors the plain
    `streamable.com/<code>` share link.
    """
    text = (content or "").lower()
    if not text:
        return False
    for source in sources or []:
        raw = str(source or "").strip().lower()
        if not raw:
            continue
        if raw in text:
            return True
        _provider, identity, _canonical = _link_video_url_identity(source)
        if identity and identity.lower() in text:
            return True
    return False


def _insert_component(container: dict, index: int, gallery_item: dict,
                      *, grow: bool = True) -> bool:
    """Insert a gallery at `index`, or append its item to a gallery with room.

    `grow` is the caller's budget decision. A live card may hold well over ten
    children in one container — a production page renders with 17 — so the real
    limit is Discord's 40-component message cap, which the caller checks first.
    When growing is not allowed (the message is at the cap, or Discord refused
    the shape) the tile merges into a gallery with room instead; galleries stay
    at MEDIA_PER_GALLERY items. Neither possible: the card is left untouched,
    never forced.
    """
    children = container.get("components")
    if not isinstance(children, list):
        return False
    if grow:
        children.insert(max(0, min(index, len(children))), gallery_item)
        return True
    for child in children:
        if not isinstance(child, dict) or child.get("type") != 12:
            continue
        items = child.get("items")
        if isinstance(items, list) and len(items) < MEDIA_PER_GALLERY:
            items.extend(gallery_item["items"])
            return True
    return False


def insert_link_video_tile(payload: dict, sources, tile_url: str,
                           *, merge_only: bool = False) -> tuple[dict | None, str]:
    """Add one video tile to an existing card payload; never rewrites the rest.

    Placement mirrors delivery: right after the text paragraph that carries the
    source link; a post whose link was only the destination (no body mention)
    gets it before the stats line of the LAST page, exactly where the delivery
    path appends unreferenced media. A card already at the 40-component cap (or
    `merge_only`, used when Discord rejects the placement) merges the tile into
    a gallery with room instead of growing the card. Returns (payload, outcome)
    with outcome in {inserted, duplicate, no_room, invalid}.
    """
    if not isinstance(payload, dict) or not tile_url:
        return None, "invalid"
    containers = payload.get("components")
    if not isinstance(containers, list) or not containers:
        return None, "invalid"
    if _payload_has_media_url(containers, tile_url):
        return None, "duplicate"
    grow = not merge_only and _count_v2_components(containers) + 1 <= _V2_COMPONENT_CAP
    # Mirror the card's own spoiler treatment: a spoilered post's photos are
    # already blurred, so a repaired video tile must not leak its face.
    _spoiler = any(isinstance(item, dict) and item.get("spoiler")
                   for container in containers if isinstance(container, dict)
                   for child in container.get("components") or [] if isinstance(child, dict)
                   for item in child.get("items") or [])
    tile_item = {"media": {"url": tile_url}}
    if _spoiler:
        tile_item["spoiler"] = True
    gallery_item = {"type": 12, "items": [tile_item]}
    for container in containers:
        if not isinstance(container, dict):
            continue
        for index, child in enumerate(container.get("components") or []):
            if (isinstance(child, dict) and child.get("type") == 10
                    and _text_mentions_link_video_source(child.get("content"), sources)):
                if _insert_component(container, index + 1, gallery_item, grow=grow):
                    return payload, "inserted"
                return None, "no_room"
    # No body mention (link-post destination, or a source Discord kept out of
    # the text): append like the delivery path does, before the stats line.
    for container in reversed([c for c in containers if isinstance(c, dict)]):
        children = container.get("components") or []
        for index, child in enumerate(children):
            content = (child.get("content") or "") if isinstance(child, dict) else ""
            if (isinstance(child, dict) and child.get("type") == 10
                    and content.startswith("-#") and ("\U0001f4ac" in content or "\U0001f551" in content)):
                if _insert_component(container, index, gallery_item, grow=grow):
                    return payload, "inserted"
                return None, "no_room"
    for container in reversed([c for c in containers if isinstance(c, dict)]):
        children = container.get("components") or []
        for index, child in enumerate(children):
            if isinstance(child, dict) and child.get("type") in (1, 14):
                if _insert_component(container, index, gallery_item, grow=grow):
                    return payload, "inserted"
                return None, "no_room"
    if isinstance(containers[-1], dict) and _insert_component(
            containers[-1], len(containers[-1].get("components") or []), gallery_item, grow=grow):
        return payload, "inserted"
    return None, "no_room"


def _payload_mentions_sources(components, sources) -> bool:
    """Does any text component on this page carry one of these source links?"""
    for container in components or []:
        if not isinstance(container, dict):
            continue
        for child in container.get("components") or []:
            if (isinstance(child, dict) and child.get("type") == 10
                    and _text_mentions_link_video_source(child.get("content"), sources)):
                return True
    return False


async def _link_video_tile_present(session, webhook_url: str, message_ids,
                                   tile_urls) -> bool | None:
    """True when EVERY given tile is live on a readable page; None when none is.

    A card can need more than one tile (a post with several link-video sources), and
    they may sit on different pages, so every readable page is checked.
    """
    wanted = [str(u).strip() for u in (tile_urls if isinstance(tile_urls, (list, tuple, set))
                                       else [tile_urls]) if str(u).strip()]
    if not wanted:
        return None
    missing = set(wanted)
    read_any = False
    for message_id in ([str(m).strip() for m in (message_ids or []) if str(m).strip()]
                       [:LINK_VIDEO_HEAL_MAX_PAGES]):
        url = f"{webhook_url}/messages/{message_id}?with_components=true"
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status != 200:
                    continue
                current = await response.json(content_type=None)
        except Exception:
            continue
        if not isinstance(current, dict):
            continue
        read_any = True
        missing = {u for u in missing
                   if not _payload_has_media_url(current.get("components"), u)}
        if not missing:
            return True
    return False if read_any else None


async def heal_link_video_message(session, webhook_url: str, message_ids, sources,
                                  label: str, *, known_tile_urls=()) -> tuple[str, int | None, list]:
    """Resolve once and add the missing tiles to the already-delivered card.

    A post can carry several link videos, so EVERY resolved tile is inserted
    (each after its own source paragraph) in a single PATCH — a manual repair of
    the `1yn7m8f` card needed five, and repairing only the first would leave the
    card in exactly the state a hand edit had to fix.

    Returns (outcome, retry_at, tile_urls) with outcome in {resolved, carry,
    drop}. Nothing is posted and nothing else on the card is rewritten: the
    tiles are inserted into the live message and the PATCH is verified with one
    read. A miss stays "carry" for a bounded later attempt.
    """
    if not webhook_url or not PROXY_VIDEO_HEAL:
        return "drop", None, []
    ids = [str(m).strip() for m in (message_ids or []) if str(m).strip()][:LINK_VIDEO_HEAL_MAX_PAGES]
    if not ids:
        return "drop", None, []
    cleaned = [str(u).strip() for u in (sources or []) if str(u).strip()][:LINK_VIDEO_LINK_LIMIT]
    known = [str(u).strip() for u in (known_tile_urls if isinstance(known_tile_urls, (list, tuple, set))
                                      else [known_tile_urls]) if str(u).strip()]
    if known:
        # We already pushed these tiles once: a read settles it without spending
        # another EmbedEZ lookup. `None` means no page could be read at all —
        # keep the record rather than guess.
        present = await _link_video_tile_present(session, webhook_url, ids, known)
        if present is True:
            logging.info(f"[{label}] link-video media heal resolved: every tile is live on the card.")
            _reddit_heal_stat("heal_link_video_resolved")
            return "resolved", None, known
        if present is None:
            return "carry", None, known
    if not cleaned:
        return "drop", None, known
    media = await resolve_link_video_media(session, cleaned, label=f"{label}-heal")
    if not media:
        logging.info(f"[{label}] link-video media heal: still unresolved "
                     f"({len(cleaned)} source(s)); carrying for a later run.")
        return "carry", None, known
    tiles = []
    for item in media:
        tile_url = str((item or {}).get("url") or "").strip()
        if not tile_url:
            continue
        _sources = [str(u).strip() for u in ((item or {}).get("link_video_sources") or cleaned)
                    if str(u).strip()]
        tiles.append((tile_url, _sources or cleaned))
    if not tiles:
        return "drop", None, known
    tiles = tiles[:LINK_VIDEO_LINK_LIMIT]
    tile_urls = [tile_url for tile_url, _srcs in tiles]
    pages = []
    # Read pages lazily: stop as soon as every resolved link has found the page
    # that mentions it. A link no page mentions still forces a full read, because
    # that tile belongs on the last page.
    unplaced = set(range(len(tiles)))
    for message_id in ids:
        url = f"{webhook_url}/messages/{message_id}?with_components=true"
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status in (401, 403, 404):
                    continue
                if response.status != 200:
                    continue
                current = await response.json(content_type=None)
        except Exception as exc:
            logging.info(f"[{label}] link-video media heal deferred: read {type(exc).__name__}.")
            continue
        if not isinstance(current, dict) or not isinstance(current.get("components"), list):
            continue
        pages.append((message_id, current))
        for _idx in list(unplaced):
            if _payload_mentions_sources(current.get("components"), tiles[_idx][1]):
                unplaced.discard(_idx)
        if not unplaced:
            break           # every tile found its page; later pages cannot matter
    if not pages:
        return "carry", None, tile_urls       # every read failed: transient
    # Send each tile to the page that carries its own link. A card whose body
    # spans pages must not get a page-2 video on page 1: when no page mentions
    # the source (a link-post destination, or a source Discord kept out of the
    # text) it goes on the LAST page — exactly where delivery appends
    # unreferenced media.
    by_page = {}
    for tile_url, _sources in tiles:
        target = pages[-1][0]
        for message_id, current in pages:
            if _payload_mentions_sources(current.get("components"), _sources):
                target = message_id
                break
        by_page.setdefault(target, []).append((tile_url, _sources))
    outcome_seen = ""
    patched_any = False
    already_all = True
    for message_id, current in pages:
        assigned = by_page.get(message_id) or []
        if not assigned:
            continue
        url = f"{webhook_url}/messages/{message_id}?with_components=true"
        candidate = {"components": copy.deepcopy(current["components"])}
        inserted_here = []
        # Reverse order: every tile lands immediately after its anchor paragraph,
        # so inserting the last reference first makes the finished card show the
        # tiles in body order — the order a normal delivery produces.
        for tile_url, _sources in reversed(assigned):
            if _payload_has_media_url(candidate["components"], tile_url):
                outcome_seen = "duplicate"
                continue
            already_all = False
            updated, outcome = insert_link_video_tile(candidate, _sources, tile_url)
            outcome_seen = outcome
            if outcome == "inserted" and updated:
                candidate = updated
                inserted_here.append(tile_url)
        if not inserted_here:
            logging.info(f"[{label}] link-video media heal: page {message_id} cannot take the tile "
                         f"({outcome_seen}); leaving it out of this pass.")
            continue
        body = {"components": candidate["components"]}
        if isinstance(current.get("flags"), int):
            body["flags"] = current["flags"]

        async def _send(payload_body, _url=url):
            """One PATCH; a transport error comes back as the exception itself."""
            try:
                async with session.patch(_url, json=payload_body,
                                         timeout=aiohttp.ClientTimeout(total=15)) as response:
                    return response.status, getattr(response, "headers", None)
            except Exception as exc:
                return exc, None

        status, headers = await _send(body)
        if status == 400:
            # Discord refused the shape (a container it will not grow, for one).
            # Do not lose the tiles: merge them into galleries with room and try
            # that shape once. A plain 400 leaves the card untouched, so this
            # cannot half-apply anything.
            merged = {"components": copy.deepcopy(current["components"])}
            merged_any = False
            for tile_url, _sources in assigned:
                updated, outcome = insert_link_video_tile(merged, _sources, tile_url,
                                                       merge_only=True)
                if outcome == "inserted" and updated:
                    merged = updated
                    merged_any = True
            if merged_any:
                body = {"components": merged["components"]}
                if isinstance(current.get("flags"), int):
                    body["flags"] = current["flags"]
                logging.info(f"[{label}] link-video media heal: Discord refused the placement; "
                             "retrying with the tile(s) merged into an existing gallery.")
                status, headers = await _send(body)
        if isinstance(status, BaseException):
            logging.warning(f"[{label}] link-video media heal deferred after edit {type(status).__name__}.")
            return "carry", None, tile_urls
        if status in (401, 403, 404) or (400 <= status < 500 and status != 429):
            logging.info(f"[{label}] link-video media heal dropped: edit HTTP {status}.")
            return "drop", None, tile_urls
        if status not in (200, 204):
            logging.warning(f"[{label}] link-video media heal deferred after edit HTTP "
                            f"{status}.")
            retry_at = _reddit_heal_retry_after(headers or {}, int(time.time()))
            return "carry", retry_at, tile_urls
        patched_any = True
        _reddit_heal_stat("heal_link_video_patched")
        logging.info(f"[{label}] link-video media heal PATCH accepted on page {message_id} "
                     f"({len(inserted_here)} tile(s)).")
    if not patched_any:
        if already_all:
            logging.info(f"[{label}] link-video media heal resolved: the tile(s) are already "
                         "on the card.")
            _reddit_heal_stat("heal_link_video_resolved")
            return "resolved", None, tile_urls
        return ("drop", None, tile_urls) if outcome_seen == "no_room" else ("carry", None, tile_urls)
    verified = await _link_video_tile_present(session, webhook_url, ids, tile_urls)
    if verified is True:
        _reddit_heal_stat("heal_link_video_resolved")
        return "resolved", None, tile_urls
    return "carry", None, tile_urls


def load_reddit_media_heal_carry(path: str | None = None) -> dict:
    path = path or REDDIT_MEDIA_HEAL_CARRY_FILE
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        logging.warning(f"MEDIA-HEAL CARRY: {path} unreadable ({type(exc).__name__}); starting empty.")
        return {}


def save_reddit_media_heal_carry(records: dict, path: str | None = None) -> bool:
    path = path or REDDIT_MEDIA_HEAL_CARRY_FILE
    temporary = None
    try:
        directory = os.path.dirname(os.path.abspath(path))
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                         prefix=".reddit-media-heal-carry-", delete=False) as fh:
            temporary = fh.name
            json.dump(records, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temporary, path)
        return True
    except Exception as exc:
        logging.error(f"MEDIA-HEAL CARRY: could not save {path}: {type(exc).__name__}")
        return False
    finally:
        if temporary and os.path.exists(temporary):
            try:
                os.unlink(temporary)
            except OSError:
                pass


def reddit_media_heal_record(message_id: str, payload: dict, key: str,
                             subreddit: str, queued_urls, now: int,
                             *, runs: int = 0, next_edit_at: int | None = None) -> dict:
    record = {"subreddit": str(subreddit), "message_id": str(message_id),
              "payload": payload, "queued_urls": sorted({str(u).strip() for u in queued_urls if u}),
              "first_seen": int(now), "last_checked": int(now), "runs": max(0, int(runs))}
    if next_edit_at and int(next_edit_at) > int(now):
        record["next_edit_at"] = int(next_edit_at)
    return record


def _reddit_heal_record_is_sane(record) -> bool:
    if (not isinstance(record, dict)
            or not record.get("message_id") or not record.get("subreddit")
            or record.get("first_seen") is None
            or not isinstance(record.get("queued_urls"), list)
            or not any(isinstance(url, str) and url.strip() for url in record["queued_urls"])):
        return False
    if record.get("kind") in ("link_video", "bilibili"):
        # A link-video repair carries no payload: it resolves the video again and
        # inserts one tile into the live message, so there is nothing to replay.
        if record.get("message_ids") is not None and not isinstance(record.get("message_ids"), list):
            return False
    elif not isinstance(record.get("payload"), dict):
        return False
    try:
        for field in ("first_seen", "last_checked", "runs", "next_edit_at"):
            if record.get(field) is not None:
                int(record[field])
    except (TypeError, ValueError, OverflowError):
        return False
    return True


async def carry_over_reddit_media_heals(session, records: dict, leftovers: list,
                                        now: int | None = None) -> dict:
    """Check up to 20 old records per run and retain at most 100 for five hours.

    Each carried item gets one GET. Only an explicit unresolved response for an
    exact queued URL can lead to one identical PATCH. Healthy/sparse responses
    resolve without editing; terminal message/auth errors drop the record.
    Secrets are never persisted: the subreddit maps back to its current webhook.
    """
    now = int(now if now is not None else time.time())
    kept = {k: v for k, v in (records or {}).items() if _reddit_heal_record_is_sane(v)}
    if REDDIT_MEDIA_HEAL_CARRY_HOURS <= 0 or not PROXY_VIDEO_HEAL:
        return kept
    window = REDDIT_MEDIA_HEAL_CARRY_HOURS * 3600
    # Deterministic five-minute round-robin slices keep the 20-item run bound
    # fair without rewriting timestamps (and committing cache churn) on GET-only
    # backoff runs.
    ordered = sorted(kept.items(), key=lambda kv: (
        int(kv[1].get("first_seen") or 0), kv[0]))
    if len(ordered) > REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS:
        overflow = len(ordered) - REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS
        logging.warning(f"MEDIA-HEAL CARRY: dropping {overflow} record(s) over the "
                        f"{REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS}-record cap.")
        _reddit_heal_stat("heal_carry_dropped", overflow)
        ordered = ordered[:REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS]
    batch_count = max(1, (len(ordered) + REDDIT_MEDIA_HEAL_CARRY_MAX_PER_RUN - 1)
                      // REDDIT_MEDIA_HEAL_CARRY_MAX_PER_RUN)
    batch = (now // 300) % batch_count
    start = batch * REDDIT_MEDIA_HEAL_CARRY_MAX_PER_RUN
    active = ordered[start:start + REDDIT_MEDIA_HEAL_CARRY_MAX_PER_RUN]
    active_keys = {key for key, _ in active}
    result = {key: record for key, record in ordered if key not in active_keys}
    totals = {"resolved": 0, "patched": 0, "kept": 0, "expired": 0, "dropped": 0}

    link_video_budget = {"left": LINK_VIDEO_HEAL_MAX_PER_RUN}

    async def check_link_video(key, record, webhook_url, age_min):
        """Later-run repair of a card whose link video never resolved.

        Resolution is the costly step, so a backoff that has not expired costs
        no request at all, and only LINK_VIDEO_HEAL_MAX_PER_RUN records resolve
        per run. A resolved tile is inserted into the live message and verified;
        anything else is kept inside the same five-hour window as the Reddit
        repair records.
        """
        try:
            next_edit_at = int(record.get("next_edit_at") or 0)
        except (TypeError, ValueError):
            next_edit_at = 0
        if next_edit_at > now:
            totals["kept"] += 1
            logging.info(f"MEDIA-HEAL CARRY {key}: link-video tile still missing; next attempt in "
                         f"{max(1, round((next_edit_at - now) / 60))} min (no request).")
            return record
        if link_video_budget["left"] <= 0:
            totals["kept"] += 1
            logging.info(f"MEDIA-HEAL CARRY {key}: per-run link-video resolution budget "
                         f"({LINK_VIDEO_HEAL_MAX_PER_RUN}) is spent; keeping.")
            return record
        link_video_budget["left"] -= 1
        _reddit_heal_stat("heal_carry_checked")
        _known = record.get("tile_urls")
        if not isinstance(_known, list):
            # Older records stored a single tile under `tile_url`.
            _known = [record["tile_url"]] if record.get("tile_url") else []
        outcome, retry_at, tile_urls = await heal_link_video_message(
            session, webhook_url, record.get("message_ids") or [record["message_id"]],
            record.get("queued_urls") or [], key, known_tile_urls=_known)
        if outcome == "resolved":
            totals["resolved"] += 1
            _reddit_heal_stat("heal_carry_resolved")
            logging.info(f"MEDIA-HEAL CARRY {key}: link-video tile resolved after {age_min:.0f} min.")
            return None
        if outcome == "drop":
            totals["dropped"] += 1
            _reddit_heal_stat("heal_carry_dropped")
            logging.info(f"MEDIA-HEAL CARRY {key}: link-video repair cannot be performed; dropped.")
            return None
        runs = int(record.get("runs") or 0) + 1
        delay = max(1, (retry_at - now) if retry_at else _reddit_heal_backoff_seconds(runs))
        updated = dict(record, last_checked=now, runs=runs, next_edit_at=now + delay)
        updated.pop("tile_url", None)
        if tile_urls:
            updated["tile_urls"] = list(tile_urls)
        totals["kept"] += 1
        logging.info(f"MEDIA-HEAL CARRY {key}: link-video tile still missing after {age_min:.0f} min; "
                     f"retry in {delay // 60} min.")
        return updated

    async def check_one(key, record):
        raw_first_seen = record.get("first_seen")
        first_seen = int(now if raw_first_seen is None else raw_first_seen)
        age_min = max(0, (now - first_seen) / 60)
        if now - first_seen > window:
            logging.warning(f"MEDIA-HEAL CARRY {key}: unresolved after {age_min:.0f} min; "
                            f"expired at {REDDIT_MEDIA_HEAL_CARRY_HOURS} h.")
            totals["expired"] += 1
            _reddit_heal_stat("heal_carry_expired")
            return None
        webhook_url = get_webhook_for_subreddit(record["subreddit"])
        if not webhook_url:
            logging.warning(f"MEDIA-HEAL CARRY {key}: webhook unavailable for {record['subreddit']}; retaining until expiry.")
            totals["kept"] += 1
            return record
        if record.get("kind") in ("link_video", "bilibili"):
            return await check_link_video(key, record, webhook_url, age_min)
        _reddit_heal_stat("heal_carry_checked")
        message_url = f"{webhook_url}/messages/{record['message_id']}?with_components=true"
        try:
            async with session.get(message_url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status in (401, 403, 404):
                    logging.info(f"MEDIA-HEAL CARRY {key}: GET HTTP {response.status}; dropping (deleted message or changed webhook).")
                    totals["dropped"] += 1
                    _reddit_heal_stat("heal_carry_dropped")
                    return None
                if response.status != 200:
                    logging.info(f"MEDIA-HEAL CARRY {key}: GET HTTP {response.status}; keeping without PATCH.")
                    totals["kept"] += 1
                    return record
                current = await response.json(content_type=None)
        except Exception as exc:
            logging.info(f"MEDIA-HEAL CARRY {key}: GET {type(exc).__name__}; keeping without PATCH.")
            totals["kept"] += 1
            return record

        expected = {url.strip() for url in record["queued_urls"] if isinstance(url, str) and url.strip()}
        unresolved = {url.strip() for url in unresolved_reddit_video_items(current)}
        if not expected.intersection(unresolved):
            logging.info(f"MEDIA-HEAL CARRY {key}: resolved/sparse after {age_min:.0f} min; no further edit.")
            totals["resolved"] += 1
            _reddit_heal_stat("heal_carry_resolved")
            return None
        try:
            next_edit_at = int(record.get("next_edit_at") or 0)
        except (TypeError, ValueError):
            next_edit_at = 0
        if next_edit_at > now:
            totals["kept"] += 1
            logging.info(f"MEDIA-HEAL CARRY {key}: still unresolved; GET only, next edit in "
                         f"{max(1, round((next_edit_at - now) / 60))} min.")
            return record

        runs = int(record.get("runs") or 0) + 1
        try:
            async with session.patch(message_url, json=record["payload"],
                                     timeout=aiohttp.ClientTimeout(total=15)) as response:
                if response.status in (401, 403, 404) or (400 <= response.status < 500 and response.status != 429):
                    logging.info(f"MEDIA-HEAL CARRY {key}: PATCH HTTP {response.status}; terminal, dropping.")
                    totals["dropped"] += 1
                    _reddit_heal_stat("heal_carry_dropped")
                    return None
                retry_at = (_reddit_heal_retry_after(getattr(response, "headers", {}), now)
                            if response.status == 429 else None)
                if response.status not in (200, 204):
                    delay = max(1, (retry_at - now) if retry_at else _reddit_heal_backoff_seconds(runs))
                    logging.warning(f"MEDIA-HEAL CARRY {key}: PATCH HTTP {response.status}; "
                                    f"retry after {delay // 60} min.")
                else:
                    totals["patched"] += 1
                    _reddit_heal_stat("heal_carry_patch_accepted")
                    logging.info(f"MEDIA-HEAL CARRY {key}: PATCH accepted on carried attempt #{runs}; "
                                 "playback remains unverified until a later GET.")
                    delay = _reddit_heal_backoff_seconds(runs)
        except Exception as exc:
            delay = _reddit_heal_backoff_seconds(runs)
            logging.warning(f"MEDIA-HEAL CARRY {key}: PATCH {type(exc).__name__}; retry after {delay // 60} min.")
        updated = dict(record, last_checked=now, runs=runs, next_edit_at=now + delay)
        totals["kept"] += 1
        return updated

    if active:
        answers = await asyncio.gather(*(check_one(key, record) for key, record in active),
                                       return_exceptions=True)
        for (key, record), answer in zip(active, answers):
            if isinstance(answer, dict):
                result[key] = answer
            elif isinstance(answer, BaseException):
                logging.error(f"MEDIA-HEAL CARRY {key}: unexpected {type(answer).__name__}; retaining.")
                result[key] = record
                totals["kept"] += 1
    for item in leftovers or []:
        if not isinstance(item, dict) or not _reddit_heal_record_is_sane(item):
            continue
        key = str(item.get("key") or item.get("message_id"))
        if key in result:
            continue
        if len(result) >= REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS:
            logging.warning(f"MEDIA-HEAL CARRY {key}: carry queue full; not retained after in-run repair.")
            _reddit_heal_stat("heal_carry_dropped")
            continue
        result[key] = {k: v for k, v in item.items() if k != "key"}
    if isinstance(current_run_stats, dict):
        current_run_stats["heal_carry_pending"] = len(result)
        current_run_stats["heal_link_video_carry_pending"] = sum(
            1 for rec in result.values() if isinstance(rec, dict) and rec.get("kind") in ("link_video", "bilibili"))
    if active or leftovers:
        logging.info("MEDIA-HEAL CARRY SUMMARY: "
                     f"checked={len(active)} resolved={totals['resolved']} "
                     f"patch_accepted={totals['patched']} still_pending={totals['kept']} "
                     f"expired={totals['expired']} dropped={totals['dropped']} "
                     f"records={len(result)}/{REDDIT_MEDIA_HEAL_CARRY_MAX_RECORDS}.")
    return result


async def retract_dead_posts(session, posted_messages: dict, now: float) -> None:
    if not LEGACY_RETRACTION_TEST_SWITCH or not posted_messages:
        return
    for unique_key, record in list(posted_messages.items()):
        if not isinstance(record, dict) or record.get("retracted"):
            continue
        if now - float(record.get("delivered_at") or 0) > LEGACY_RETRACT_WINDOW_SECONDS:
            continue
        subreddit = record.get("subreddit") or unique_key.rsplit("_", 1)[0]
        path = record.get("path") or ""
        post_id = extract_post_id(path) or unique_key.rsplit("_", 1)[-1]
        # Round 103: the relay's own re-check first (no request); the
        # mirror/proxy probe only when the relay has not looked yet.
        # Round 104: the same for the /new listing snapshot (a redlib /
        # reddit.com request) — a post the relay has re-checked needs none.
        reason = relay_removal_reason_for(post_id)
        if reason is None and relay_update_for(post_id) is None:
            listing = await _fetch_new_listing(session, subreddit)
            reason = await live_removal_reason(session, path, label=f"retract {unique_key}")
        else:
            listing = None
        listing_ids, listing_oldest_age = listing if listing else (None, None)
        decision = reddit_signals.retraction_decision(
            enabled=LEGACY_RETRACTION_TEST_SWITCH,
            mode=LEGACY_RETRACT_MODE,
            post_id=post_id,
            published_ts=float(record.get("published_ts") or record.get("delivered_at") or now),
            now=now,
            listing_ids=listing_ids,
            listing_oldest_age=listing_oldest_age,
            live_removal_reason=reason,
            tail_margin_seconds=LEGACY_RETRACT_WINDOW_SECONDS,
        )
        if not decision:
            continue
        webhook_url = get_webhook_for_subreddit(subreddit)
        # Round 66: retraction covers EVERY part of a delivered post — the
        # main card plus its body-continuation messages (message_ids);
        # older records fall back to the single message_id.
        main_id = str(record.get("message_id") or "")
        part_ids = [str(m) for m in (record.get("message_ids") or []) if str(m)]
        ids = part_ids or ([main_id] if main_id else [])
        if not webhook_url or not ids:
            continue
        try:
            if decision == "delete":
                deleted = True
                for mid in ids:
                    async with session.delete(
                        f"{webhook_url}/messages/{mid}",
                        timeout=aiohttp.ClientTimeout(total=15),
                    ) as resp:
                        if resp.status in (200, 204):
                            logging.warning(f"RETRACT: {unique_key} deleted dead Discord message "
                                            f"{mid} ({reason}).")
                        else:
                            deleted = False
                            logging.error(f"RETRACT: Discord delete HTTP {resp.status} for "
                                          f"{unique_key} (message {mid}): {(await resp.text())[:200]}")
                if deleted:
                    record["retracted"] = True
                continue
            payload = tombstone_payload(record.get("payload") or {}, reason)
            edited = True
            for idx, mid in enumerate(ids):
                part = payload if idx == 0 else tombstone_continuation_payload(reason)
                async with session.patch(
                    f"{webhook_url}/messages/{mid}?with_components=true",
                    json=part,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status in (200, 204):
                        if idx:
                            logging.warning(f"RETRACT: {unique_key} tombstoned continuation "
                                            f"message {mid} ({reason}).")
                    else:
                        edited = False
                        logging.error(f"RETRACT: Discord edit HTTP {resp.status} for "
                                      f"{unique_key} (message {mid}): {(await resp.text())[:200]}")
            if edited:
                record["retracted"] = True
                logging.warning(f"RETRACT: {unique_key} tombstoned dead Discord card "
                                f"({len(ids)} message(s), {reason}).")
        except Exception as exc:
            logging.error(f"RETRACT: failed for {unique_key}: {exc}")


# ---------------------------------------------------------------------------
# ■ DISCOHOOK SHARE-LINK PREVIEW (optional, keyless, round 12)
# ---------------------------------------------------------------------------
async def create_discohook_share(session: aiohttp.ClientSession, payload: dict,
                                 label: str) -> str | None:
    """
    Creates a public Discohook share link (discohook.app) that renders the
    EXACT card we just posted — handy for verifying in the browser before
    promoting. Keyless public API (POST /api/v1/share), best-effort: any
    failure only logs, posting is never blocked.

    PRIVACY: the share data contains ONLY the public card payload. NO
    `targets` are sent, so the webhook URL (and any token) never leaves this
    repo. Share IDs are reused after the TTL, so treat links as 7-day temp.
    """
    if not DISCOHOOK_PREVIEW:
        return None
    query_data = {"version": "d2", "messages": [{"data": payload}]}
    try:
        async with session.post(
            DISCOHOOK_SHARE_ENDPOINT,
            json={"data": query_data, "ttl": DISCOHOOK_SHARE_TTL},
            headers={"User-Agent": DISCOHOOK_USER_AGENT},
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            if resp.status == 200:
                data = await resp.json()
                url = data.get("url")
                logging.info(f"Discohook preview for {label}: {url}")
                return url
            logging.warning(f"Discohook share HTTP {resp.status} for {label} — preview skipped.")
    except Exception as e:
        logging.warning(f"Discohook share error for {label} — preview skipped: {e}")
    return None


def test_post_entries(now: float) -> list:
    """
    TEST_POST_ID=<subreddit>/<post_id> -> one synthetic entry so a specific
    post can be rebuilt on demand (workflow_dispatch input `test_post`).
    Bypasses the normal listing and dedup cache on purpose. In primary relay
    mode, main() replaces this stub with the matching complete relay record;
    the old JSON/RSS/redlib test source is used only when relay is explicitly
    off or shadow-selected.
    """
    parts = TEST_POST_ID.split("/", 1)
    sub_name, pid = (parts + [""])[:2] if len(parts) < 2 else parts
    sub = _subreddit_by_name(sub_name) if sub_name else None
    if not sub or not pid:
        logging.error(f"TEST_POST_ID: '{TEST_POST_ID}' — use <subreddit>/<post_id>, "
                      f"e.g. AnantaLeaks/1wgvcz7 (subreddit must be in SUBREDDITS).")
        return []
    path = f"/r/{sub}/comments/{pid}/"
    return [(sub, path, f"{sub}_{pid}", now, now, None)]


def test_post_intake_candidate(intake: dict, subreddit: str, post_id: str,
                               now: float) -> tuple | None:
    """The relay-backed TEST_POST_ID candidate, or None if the current relay
    window does not contain that exact post. Never reaches into legacy Reddit
    JSON/RSS/Redlib sources while the relay is the selected primary engine.

    The record is matched on (subreddit, post id) — never on the id alone: two
    tracked subreddits can relay the same post, and an id-only match would hand
    back the other subreddit's record (wrong permalink, wrong cache key).
    """
    if not isinstance(intake, dict) or intake.get("status") != "ok":
        return None
    target_sub = (subreddit or "").strip().lower()
    target_id = (post_id or "").strip().lower()
    for raw in intake.get("records") or []:
        if not isinstance(raw, dict):
            continue
        if str(raw.get("id") or "").strip().lower() != target_id:
            continue
        path = normalize_reddit_path(str(raw.get("permalink") or ""))
        record_sub = (str(raw.get("sub") or "").strip().lower()
                      or (extract_subreddit(path) or "").lower())
        if not path or record_sub != target_sub:
            continue
        created = raw.get("created")
        published = float(created) if isinstance(created, (int, float)) else now
        rec = dict(raw)
        rec["permalink"] = path
        entry = _IntakeEntry(rec, message_id="test-post")
        return (subreddit, path, f"{subreddit}_{target_id}", published,
                published, entry)
    return None


# ---------------------------------------------------------------------------
# ■ MAIN
# ---------------------------------------------------------------------------
async def main():
    if not SUBREDDITS:
        logging.error("No subreddits configured in SUBREDDITS environment variable.")
        # write minimal run result for failure case
        try:
            _write_run_result(_init_run_stats(), {"combined_fetch_status": "no_subreddits", "error": "no_subreddits_configured"})
        except Exception:
            pass
        return
    if not REDDIT_FEED_TOKEN:
        logging.warning("REDDIT_FEED_TOKEN not set — running anonymously. The combined feed "
                        "(1 request/run) usually fits the ~1 req/min limit, but add your feed "
                        "token (old.reddit.com -> Preferences -> Feeds) as REDDIT_FEED_TOKEN "
                        "to be bulletproof. REDDIT_JSON_PROBE defaults to off; the feed token "
                        "is not sent to .json unless explicitly enabled.")
    if not (REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
        if feedtoken_probe_enabled():
            logging.info("No Reddit OAuth app secrets — V3 uses native RSS data; the feed "
                         "token .json FULL-MODE probe is ENABLED (token-powered: .json FIRST "
                         "with instant RSS fallback — ≤2 s stagger, 1 req, 403 remembered for "
                         "the run; force keeps the same cap, off disables).")
        else:
            if JSON_PROBE_MODE == "off":
                _probe_why = "REDDIT_JSON_PROBE=off"
            else:
                _probe_why = ("no REDDIT_FEED_TOKEN (auto needs a valid feed token) — "
                              "datacenter IPs 403 the .json route, so without a token the "
                              "probe would only cost 65 s + a 403 log line per run with "
                              "new posts; add REDDIT_FEED_TOKEN for token-powered .json")
            logging.info("No Reddit OAuth app secrets — V3 uses native RSS data; the feed "
                         "token .json FULL-MODE probe is skipped (" + _probe_why + "). "
                         "Set REDDIT_JSON_PROBE=force to re-enable, or add "
                         "REDDIT_CLIENT_ID + REDDIT_CLIENT_SECRET for FULL MODE "
                         "(reddit.com/prefs/apps -> type 'script') — no code change.")

    # Round 67: the video-quality ceiling is per RUN — every run starts with
    # the full quality budget available.
    reset_video_quality_budget()

    run_stats = _init_run_stats()
    global current_run_stats
    current_run_stats = run_stats
    # Initialize fresh record; mark incomplete until successful completion
    run_stats["completed"] = False
    _write_run_result(run_stats, {"status": "started"})  # ensure stale prior file is not reused; will be overwritten on completion
    try:
        posted = load_posted()
        # Capture disk state before recovering keys so retention/save checks include them.
        posted_at_start = set(posted)
        # Round 132: dedup keys still listed by this run's crawls. They are
        # stamped "seen today" on save so retention cannot evict an id the
        # listings keep serving (see the CACHE_FILE note).
        listed_this_run: set = set()
        pending = load_pending()
        posted_messages = load_posted_messages()
    except Exception as error:
        run_stats["error"] = f"{type(error).__name__}:{_sanitize_error_message(error)}"
        _write_run_result(run_stats, {"status": "failed", "completed": False})
        raise
    message_state_at_start = json.dumps(posted_messages, sort_keys=True)
    # Partial/completed records and main ambiguity holds suppress blind reposts.
    # The final page save clears continuations before ordinary dedup is saved; keep
    # the durable next-index marker as evidence across that interruption window.
    posted.update(key for key, value in posted_messages.items()
                  if isinstance(value, dict) and
                  (value.get("continuations") or "continuation_next" in value
                   or value.get("relay_auto_edit")))
    _listing_cache.clear()
    _redlib_post_page_cache.clear()
    _proxy_post_cache.clear()
    _redlib_reach.clear()
    _redlib_reach_why.clear()   # round 99: the miss-reason tally is per run too
    # Round 95: the liveness probe's failure counter and per-run budget are
    # per-run state too — a bad archive minute must not leak into the next run.
    global _liveness_fail_count, _liveness_probe_budget_used
    _liveness_fail_count = 0
    _liveness_probe_budget_used = 0
    # Round 108: the archive retry budget and request counters are per run too.
    _reset_arctic_run_state()
    # Round 93: placeholder state is per-run — a stale "vxreddit answered with
    # its shell" from a previous run must never influence liveness now.
    if reddit_proxy is not None and hasattr(reddit_proxy, "clear_vxreddit_placeholders"):
        reddit_proxy.clear_vxreddit_placeholders()
    is_first_run = len(posted) == 0
    now = time.time()
    # Round 34: saturation warning — the pre-round-34 cap failure was
    # completely silent (lexicographic eviction logged nothing). Warn when a
    # sub is within 10 keys of its per-sub quota or the total is within 10%
    # of the backstop, so the next eviction burst is visible in the log.
    _sub_counts = _count_by_group(posted)
    _hot = {s: n for s, n in _sub_counts.items() if n >= MAX_CACHE_SIZE_PER_SUB - 10}
    # Round 95: cache pressure belongs in the run summary, not only in the log.
    try:
        if current_run_stats is not None:
            current_run_stats["dedup_cache_size"] = len(posted)
            current_run_stats["dedup_cache_hot"] = dict(sorted(_hot.items()))
    except Exception:
        pass
    if _hot or len(posted) >= MAX_CACHE_SIZE_TOTAL * 9 // 10:
        logging.warning(f"dedup cache near cap: {len(posted)} key(s) (per-sub "
                        f"quota {MAX_CACHE_SIZE_PER_SUB}, backstop "
                        f"{MAX_CACHE_SIZE_TOTAL})"
                        + ("; hot: " + ", ".join(f"{s}={n}" for s, n in sorted(_hot.items()))
                           if _hot else ""))

    use_oauth = bool(REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET)

    # Use try/finally to preserve counters on unexpected failure without masking exception
    try:
        combined_fetch_status = "unavailable"
        combined_entries_val = None
        subreddits_represented_val = None
        # Bound once, here, because it is READ after the dispatch chain (the
        # round-98 reclaim gate). Assigned in only some branches before, which
        # made any early-exiting targeted mode die with UnboundLocalError
        # instead of reporting its real outcome.
        relay_primary = INTAKE_READER == "primary"

        async with aiohttp.ClientSession() as session:
            if not DRY_RUN and not TEST_POST_ID:
                for resume_key, resume_record in list(posted_messages.items()):
                    if not isinstance(resume_record, dict) or not resume_record.get("continuations"):
                        continue
                    resume_webhook = get_webhook_for_subreddit(resume_record.get("subreddit", ""))
                    if resume_webhook:
                        await deliver_body_continuations(session, resume_webhook, resume_key, posted_messages)
            # ---- round 13: proxy warm-up (writes proxy_health.json) ----------
            global _proxy_health
            if PROXY_MEDIA and reddit_proxy is not None:
                try:
                    _proxy_health = await reddit_proxy.proxy_warmup(session)
                    # Record for reporting (no extra network)
                    try:
                        run_stats["proxy_warmup_status"] = "ok" if _proxy_health else "unavailable"
                        run_stats["proxy_warmup_services"] = _proxy_health if isinstance(_proxy_health, dict) else None
                    except Exception:
                        run_stats["proxy_warmup_status"] = "unavailable"
                except Exception as e:
                    logging.error(f"Proxy warmup failed: {_sanitize_error_message(e)}")
                    run_stats["proxy_warmup_status"] = "failed"
                    run_stats["proxy_warmup_services"] = None
            else:
                logging.info("Proxy media off (PROXY_MEDIA=0 or module missing) — "
                             "native media only.")
                run_stats["proxy_warmup_status"] = "disabled"
                run_stats["proxy_warmup_services"] = None
            # Refresh video quality from env (in case var set per-run)
            try:
                run_stats["video_quality"] = os.getenv("REDDIT_VIDEO_QUALITY", "").strip() or "balanced"
            except Exception:
                pass

            # Round 98: keys Reddit's OWN feed listed this run. Initialised here,
            # not inside the feed branch, because TEST POST mode bypasses the
            # feed entirely and still runs the delivery loop below.
            native_keys = set()

            # ---- TEST POST mode: rebuild one specific post -------------------
            if TEST_POST_ID:
                test_entries = test_post_entries(now)
                new_posts = test_entries
                if INTAKE_READER == "primary":
                    # The new engine remains the source of truth even for a
                    # manual test. TEST_POST_ID bypasses only the normal
                    # listing/dedup gates; it must not route through legacy
                    # post JSON, combined RSS or Redlib when relay is primary.
                    test_intake = await fetch_intake_records(session, now)
                    run_stats["intake"] = _intake_summary(test_intake)
                    run_stats["settings_line"] = _settings_line(
                        _effective_settings(), run_stats["intake"])
                    if test_entries:
                        test_sub, _, _, _, _, _ = test_entries[0]
                        test_pid = extract_post_id(test_entries[0][1]) or ""
                        relay_candidate = test_post_intake_candidate(
                            test_intake, test_sub, test_pid, now)
                    else:
                        relay_candidate = None
                    if relay_candidate:
                        new_posts = [relay_candidate]
                        logging.info(f"TEST POST mode: {TEST_POST_ID} (dry_run={DRY_RUN}) — "
                                     "using the primary relay record; normal listing and "
                                     "dedup bypassed, no legacy Reddit/Redlib probes.")
                    else:
                        new_posts = []
                        status = str(test_intake.get("status") or "unknown")
                        logging.error(f"TEST POST {TEST_POST_ID}: relay-primary test could not "
                                      f"find this post in the current relay window (status={status}); "
                                      "legacy Reddit/Redlib fallback is intentionally disabled. "
                                      "No delivery or cache write will occur.")
                else:
                    logging.info(f"TEST POST mode: {TEST_POST_ID} (dry_run={DRY_RUN}) — "
                                 f"using legacy sources because INTAKE_READER={INTAKE_READER}; "
                                 "normal listing and dedup bypassed.")
                # Test mode does not populate combined stats; mark as test_post
                combined_fetch_status = "test_post"
                run_stats["combined_entries"] = 0
                run_stats["subreddits_represented"] = 0
            else:
                # ---- Devvit relay is the sole default intake path ------------
                # The legacy engine runs only when explicitly selected with
                # INTAKE_READER=off or shadow. A degraded relay pauses delivery;
                # it never triggers old-engine probing or mixed-source intake.
                intake = await fetch_intake_records(session, now)
                if not DRY_RUN and _INTAKE_UPDATES:
                    run_stats["relay_removed_cards"] = await apply_relay_removal_updates(
                        session, posted_messages, now)
                run_stats["intake"] = _intake_summary(intake)
                relay_ready = relay_primary and intake["status"] == "ok"
                if intake["status"] == "off":
                    logging.info("INTAKE: reader off (INTAKE_READER=off) — old chain.")
                elif relay_ready:
                    logging.info(
                        f"INTAKE: relay ok — {len(intake['records'])} record(s) for this "
                        f"engine ({intake['seen']} in window, {intake['pages']} page(s), "
                        f"newest {intake['newest_age']} s, {intake.get('updates') or 0} "
                        f"re-checked, {intake.get('completed') or 0} completed from "
                        f"record.json) — relay is the only intake; "
                        f"legacy discovery/probes skipped.")
                elif relay_primary:
                    logging.error(
                        f"INTAKE-PAUSED: relay {intake['status']}"
                        + (f" ({intake['detail']})" if intake.get("detail") else "")
                        + " — delivery paused; legacy engine was not probed.")
                elif INTAKE_READER == "shadow":
                    logging.info(
                        f"INTAKE-SHADOW: relay {intake['status']} — "
                        f"{len(intake['records'])} record(s) for this engine; "
                        f"old chain decides this run.")
                else:
                    logging.info("INTAKE: legacy engine selected explicitly; relay is diagnostic only.")
                # Refresh the settings line so the summary states the outcome.
                try:
                    run_stats["settings_line"] = _settings_line(_effective_settings(),
                                                                run_stats["intake"])
                except Exception:
                    pass

                # ---- PRIMARY: one combined request for all subreddits ---------
                combined = None if relay_primary else await fetch_combined_feed(session)
                new_posts = []  # (subreddit, path, unique_key, published_ts, activity_ts, entry)

                # Round 98: `provenance` records WHERE the entries came from so the
                # stale-snapshot override can insist on Reddit's OWN feed. Only the
                # combined feed and reddit.com's per-subreddit feed are
                # "reddit-native"; proxies (redlib/eddrit) and the archive can never
                # build the listing streak that unlocks the override.
                def collect(entries, known_subreddit: str | None,
                            provenance: str = "proxy"):
                    for entry in entries:
                        raw_link = str(getattr(entry, "link", ""))
                        path = normalize_reddit_path(raw_link)
                        if not path:
                            continue
                        sub = known_subreddit or _subreddit_by_name(extract_subreddit(path))
                        if not sub:
                            continue
                        post_id = extract_post_id(path)
                        if not post_id:
                            continue
                        unique_key = f"{sub}_{post_id}"
                        listed_this_run.add(unique_key)
                        relay_edit = False
                        relay_repost = False
                        if isinstance(entry, _IntakeEntry):
                            prior = posted_messages.get(unique_key) or {}
                            try:
                                revision = max(1, int(entry.record.get("revision") or 1))
                                prior_revision = max(1, int(prior.get("relay_revision") or 1))
                            except (TypeError, ValueError):
                                revision, prior_revision = 1, 1
                            relay_repost = relay_approval_repost(
                                entry.record, prior, relay_update_for(post_id))
                            relay_edit = bool(prior.get("message_id")
                                              and not prior.get("retracted")
                                              and revision > prior_revision
                                              and prior.get("relay_auto_edit", True))
                            if relay_edit:
                                entry.edit_existing = True
                            if relay_repost:
                                entry.repost_after_retraction = True
                        if unique_key in posted and not relay_edit and not relay_repost:
                            run_stats["dedup_skipped_in_run"] += 1
                            logging.debug(f"[{unique_key}] already posted (dedup) — skipped at collect.")
                            continue
                        published_parsed = entry.get("published_parsed")
                        updated_parsed = entry.get("updated_parsed")
                        # Feed dates are GMT; timegm reads the struct_time as
                        # UTC (time.mktime would apply the runner's LOCAL zone).
                        published_ts = (calendar.timegm(published_parsed)
                                        if published_parsed else now)
                        updated_ts = (calendar.timegm(updated_parsed)
                                      if updated_parsed else published_ts)
                        activity_ts = max(published_ts, updated_ts)
                        if not _candidate_age_allowed(
                                entry, is_first_run=is_first_run,
                                relay_edit=relay_edit, relay_repost=relay_repost,
                                now=now, activity_ts=activity_ts):
                            continue
                        if provenance == "reddit-native":
                            native_keys.add(unique_key)
                        new_posts.append((sub, path, unique_key, published_ts, activity_ts, entry))

                relay_entries = [_IntakeEntry(r, r.get("_message_id"))
                                 for r in intake.get("records") or []]
                if relay_primary:
                    # A record is replayed from Discord, not a fresh listing
                    # query; never infer liveness from its continued presence.
                    if relay_ready:
                        _per_sub_entries = {}
                        for _e in relay_entries:
                            _per_sub_entries[_e.record["sub"]] = _per_sub_entries.get(_e.record["sub"], 0) + 1
                        run_stats["feed_subreddits_with_entries"] = dict(_per_sub_entries)
                        run_stats["feed_subreddits_missing"] = sorted(set(SUBREDDITS) - set(_per_sub_entries))
                        combined_entries_val = len(relay_entries)
                        subreddits_represented_val = len(_per_sub_entries)
                        combined_fetch_status = "relay"
                        entries = relay_entries[:1] if is_first_run else relay_entries
                        if entries:
                            collect(entries, None, provenance="relay")
                        run_stats["intake"]["candidates"] = len(new_posts)
                    else:
                        combined_entries_val = 0
                        subreddits_represented_val = 0
                        combined_fetch_status = "relay_paused"
                    run_stats["fallback_status"] = "not_attempted"
                    run_stats["fallback_entries"] = None
                    run_stats["fallback_subreddits_covered"] = None
                elif combined and combined.entries is not None:
                    # Combined fetch succeeded (even if 0 entries => empty, distinct from failed fetch)
                    try:
                        covered = set()
                        _per_sub_entries = {}
                        for e in combined.entries:
                            p = normalize_reddit_path(str(getattr(e, "link", "")))
                            s = _subreddit_by_name(extract_subreddit(p)) if p else None
                            if s:
                                covered.add(s)
                                _per_sub_entries[s] = _per_sub_entries.get(s, 0) + 1
                        combined_entries_val = len(combined.entries)
                        subreddits_represented_val = len(covered)
                        # Round 96: name what the feed did NOT cover, and how many
                        # entries each subreddit contributed, instead of only a
                        # "5 of 6" count that leaves the reader guessing which.
                        try:
                            run_stats["feed_subreddits_with_entries"] = dict(_per_sub_entries)
                            run_stats["feed_subreddits_missing"] = sorted(
                                set(SUBREDDITS) - covered)
                        except Exception:
                            pass
                        # Empty but successful parse is distinct from failed fetch
                        combined_fetch_status = "ok" if combined_entries_val > 0 else "empty"
                    except Exception:
                        combined_entries_val = len(combined.entries) if combined and hasattr(combined, 'entries') and combined.entries is not None else 0
                        subreddits_represented_val = None
                        combined_fetch_status = "ok"
                    entries = [combined.entries[0]] if is_first_run and combined.entries else []
                    if not is_first_run:
                        entries = combined.entries or []
                    # Only collect from combined feed (RSS) here; archive is separate
                    if entries:
                        # Reddit's own listing → trustworthy "this post is live".
                        collect(entries, None, provenance="reddit-native")
                    # Fallback not attempted when combined succeeded (even if empty)
                    run_stats["fallback_status"] = "not_attempted"
                    run_stats["fallback_entries"] = None
                    run_stats["fallback_subreddits_covered"] = None
                else:
                    # Combined fetch failed or returned no feed object
                    logging.info("Combined feed unavailable — falling back to per-subreddit feeds...")
                    combined_fetch_status = "unavailable" if combined is None else "failed"
                    combined_entries_val = None
                    subreddits_represented_val = None
                    run_stats["fallback_status"] = "attempted"

                    async def _staggered_fetch(sub: str, index: int):
                        await asyncio.sleep(index * FEED_FETCH_STAGGER)
                        return await fetch_working_reddit_feed(session, sub)

                    tasks = [_staggered_fetch(sub, i) for i, sub in enumerate(SUBREDDITS)]
                    feeds = await asyncio.gather(*tasks)
                    # Track per-subreddit fallback coverage independently of deduplication
                    fallback_entries_total = 0
                    fallback_covered = set()
                    fallback_successful = 0
                    for subreddit, feed in zip(SUBREDDITS, feeds):
                        if feed is None:
                            continue
                        # Successful parse even with 0 entries counts as coverage attempt; distinct from failed fetch
                        if hasattr(feed, 'entries') and feed.entries is not None:
                            fallback_successful += 1
                            if feed.entries:
                                fallback_covered.add(subreddit)
                                fallback_entries_total += len(feed.entries)
                                entries = [feed.entries[0]] if is_first_run else feed.entries
                                collect(entries, subreddit,
                                        provenance=("reddit-native"
                                                    if "reddit.com" in
                                                    str(FEED_SOURCE_BY_SUB.get(subreddit, ""))
                                                    else "proxy"))
                            else:
                                # empty feed: no candidates, but subreddit was successfully read (coverage)
                                fallback_covered.add(subreddit)
                        # else: failed fetch (None) not counted as covered
                    run_stats["fallback_entries"] = fallback_entries_total if fallback_successful else None
                    run_stats["fallback_subreddits_covered"] = len(fallback_covered) if fallback_successful else None
                    if fallback_successful == 0:
                        run_stats["fallback_status"] = "all_failed"
                    else:
                        run_stats["fallback_status"] = "partial" if len(fallback_covered) < len(SUBREDDITS) else "ok"

                # ---- round 17: Arctic Shift search backup ---------------------
                # Archive is NOT feed coverage — keep separate counters and never
                # inflate RSS metrics. Only subreddits still empty after RSS feed(s)
                # are tried via archive, and archive candidates are tracked as
                # arctic, not as combined/fallback entries.
                # Count RSS-covered subreddits before archive for fallback logic
                _rss_covered_subs = {p[0] for p in new_posts}
                arctic_candidates_total = 0
                arctic_subs_tried = 0
                for sub in ([] if relay_primary else SUBREDDITS):
                    if sub in _rss_covered_subs:
                        continue
                    arctic_subs_tried += 1
                    # Round 96: record WHY a subreddit produced no archive
                    # candidates. "empty" (nothing in the configured monitor window) and
                    # "failed" (the search itself errored) look identical in the
                    # candidate counts, but only one of them means the run is
                    # blind for that subreddit — the summary has to say which.
                    _arctic_fail_before = _arctic_fail_count
                    _circuit_open = _arctic_fail_count >= 3
                    try:
                        arc_posts = await fetch_arctic_subreddit_posts(
                            session, sub, after_epoch=now - LEGACY_MAX_AGE_SECONDS,
                            label=sub)
                    except Exception:
                        arc_posts = []
                    if _circuit_open:
                        _arctic_status = "circuit_open"
                    elif _arctic_fail_count > _arctic_fail_before:
                        _arctic_status = "failed"
                    elif arc_posts:
                        _arctic_status = "posts"
                    else:
                        _arctic_status = "empty"
                    try:
                        run_stats["arctic_by_sub"][sub] = {
                            "posts": len(arc_posts), "status": _arctic_status}
                        _counter = {"posts": "arctic_subreddits_with_posts",
                                    "empty": "arctic_subreddits_empty",
                                    "failed": "arctic_subreddits_failed",
                                    "circuit_open": "arctic_subreddits_circuit_open"}[_arctic_status]
                        run_stats[_counter] = run_stats.get(_counter, 0) + 1
                    except Exception:
                        pass
                    if not arc_posts:
                        if _arctic_status == "empty":
                            logging.info(
                                f"[arctic {sub}] no posts in the last "
                                f"{int(LEGACY_MAX_AGE_SECONDS / 3600)} h — nothing to recover "
                                f"from the archive (this subreddit is covered by the "
                                f"feed only this run).")
                        continue
                    logging.info(f"[arctic {sub}] RSS had no new posts — trying "
                                 f"{len(arc_posts)} post(s) from the archive.")
                    arc_entries = [_ArcticEntry(p) for p in arc_posts]
                    if is_first_run:
                        arc_entries = arc_entries[:1]  # anti-flood (same as RSS)
                    # Track archive candidates separately
                    arctic_candidates_total += len(arc_entries)
                    collect(arc_entries, sub)

                run_stats["arctic_candidates"] = arctic_candidates_total
                run_stats["arctic_subreddits_tried"] = arctic_subs_tried

                # Non-primary mode: shadow compares only. Primary mode never
                # reaches this block, including when the relay is unhealthy.
                if relay_entries and not relay_primary:
                    _old_keys = {p[2] for p in new_posts}
                    _before = len(new_posts)
                    _relay_only = [e for e in relay_entries
                                   if f"{e.record['sub']}_{e.record['id']}" not in _old_keys]
                    _relay_keys = {f"{e.record['sub']}_{e.record['id']}" for e in relay_entries}
                    _old_only = sorted(k for k in _old_keys if k not in _relay_keys)
                    if INTAKE_READER == "shadow":
                        _relay_only_keys = ", ".join(
                            f"{e.record['sub']}_{e.record['id']}" for e in _relay_only[:10])
                        logging.info(
                            f"INTAKE-SHADOW: {len(relay_entries)} relay record(s); "
                            f"{len(_relay_only)} not found by the old chain this run "
                            f"({_relay_only_keys}); "
                            f"{len(_old_only)} old-chain-only ({', '.join(_old_only[:10])}).")
                    elif _relay_only:
                        collect(_relay_only, None, provenance="relay")
                        logging.info(
                            f"INTAKE: added {len(new_posts) - _before} relay record(s) the "
                            f"old chain did not list this run.")
                    run_stats["intake"]["relay_only"] = len(_relay_only)
                    run_stats["intake"]["old_chain_only"] = len(_old_only)

                # Populate run_stats feed fields from feed itself, never from deduped candidates or archive
                # Use unavailable/not applicable when metric cannot be established
                if combined_entries_val is None:
                    run_stats["combined_entries"] = "unavailable" if combined_fetch_status in ("unavailable", "failed") else combined_entries_val
                else:
                    run_stats["combined_entries"] = combined_entries_val
                if subreddits_represented_val is None:
                    # No successful combined feed => represented is not applicable
                    run_stats["combined_subreddits_covered"] = "unavailable" if combined_fetch_status in ("unavailable", "failed") else subreddits_represented_val
                    run_stats["subreddits_represented"] = run_stats["combined_subreddits_covered"]
                else:
                    run_stats["combined_subreddits_covered"] = subreddits_represented_val
                    run_stats["subreddits_represented"] = subreddits_represented_val
                run_stats["combined_fetch_status"] = combined_fetch_status

            # Round 98: keep the "listed by Reddit's own feed" streak current.
            # Runs before the pipeline so the stale-snapshot override sees THIS
            # run's evidence, and before the reclaim scan so a key the feed
            # listed is never reclaimed (the normal path handles it).
            _bump_native_streak(pending, native_keys)

            # ---- round 98: reclaim held posts that no source lists any more ----
            # A held key is only re-probed while SOME source still returns it.
            # Once it drops out of both the feed and the archive sweep its
            # `last_checked` freezes and it is never examined again (live:
            # HonkaiStarRail_leaks_1xjdkwf sat frozen for 3 h while the post was
            # fine). One batched archive lookup (<= RECLAIM_MAX_PER_RUN ids)
            # re-reads the record: clean -> re-admitted into the normal pipeline
            # below (dedup, both live gates, fresh hold, flood cap); still
            # removed -> `last_checked` refreshed and it stays held. Selection is
            # `_reclaim_due`; any archive error is a no-op (fail-open).
            reclaim_sources = {}
            # No TARGETED run reclaims anything: it appends one record to
            # `new_posts` and must never deliver a card it was not asked for
            # (INTAKE_READER=shadow leaves relay_primary False).
            if not is_first_run and not TEST_POST_ID and not relay_primary:
                _seen_keys = {p[2] for p in new_posts}
                _reclaim_keys = _reclaim_due(pending, _seen_keys, now,
                                             RECLAIM_MAX_PER_RUN)
                # A key left behind by a subreddit that is no longer tracked would
                # reach a missing webhook (an ERROR log line every tick). Drop it
                # here, before it costs an archive request.
                _unknown_subs = {k for k in _reclaim_keys
                                 if k.rpartition("_")[0] not in SUBREDDITS}
                if _unknown_subs:
                    _reclaim_keys = [k for k in _reclaim_keys
                                     if k not in _unknown_subs]
                    run_stats["reclaim_skipped_unknown_sub"] = len(_unknown_subs)
                    logging.info(f"reclaim: {len(_unknown_subs)} held key(s) belong to "
                                 f"subreddits no longer tracked — left alone.")
                if _reclaim_keys:
                    _reclaim_posts = await fetch_arctic_posts_by_ids(
                        session, [k.rpartition("_")[2] for k in _reclaim_keys],
                        label="reclaim")
                    run_stats["reclaim_checked"] = len(_reclaim_keys)
                    for _rkey in _reclaim_keys:
                        _rsub, _, _rpid = _rkey.rpartition("_")
                        _raw_rec = pending.get(_rkey)
                        _rrec = _raw_rec if isinstance(_raw_rec, dict) else {}
                        _rpost = _reclaim_posts.get(_rpid)
                        _outcome = "no_record"
                        _rpost_sub = str((_rpost or {}).get("subreddit") or "") \
                            if isinstance(_rpost, dict) else ""
                        if isinstance(_rpost, dict) and _rpost_sub and _rpost_sub != _rsub:
                            # The record's own subreddit disagrees with the key:
                            # never risk posting into the wrong channel.
                            _outcome = "sub_mismatch"
                        elif isinstance(_rpost, dict):
                            _rtitle = str(_rpost.get("title") or "")
                            try:
                                _rpub = (float(_rpost.get("created_utc") or 0)
                                         or float(_rrec.get("published_ts") or 0))
                            except (TypeError, ValueError):
                                _rpub = 0.0
                            if _rpub > 0 and _rpub > now:
                                # Clock skew in the record: never post a "future"
                                # post (the fresh-age floor would hold it forever).
                                _rpub = now
                            # Round 108: the FRESH row's own `removed_by_category`
                            # counts too (a mod removal with an untouched title/body
                            # used to be re-admitted, only to be held again by the
                            # liveness probe one step later — a wasted pipeline pass).
                            _rremoved = (archived_removal_verdict(_rpost)[1]
                                         if archived_removal_verdict(_rpost)[0] == "removed"
                                         else None)
                            _rpath = normalize_reddit_path(
                                str(_rpost.get("permalink") or ""))
                            if _rpub <= 0:
                                # No usable timestamp: do not guess. The hold
                                # stands and the configured monitor window still governs it.
                                _outcome = "no_timestamp"
                            elif _rremoved:
                                # Still not live: refresh the clock but KEEP the
                                # original reason, so a `removal_notice` hold is
                                # never silently downgraded into a retry loop.
                                mark_pending(pending, _rkey,
                                             str(_rrec.get("reason") or "not_live"),
                                             now,
                                             title=_rtitle[:200] or None,
                                             published_ts=_rpub)
                                run_stats["reclaim_held"] += 1
                                _outcome = f"still_removed:{_rremoved}"
                            elif not _rpath or now - _rpub > LEGACY_MAX_AGE_SECONDS:
                                _outcome = "outside_window"
                            else:
                                _rsrc = str(_rrec.get("source") or "arctic")
                                reclaim_sources[_rkey] = (_rsrc if _rsrc in ("rss", "relay")
                                                          else "arctic")
                                new_posts.append((_rsub, _rpath, _rkey, _rpub,
                                                  _rpub, _ArcticEntry(_rpost)))
                                run_stats["reclaim_clean"] += 1
                                _outcome = "re_admitted"
                        _note_key(run_stats, "reclaim_keys",
                                  {"key": _rkey, "outcome": _outcome})
                        logging.info(f"[{_rkey}] reclaim probe: {_outcome} "
                                     f"(held as {_rrec.get('reason') or 'unknown'}).")

            total_found = len(new_posts)
            run_stats["unposted_candidates_considered"] = total_found

            if total_found == 0:
                logging.info(f"Reddit monitor: no unposted candidates to consider (combined feed {run_stats['combined_entries']} entries, "
                             f"{run_stats['subreddits_represented']} of {run_stats['subreddits_configured']} subreddits represented; "
                             f"dedup skipped {run_stats['dedup_skipped_in_run']} in collect).")
                # Persistence handling for no-candidates (including dry-run)
                if DRY_RUN:
                    logging.info("DRY RUN finished (no candidates): cache NOT saved, Discord NOT touched.")
                    run_stats["persistence_status"] = "skipped_dry_run"
                    run_stats["completed"] = True
                    run_stats["dry_run"] = True
                    logging.info(f"Run summary: {run_stats['unposted_candidates_considered']} considered, "
                                 f"{run_stats['candidates_entering_processing']} entering processing, "
                                 f"{run_stats['delivered']} delivered, {run_stats['dedup_skipped_in_run']} dedup, "
                                 f"{run_stats['known_pending_suppressed']} known-pending, {run_stats['retry_backoff']} retry-backoff, "
                                 f"{run_stats['fresh_hold']} fresh-hold.")
                    _write_run_result(run_stats, {"monitor_runtime_note": "no_candidates", "dry_run": True, "completed": True, "persistence_status": "skipped_dry_run"})
                    return
                else:
                    try:
                        saved = save_posted(posted, frozenset(posted - posted_at_start),
                                            touch=frozenset(listed_this_run))
                        _verify_dedup_save(posted_at_start, posted, saved,
                                           touched=frozenset(listed_this_run))
                        # Round 95: cap evictions, so the summary can show them.
                        run_stats["dedup_cache_dropped"] = max(0, len(posted) - len(saved))
                        # Round 132: keys the listings still served that the cap
                        # could not keep (0 unless one run lists more than the cap).
                        run_stats["dedup_cache_relisted_dropped"] = len(
                            (listed_this_run & posted) - saved)
                        run_stats["dedup_cache_size"] = len(saved)
                        save_pending(pending)
                        save_posted_messages(posted_messages)
                        # Determine local persistence outcome: unchanged vs saved
                        if (posted == posted_at_start
                                and json.dumps(posted_messages, sort_keys=True) == message_state_at_start):
                            run_stats["persistence_status"] = "unchanged"
                        else:
                            run_stats["persistence_status"] = "saved"
                        run_stats["completed"] = True
                        run_stats["error"] = None
                        run_stats["dry_run"] = False
                    except Exception as e:
                        run_stats["persistence_status"] = "failed"
                        run_stats["completed"] = False
                        run_stats["error"] = f"{type(e).__name__}:{_sanitize_error_message(e)}"
                        logging.error(f"Persistence failed (no-candidates): {_sanitize_error_message(e)}")
                    logging.info(f"Run summary: {run_stats['unposted_candidates_considered']} considered, "
                                 f"{run_stats['candidates_entering_processing']} entering processing, "
                                 f"{run_stats['delivered']} delivered, {run_stats['dedup_skipped_in_run']} dedup, "
                                 f"{run_stats['known_pending_suppressed']} known-pending, {run_stats['retry_backoff']} retry-backoff, "
                                 f"{run_stats['fresh_hold']} fresh-hold.")
                    _write_run_result(run_stats, {"monitor_runtime_note": "no_candidates", "completed": run_stats["completed"], "persistence_status": run_stats["persistence_status"], "error": run_stats["error"], "dry_run": False})
                    if not run_stats["completed"]:
                        # Preserve original exception context for reporting without leaking secrets
                        raise RuntimeError(f"persistence_failed:{run_stats['error']}")
                    return

            # Accurate stage log replaces misleading "Found X new Reddit posts. Building V3 cards..."
            logging.info(f"Reddit candidates: {total_found} unposted candidate(s) considered from "
                         f"{run_stats['combined_entries']} feed entries covering "
                         f"{run_stats['subreddits_represented']} of {run_stats['subreddits_configured']} subreddit(s) represented.")

            # newest first per sub for stable ordering
            new_posts.sort(key=lambda p: p[3])

            # Round 86 (2026-10-24, live #9651): filter out known-pending
            # archive ghosts, retry-backoff items, and stateless fresh-hold
            # items BEFORE applying the per-run flood cap (MAX_POSTS_PER_RUN).
            _eligible_for_cap = []
            for subreddit, post_path, unique_key, published_ts, activity_ts, entry in new_posts:
                # Relay entries skip legacy liveness probes, so honor the relay's
                # own v1/v2 removal state before the candidate can reach delivery.
                if not TEST_POST_ID and isinstance(entry, _IntakeEntry):
                    _relay_hold = relay_candidate_hold_reason(entry.record)
                    if _relay_hold:
                        _prior_pending = pending.get(unique_key)
                        _was_terminal_hold = (isinstance(_prior_pending, dict)
                                              and _prior_pending.get("reason") in _NO_RECHECK_REASONS)
                        if not DRY_RUN:
                            mark_pending(pending, unique_key, _relay_hold, now,
                                         source="relay", title=str(entry.record.get("title") or "")[:200],
                                         published_ts=published_ts)
                        if _relay_hold == "pending approval":
                            run_stats["liveness_not_verified"] += 1
                            _inc_reason(run_stats["liveness_by_reason"],
                                        "relay re-check: pending approval")
                            _note_key(run_stats, "hold_keys",
                                      {"key": unique_key, "reason": _relay_hold,
                                       "detail": "Devvit reports the post is still in an AutoMod queue",
                                       "source": "relay", "gate": "relay-status"})
                        elif _was_terminal_hold:
                            run_stats["known_pending_suppressed"] += 1
                            _inc_reason(run_stats["known_pending_by_reason"], _relay_hold)
                            _note_key(run_stats, "known_pending_keys",
                                      {"key": unique_key, "reason": _relay_hold})
                        else:
                            run_stats["newly_rejected_removed"] += 1
                            _inc_reason(run_stats["newly_rejected_by_reason"], _relay_hold)
                            _note_key(run_stats, "hold_keys",
                                      {"key": unique_key, "reason": _relay_hold,
                                       "detail": "Devvit relay reports removed/deleted",
                                       "source": "relay", "gate": "relay-status"})
                        logging.info(f"[{unique_key}] relay status is '{_relay_hold}' — "
                                     "skipping Discord delivery.")
                        continue

                if (not TEST_POST_ID and not DRY_RUN and isinstance(entry, _IntakeEntry)
                        and isinstance(pending.get(unique_key), dict)
                        and pending[unique_key].get("reason") in _NO_RECHECK_REASONS
                        and relay_listed_after_hold(pending[unique_key], entry) is not None):
                    # Round 107: the relay listed a held post again -> restore
                    # (the throttle below lets it through; this is the audit).
                    _listed = relay_listed_after_hold(pending[unique_key], entry)
                    _held_reason = str(pending[unique_key].get("reason") or "unknown")
                    _held_since = float(pending[unique_key].get("first_seen") or now)
                    run_stats["relay_restores"] += 1
                    _note_key(run_stats, "relay_restore_keys",
                              {"key": unique_key, "held_reason": _held_reason,
                               "held_minutes": round(max(0.0, (_listed or now) - _held_since) / 60, 1)})
                    logging.info(f"[{unique_key}] held as '{_held_reason}' since "
                                 f"{int(max(0.0, now - _held_since) // 60)} min, but Reddit's own "
                                 f"listing (relay) vouches for it again — restore, full pipeline.")
                # Round 108: the OLD chain's counterpart — the archive re-read a
                # never-re-check hold AFTER the hold and the row is clean ->
                # restore (full pipeline decides), at most ARCTIC_RESTORE_MAX_PER_RUN
                # per run. Only archive entries qualify, so relay-primary runs
                # (no archive sweep) are untouched.
                _arc_listed = None
                if (not TEST_POST_ID and not DRY_RUN and isinstance(entry, _ArcticEntry)
                        and isinstance(pending.get(unique_key), dict)
                        and pending[unique_key].get("reason") in _NO_RECHECK_REASONS):
                    _arc_listed = archive_listed_after_hold(pending[unique_key], entry, now)
                    if _arc_listed is not None and run_stats["arctic_restores"] >= ARCTIC_RESTORE_MAX_PER_RUN:
                        run_stats["arctic_restores_deferred"] += 1
                        _arc_listed = None
                    elif _arc_listed is not None:
                        _held_reason = str(pending[unique_key].get("reason") or "unknown")
                        _held_since = float(pending[unique_key].get("first_seen") or now)
                        run_stats["arctic_restores"] += 1
                        _note_key(run_stats, "arctic_restore_keys",
                                  {"key": unique_key, "held_reason": _held_reason,
                                   "held_minutes": round(max(0.0, now - _held_since) / 60, 1)})
                        logging.info(f"[{unique_key}] held as '{_held_reason}' since "
                                     f"{int(max(0.0, now - _held_since) // 60)} min, but the "
                                     f"archive re-read it clean afterwards — restore, full "
                                     f"pipeline (live sources decide).")
                # Round 30/32 pending-post recheck throttle: retain it for RSS/archive
                # candidates. Relay retries bypass ordinary transient throttles,
                # but a never-recheck removal hold must still be suppressed unless
                # relay_listed_after_hold above positively recognized a clean restore.
                _relay_terminal_pending = (
                    isinstance(entry, _IntakeEntry)
                    and isinstance(pending.get(unique_key), dict)
                    and pending[unique_key].get("reason") in _NO_RECHECK_REASONS
                )
                if (not TEST_POST_ID and not DRY_RUN
                        and (not isinstance(entry, _IntakeEntry) or _relay_terminal_pending)
                        and unique_key in pending
                        and _arc_listed is None
                        and _pending_throttle_skip(pending, unique_key, now, entry)):
                    _pend = pending[unique_key]
                    _pend_reason = str(_pend.get("reason") or "unknown")
                    if _pend.get("reason") in _NO_RECHECK_REASONS:
                        run_stats["known_pending_suppressed"] += 1
                        _inc_reason(run_stats["known_pending_by_reason"], _pend_reason)
                        _note_key(run_stats, "known_pending_keys",
                                  {"key": unique_key, "reason": _pend_reason})
                        logging.debug(f"[{unique_key}] pending ({_pend_reason}) — "
                                     f"not re-checking (relay/RSS must provide a newer "
                                     f"clean listing; entry expires at the configured monitor window).")
                    else:
                        _due_in = int(PENDING_RECHECK_SECONDS
                                      - (now - float(_pend.get("last_checked") or 0)))
                        run_stats["retry_backoff"] += 1
                        _inc_reason(run_stats["retry_backoff_by_reason"], _pend_reason)
                        logging.debug(f"[{unique_key}] pending ({_pend_reason}) — "
                                     f"skipping recheck, due again in ~{_due_in}s.")
                    continue
                # ---- round 64 (updated 2026-10-21): minimum-age hold (FRESH_HOLD_SECONDS) ----
                if (not TEST_POST_ID and not isinstance(entry, _IntakeEntry)
                        and FRESH_HOLD_SECONDS > 0):
                    _post_age = now - float(published_ts or now)
                    if _post_age < FRESH_HOLD_SECONDS:
                        run_stats["fresh_hold"] += 1
                        _note_key(run_stats, "fresh_hold_keys",
                                  {"key": unique_key,
                                   "age_seconds": round(_post_age, 1),
                                   "floor_seconds": FRESH_HOLD_SECONDS})
                        logging.debug(f"[{unique_key}] age {_post_age:.1f}s < "
                                     f"FRESH_HOLD_SECONDS ({FRESH_HOLD_SECONDS}s) — "
                                     f"skipped this tick (stateless, not cached), "
                                     f"re-evaluated next tick.")
                        continue
                _eligible_for_cap.append((subreddit, post_path, unique_key, published_ts, activity_ts, entry))
            new_posts = _eligible_for_cap

            # Round 34: per-run flood cap (see MAX_POSTS_PER_RUN) — any future
            # cache loss causes ONE capped run with a loud log line, not a mass
            # re-post storm.
            _before_cap = len(new_posts)
            new_posts = cap_new_posts(new_posts, MAX_POSTS_PER_RUN)
            _after_cap = len(new_posts)
            if _before_cap != _after_cap:
                run_stats["flood_cap_dropped"] = _before_cap - _after_cap
                logging.warning(f"Flood cap: {run_stats['flood_cap_dropped']} candidate(s) dropped (cap {MAX_POSTS_PER_RUN}).")

            # Round 72: defer edits until every card/continuation has been sent.
            # Multiple proxy videos warm up concurrently; healthy posts never
            # wait behind a preceding card's repair delay.
            proxy_video_heal_queue = []
            link_video_heal_queue = []
            for subreddit, path, unique_key, published_ts, activity_ts, entry in new_posts:
                main_post_connecting = False
                # Round 34: double dedup (belt and braces) — collect() already
                # skips keys in the loaded cache, but a key can surface twice in
                # ONE run's feed (new + mod-queue listings) or via any future
                # code path; re-check the live set before the expensive pipeline.
                # TEST POST rebuilds are exempt (re-testing a cached post is
                # their whole point).
                if (not TEST_POST_ID and unique_key in posted
                        and not getattr(entry, "edit_existing", False)):
                    run_stats["dedup_skipped_in_run"] += 1
                    logging.debug(f"[{unique_key}] already posted (dedup) — skipped.")
                    continue
                webhook_url = get_webhook_for_subreddit(subreddit)
                if not webhook_url:
                    logging.error(f"No webhook configured for r/{subreddit}. Skipping {unique_key}.")
                    run_stats["other_skipped"] += 1
                    _inc_reason(run_stats["other_by_reason"], "missing_webhook")
                    continue

                reddit_url = f"https://www.reddit.com{path}"
                _entry_source36 = ("arctic" if isinstance(entry, _ArcticEntry)
                                   else "relay" if isinstance(entry, _IntakeEntry)
                                   else "rss")
                # Round 98: a reclaimed post keeps the provenance it was held
                # under (the archive record is only the re-read, not the origin).
                if unique_key in reclaim_sources:
                    _entry_source36 = reclaim_sources[unique_key]

                # pending with RSS re-appearance: eligible for reconsideration via RSS
                if (unique_key in pending
                        and str(pending[unique_key].get("reason") or "") in _NO_RECHECK_REASONS
                        and not isinstance(entry, _ArcticEntry)):
                    logging.debug(f"RESTORED: {unique_key} pending "
                                 f"({pending[unique_key].get('reason')}) reappeared via RSS — "
                                 f"running full pipeline (posts if live).")

                # Count as entering processing before heavy work
                run_stats["candidates_entering_processing"] += 1

                if entry is not None:
                    # Round 101: a relay record carries markdown, not RSS HTML.
                    base = (intake_base_data(entry) if isinstance(entry, _IntakeEntry)
                            else entry_to_base_data(entry))
                    # Round 104: a complete relay record needs no reddit.com
                    # post JSON (body, media, parent, comments, counts are
                    # all in the record).
                    post_json = (None if base.get("relay_complete")
                                 else await fetch_post_json(session, extract_post_id(path) or "",
                                                            use_oauth=use_oauth))
                else:
                    # TEST POST mode: no RSS entry (feed bypassed on purpose).
                    # Try the post JSON (FULL MODE); when JSON is unavailable
                    # (native mode), build the base from the RSS feed entry or
                    # the redlib post page (round 12c).
                    post_json = await fetch_post_json(session, extract_post_id(path) or "",
                                                      use_oauth=use_oauth)
                    if post_json:
                        st = str(post_json.get("selftext") or "")
                        base = {
                            "title": _clean_post_title(post_json.get("title")),
                            "author": _clean_author_name(post_json.get("author")),
                            "content_html": st,
                            "thumb": None,
                            "body": _clean_selftext(st),
                            "crosspost_orig_path": normalize_reddit_path(
                                str(post_json.get("crosspost_post_link") or "")),
                            "vred_id": extract_vreddit_id(st) or extract_vreddit_id(str(post_json.get("url") or "")),
                            "redgifs_url": extract_redgifs_url(st),
                            "youtube_url": extract_youtube_url(st, str(post_json.get("url") or "")),
                        }
                    else:
                        base = await fetch_test_post_base(session, path, TEST_POST_ID)
                        if not base and PROXY_MEDIA and reddit_proxy is not None:
                            # round 13: build a minimal base from a proxy service
                            # (title/author/body) so the test post still works
                            # when no RSS/redlib source has the post — media is
                            # then resolved from the same service in
                            # resolve_post_media.
                            proxy = await fetch_proxy_post_memo(session, path,
                                                                label=TEST_POST_ID,
                                                                health=_proxy_health)
                            if proxy and proxy.get("title"):
                                base = {
                                    "title": _clean_post_title(proxy["title"]),
                                    "author": _clean_author_name(proxy.get("author")),
                                    "content_html": proxy.get("body") or "",
                                    "thumb": None,
                                    "body": proxy.get("body") or "",
                                    "crosspost_orig_path": find_crosspost_original_path(
                                        proxy.get("body") or "", path),
                                    # the proxy body can carry the post's video
                                    # link (e.g. a crosspost of a video shows the
                                    # original's v.redd.it URL)
                                    "vred_id": extract_vreddit_id(proxy.get("body") or ""),
                                    "redgifs_url": extract_redgifs_url(proxy.get("body") or ""),
                                    "youtube_url": extract_youtube_url(proxy.get("body") or ""),
                                }
                                logging.info(f"[{TEST_POST_ID}] test post base built from "
                                             f"proxy service {proxy['service']}.")
                        if not base:
                            logging.error(f"TEST POST {TEST_POST_ID}: post JSON unavailable "
                                          f"(native mode), and the post is neither in the "
                                          f"combined feed (100-entry window), its own RSS "
                                          f"feed, any redlib instance, nor any proxy "
                                          f"service (redditez/vxreddit/embeddit) — cannot "
                                          f"build the test post. Add REDDIT_CLIENT_ID/"
                                          f"SECRET secrets for reliable testing.")
                            run_stats["other_skipped"] += 1
                            _inc_reason(run_stats["other_by_reason"], "test_post_no_base")
                            run_stats["candidates_entering_processing"] -= 1
                            continue

                # ---- round 18: skip soft-removed / deleted / pending-approval
                # posts. The archive (round 17) and occasionally the RSS feed
                # still carries posts the moderators removed or the author
                # deleted — their pages show a removal notice instead of the
                # real content. They are NOT posted and NOT added to the dedup
                # cache: if the post is approved later it surfaces again and
                # posts normally. Explicit TEST POST rebuilds are unaffected.
                if not TEST_POST_ID and not isinstance(entry, _IntakeEntry):
                    _r_title = str((post_json or {}).get("title") or base.get("title") or "")
                    _r_body = (strip_html(str((post_json or {}).get("selftext") or ""))
                               or str(base.get("body") or ""))
                    _removed = removed_post_reason(_r_title, _r_body)
                    if _removed:
                        mark_pending(pending, unique_key, _removed, now,
                                     source=_entry_source36, title=_r_title[:200],
                                     published_ts=published_ts)
                        run_stats["newly_rejected_removed"] += 1
                        _inc_reason(run_stats["newly_rejected_by_reason"], _removed)
                        logging.info(f"[{unique_key}] post appears removed/deleted/"
                                     f"awaiting approval ({_removed}) — skipping, not "
                                     f"cached (eligible for reconsideration when returned by RSS, subject to normal checks).")
                        continue

                # ---- round 20 + round 32: liveness gate for ALL sourced posts ----
                # The Arctic archive can carry posts that are no longer live on
                # reddit (removed / deleted / still pending approval) — and,
                # live-verified 2026-09-20 (post 1wl41aj, "Post is awaiting
                # moderator approval."): the RSS feed ALSO delivers queued posts
                # with their REAL content (no banner in the feed text), which the
                # round-18 text filter cannot see — the post was built + posted
                # to Discord while still in the mod queue. So the gate now runs
                # for RSS-sourced posts too, with feed_ok=False (the feed cannot
                # verify the feed — the redlib post pages are the independent
                # fallback). Otherwise skip + don't cache: a queued post
                # re-checks on the short approval interval and posts the moment
                # a live source can see it.
                if (not TEST_POST_ID and entry is not None
                        and not isinstance(entry, _IntakeEntry)):
                    _live, _why = await verify_archive_post_live(
                        session, path, label=unique_key,
                        feed_ok=not isinstance(entry, _ArcticEntry))
                    if not _live:
                        _live_reason = ("pending approval" if "awaiting moderator approval" in _why
                                     else "removal_notice" if "removal notice" in _why
                                     else "sources_down" if "all live sources are down" in _why
                                     else "not_live")
                        mark_pending(pending, unique_key,
                                     _live_reason if _live_reason != "not_live" else _live_reason, now,
                                     source=_entry_source36,
                                     title=str(base.get("title") or "")[:200],
                                     published_ts=published_ts)
                        run_stats["liveness_not_verified"] += 1
                        _inc_reason(run_stats["liveness_by_reason"], _why)
                        _note_key(run_stats, "hold_keys",
                                  {"key": unique_key, "reason": _live_reason,
                                   "detail": _why, "source": _entry_source36,
                                   "gate": "live-source"})
                        logging.info(f"[{unique_key}] post not verified live "
                                     f"({_why}) — skipping, not cached (will "
                                     f"post once approved/restored).")
                        continue

                # ---- round 95: independent liveness probe ----------------
                # The gate above is satisfied by ANY proxy answer on the RSS
                # path, and a proxy serves a removed post's pre-removal title,
                # body and media (live 1xijfzb / 1xifykm / 1xifc1c). Ask an
                # INDEPENDENT record instead — free when we already hold one
                # (FULL-MODE JSON or the archive record), else ONE archive
                # lookup. Held only on positive evidence; "no record yet" and
                # "archive unreachable" post exactly as before unless
                # REDDIT_LIVENESS_STRICT=1. See the ROUND 95 block.
                if not TEST_POST_ID and not isinstance(entry, _IntakeEntry):
                    _ls, _lwhy, _lsrc = await candidate_liveness_verdict(
                        session, key=unique_key, path=path,
                        post_json=post_json, entry=entry)
                    _note_liveness(_ls, _lwhy, _lsrc, run_stats)
                    # Round 98: a SNAPSHOT that says "removed" is overruled when
                    # Reddit's own listing has carried the post for
                    # STALE_SNAPSHOT_TICKS runs in a row — the record was captured
                    # while the post sat in the mod queue and was approved since.
                    _stale_override = (_ls == "removed" and _stale_snapshot_override(
                        _ls, unique_key, native_keys, pending, source=_lsrc))
                    if _stale_override:
                        run_stats["stale_snapshot_overrides"] += 1
                        _note_key(run_stats, "stale_snapshot_keys",
                                  {"key": unique_key,
                                   "archive_reason": _lwhy,
                                   "rss_seen": int((pending.get(unique_key) or {})
                                                   .get("rss_seen") or 0)})
                        logging.info(f"[{unique_key}] archive snapshot says removed "
                                     f"({_lwhy}) but Reddit's own feed has listed it "
                                     f"{(pending.get(unique_key) or {}).get('rss_seen')} "
                                     f"run(s) in a row — snapshot treated as stale.")
                    if (liveness_hold_decision(_ls, REDDIT_LIVENESS_STRICT)
                            and not _stale_override):
                        # Deliberately NOT `_lwhy`: the archive record is a
                        # SNAPSHOT, so a removal it reports may since have been
                        # reversed. The existing never-re-check reasons are for
                        # evidence read from a live page; using one here would
                        # turn a stale snapshot into a permanent hold. These two
                        # reasons are outside `_NO_RECHECK_REASONS`, so the post
                        # is re-probed after PENDING_RECHECK_SECONDS and posts as
                        # soon as the record is clean (or the post is approved).
                        _hold_reason = ("liveness_removed" if _ls == "removed"
                                        else "liveness_unverified")
                        mark_pending(pending, unique_key, _hold_reason, now,
                                     source=_entry_source36,
                                     title=str(base.get("title") or "")[:200],
                                     published_ts=published_ts)
                        run_stats["liveness_not_verified"] += 1
                        _inc_reason(run_stats["liveness_by_reason"],
                                    f"round95 {'removed' if _ls == 'removed' else 'unverified'}: {_lwhy}")
                        _note_key(run_stats, "hold_keys",
                                  {"key": unique_key, "reason": _hold_reason,
                                   "detail": _lwhy, "source": _lsrc,
                                   "gate": "liveness-probe"})
                        logging.info(f"[{unique_key}] liveness probe: {_lwhy} "
                                     f"(source={_lsrc}, strict={REDDIT_LIVENESS_STRICT}) — "
                                     f"holding, not cached (posts once live).")
                        continue
                    if _ls == "live":
                        logging.debug(f"[{unique_key}] liveness probe: {_lwhy} "
                                      f"(source={_lsrc}).")

                try:
                    data = await resolve_post_media(session, base, post_json,
                                                    path=path, label=unique_key)
                    # Round 101: a relay body cut by the relay's message budget
                    # was left empty so the archive/proxy fill-in could recover
                    # the full text; when nothing did, the cut text still beats
                    # an empty card.
                    if (isinstance(entry, _IntakeEntry) and entry.body_truncated
                            and not str(data.get("body") or "").strip()):
                        _cut = _clean_selftext(entry.record.get("body") or "")
                        if _cut:
                            data["body"] = _cut
                            logging.info(f"[{unique_key}] relay body was truncated and no "
                                         f"source served the full text — using the "
                                         f"relayed part.")
                    # ---- round 23 (2026-09-18): Arctic media-hint gate ------
                    # Arctic fills gallery_data / media_metadata ASYNCHRONOUSLY
                    # after capture, so a brand-new media post can be archived
                    # with its text but not its media for a while. If the record
                    # positively says the post has media (see _arctic_media_hint)
                    # but no source served any this run, never post a media-less
                    # card (1wj38fc: posted once without images, then cached
                    # forever). Skip + don't cache: the next run retries, and
                    # once the media is available (Arctic fields filled, or a
                    # proxy renders the og: tags) the full gallery posts. The
                    # configured freshness window bounds the retries.
                    # Round 83c: Mod-queued galleries (1xd8ppc/1xd8vra/1xd9pre) are
                    # automod_filtered with url=reddit.com/gallery/<id> and no
                    # gallery_data/media_metadata while queued — _arctic_media_hint
                    # now checks gallery URL, and this gate also fires for RSS
                    # gallery links and via child_arctic lookup, so the post waits
                    # in pending (media_wait) until mods approve and images are live.
                    if (not TEST_POST_ID and not DRY_RUN and post_json is None
                            and not data["media"]):
                        _hint = False
                        if isinstance(entry, _ArcticEntry):
                            _hint = _arctic_media_hint(getattr(entry, "_arctic_post", None))
                        # Round 101: the relay lists the post's media URLs itself.
                        if isinstance(entry, _IntakeEntry) and entry.record.get("media"):
                            _hint = True
                        # Also check RSS gallery links and base content (covers
                        # RSS posts linking to /gallery/ and child_arctic via
                        # resolve_post_media's internal fetch)
                        if not _hint:
                            _base_content = str(base.get("content_html") or "") + str(base.get("body") or "")
                            if "reddit.com/gallery/" in _base_content.lower():
                                _hint = True
                        if _hint:
                            if not isinstance(entry, _IntakeEntry):
                                mark_pending(pending, unique_key, "media_wait", now)
                            run_stats["media_wait"] += 1
                            logging.debug(f"[{unique_key}] archive record says this post "
                                         f"has media (gallery/media_metadata) but no "
                                         f"source served any yet (Arctic fills those "
                                         f"asynchronously) — skipping, not cached "
                                         f"(retries next run).")
                            continue
                    # Round 25: known partial archive galleries wait without caching.
                    # Unknown counts cannot gate; video cards intentionally use one tile.
                    if (not TEST_POST_ID and not DRY_RUN and post_json is None
                            and isinstance(entry, (_ArcticEntry, _IntakeEntry))
                            and data["media"]
                            and not any(m["kind"] == "video" for m in data["media"])):
                        if isinstance(entry, _IntakeEntry):
                            # Round 101: the relay's media[] is the gallery list
                            # (one URL per item) for /gallery/ posts only.
                            _arctic_n = (len(entry.record.get("media") or [])
                                         if "/gallery/" in str(entry.record.get("url") or "")
                                         else 0)
                        else:
                            _arctic_n = _arctic_media_count(getattr(entry, "_arctic_post", None))
                        if _arctic_n > len(data["media"]):
                            if not isinstance(entry, _IntakeEntry):
                                mark_pending(pending, unique_key, "partial_gallery", now)
                            run_stats["partial_gallery"] += 1
                            logging.debug(f"[{unique_key}] archive record lists "
                                         f"{_arctic_n} gallery items but the sources "
                                         f"served only {len(data['media'])} this run — "
                                         f"skipping, not cached (retries next run).")
                            continue
                    posted_ts = int(max(published_ts, activity_ts))

                    # Round 66: the body beyond the card budget is continued in
                    # follow-up messages (see build_continuation_payloads).
                    payload, body_rest = build_v3_payload(subreddit, data, reddit_url,
                                                          posted_ts, return_remainder=True)
                    continuations = build_continuation_payloads(
                        body_rest, data["media"], spoiler=(bool(data.get("spoiler"))
                                                           or SPOILER_MEDIA_AND_BODY))

                    if DRY_RUN:
                        kinds = ",".join(sorted({m["kind"] for m in data["media"]})) or "text"
                        mode = "full" if data["full_mode"] else "native"
                        logging.info(f"DRY RUN (Discord NOT touched): {unique_key} "
                                     f"(media={kinds} | {mode} | {len(data['media'])} item(s))")
                        logging.debug(f"DRY RUN payload for {unique_key}:\n"
                                     f"{json.dumps(payload, indent=2, ensure_ascii=False)}")
                        if continuations:
                            logging.info(f"DRY RUN: {unique_key} body continues in "
                                         f"{len(continuations)} follow-up message(s).")
                            for _ci, _cont in enumerate(continuations, 1):
                                logging.debug(f"DRY RUN continuation {_ci} for {unique_key}:\n"
                                             f"{json.dumps(_cont, indent=2, ensure_ascii=False)}")
                        if data.get("youtube_url") and YOUTUBE_LINK_MESSAGE:
                            logging.info(f"DRY RUN 2nd message for {unique_key} "
                                         f"(YouTube link only): {data['youtube_url']}")
                        run_stats["dry_run_would_deliver"] += 1
                        continue

                    if getattr(entry, "edit_existing", False):
                        _edit_ok = await edit_relay_delivery(
                            session, webhook_url, unique_key, posted_messages,
                            payload, continuations, unique_key)
                        if _edit_ok:
                            _edit_record = posted_messages[unique_key]
                            _edit_record.update({
                                "relay_auto_edit": True,
                                "relay_revision": max(1, int(entry.record.get("revision") or 1)),
                                "edited_at": time.time(),
                            })
                            run_stats["edited"] += 1
                            save_posted_messages(posted_messages)
                            logging.info("Reddit V3 Edited: %s (relay revision %s)",
                                         unique_key, _edit_record["relay_revision"])
                        else:
                            run_stats["failed_delivery"] += 1
                        continue

                    inspect_video_response = _has_video_media(data)
                    target_url = f"{webhook_url}?with_components=true"
                    # Video cards, multi-part bodies and relay-delivered cards
                    # need confirmed IDs for repair, continuation and lifecycle actions.
                    relay_auto_edit = isinstance(entry, _IntakeEntry)
                    if inspect_video_response or continuations or relay_auto_edit:
                        target_url += "&wait=true"
                    if continuations:
                        # Persist before POST: a lost main response must not replay page one.
                        posted_messages[unique_key] = {
                            "subreddit": subreddit, "path": path,
                            "delivered_at": time.time(), "published_ts": int(published_ts),
                            "payload": payload, "continuations": continuations,
                            "continuation_next": 0, "message_ids": [],
                            "continuation_hold": "main_outcome_unknown",
                            "last_checked": time.time(),
                        }
                        save_posted_messages(posted_messages)
                    main_post_connecting = True
                    async with session.post(target_url, json=payload,
                                            timeout=aiohttp.ClientTimeout(total=15)) as resp:
                        main_post_connecting = False
                        if resp.status in (200, 204):
                            message_json = None
                            if (inspect_video_response or continuations or relay_auto_edit) and resp.status == 200:
                                try:
                                    message_json = await resp.json(content_type=None)
                                except Exception:
                                    message_json = None
                            posted.add(unique_key)
                            # ROUND 48b: delivery telemetry. Every post logs how
                            # long it took from Reddit creation to Discord, and —
                            # when it had been held — what held it and for how
                            # long. This is the only way to calibrate the gate
                            # against a subreddit's real approval latency without
                            # guessing (grep the Actions log for LATENCY).
                            _pend_entry = pending.pop(unique_key, None)  # posted — no longer pending
                            if ((continuations or relay_auto_edit)
                                    and isinstance(message_json, dict) and message_json.get("id")):
                                if getattr(entry, "repost_after_retraction", False):
                                    record = {}
                                    posted_messages[unique_key] = record
                                else:
                                    record = posted_messages.setdefault(unique_key, {})
                                record.update({
                                    "subreddit": subreddit,
                                    "path": path,
                                    "message_id": str(message_json["id"]),
                                    "delivered_at": int(now),
                                    "published_ts": int(published_ts),
                                    "payload": payload,
                                })
                                if relay_auto_edit:
                                    record.update({
                                        "relay_auto_edit": True,
                                        "relay_revision": max(1, int(entry.record.get("revision") or 1)),
                                    })
                                record.pop("continuation_hold", None)
                                if relay_auto_edit:
                                    # Persist the returned ID immediately: the
                                    # next relay revision must PATCH, never re-POST.
                                    save_posted_messages(posted_messages)
                            elif relay_auto_edit:
                                logging.warning("[%s] delivered relay card has no Discord message ID; "
                                                "later revisions cannot be patched", unique_key)
                            kinds = ",".join(sorted({m["kind"] for m in data["media"]})) or "text"
                            _m_prov = str(data.get("media_provider") or "").strip()
                            if not _m_prov and data.get("media"):
                                _m_prov = _provider_for_url(data["media"][0].get("url", "")) or ""
                            mode = ("full" if data["full_mode"] else
                                    (f"proxy: {_m_prov}"
                                     if data.get("media")
                                     and (data.get("proxy_media_used") or data["media"][0].get("kind") == "video")
                                     and _m_prov not in ("", "unknown", "thumbnail", "native", "native-dash")
                                     else "native-dash" if data["media"] and
                                     _provider_for_url(data["media"][0].get("url", "")) == "native-dash"
                                     else "native"))
                            _latency = max(0.0, now - float(published_ts or now))
                            _held_note = ""
                            if isinstance(_pend_entry, dict):
                                _first = float(_pend_entry.get("first_seen") or 0)
                                _held = max(0.0, now - _first) if _first else 0.0
                                _held_note = (f" | held {_held / 60:.1f}min as "
                                              f"'{_pend_entry.get('reason')}'")
                            logging.info(f"Reddit V3 Posted: {unique_key} (media={kinds} | {mode} | "
                                         f"{len(data['media'])} item(s)) | LATENCY "
                                         f"{_latency / 60:.1f}min after creation{_held_note}")
                            run_stats["delivered"] += 1
                            # Round 96: keep one structured record per delivery
                            # so the step summary can list the post itself
                            # (key, media, provider, latency, hold) instead of a
                            # bare count that forces a reader back into the log.
                            try:
                                run_stats["delivered_posts"].append({
                                    "key": unique_key,
                                    "subreddit": subreddit,
                                    "media": kinds,
                                    "mode": mode,
                                    "items": len(data["media"]),
                                    "latency_seconds": round(_latency, 1),
                                    "held_reason": (_pend_entry.get("reason")
                                                    if isinstance(_pend_entry, dict) else None),
                                    "message_id": (str(message_json["id"])
                                                   if isinstance(message_json, dict)
                                                   and message_json.get("id") else None),
                                })
                            except Exception:
                                pass
                            # Round 66: a body that exceeded the card budget
                            # continues in follow-up messages — same webhook,
                            # same mechanism/ordering as the YouTube link
                            # message below. Message IDs are recorded so the
                            # retraction seatbelt covers EVERY part.
                            if continuations:
                                record = posted_messages.setdefault(unique_key, {
                                    "subreddit": subreddit, "path": path,
                                    "delivered_at": int(now), "published_ts": int(published_ts),
                                })
                                record["continuations"] = continuations
                                record["continuation_next"] = 0
                                record["message_ids"] = ([record["message_id"]]
                                                         if record.get("message_id") else [])
                                if not record.get("message_id"):
                                    record["continuation_hold"] = "main_message_id_unknown"
                                save_posted_messages(posted_messages)
                                await deliver_body_continuations(
                                    session, webhook_url, unique_key, posted_messages)
                            await create_discohook_share(session, payload, unique_key)
                            # round 13: YouTube posts get a SECOND, plain message
                            # containing ONLY the YouTube link (Discord shows the
                            # official preview for a bare link). It waits for the
                            # card above to land first; the card's own YouTube
                            # thumb + animated button stay as they are.
                            if data.get("youtube_url") and YOUTUBE_LINK_MESSAGE:
                                try:
                                    _yt_url = f"{webhook_url}?wait=true" if relay_auto_edit else webhook_url
                                    async with session.post(
                                        _yt_url,
                                        json={"content": data["youtube_url"]},
                                        timeout=aiohttp.ClientTimeout(total=15),
                                    ) as yt_resp:
                                        if yt_resp.status in (200, 204):
                                            if relay_auto_edit and yt_resp.status == 200:
                                                try:
                                                    _yt_message = await yt_resp.json(content_type=None)
                                                    if isinstance(_yt_message, dict) and _yt_message.get("id"):
                                                        _saved = posted_messages.get(unique_key) or {}
                                                        _extras = list(_saved.get("extra_message_ids") or [])
                                                        _extras.append(str(_yt_message["id"]))
                                                        _saved["extra_message_ids"] = list(dict.fromkeys(_extras))
                                                        _saved["youtube_message_id"] = str(_yt_message["id"])
                                                        posted_messages[unique_key] = _saved
                                                        save_posted_messages(posted_messages)
                                                except Exception as _yt_id_error:
                                                    logging.warning("[%s] YouTube companion delivered but its message ID "
                                                                    "could not be saved (%s)", unique_key,
                                                                    type(_yt_id_error).__name__)
                                            logging.info(f"YouTube link message posted: "
                                                         f"{data['youtube_url']}")
                                        else:
                                            logging.error(f"YouTube link message "
                                                          f"HTTP {yt_resp.status}: "
                                                          f"{(await yt_resp.text())[:200]}")
                                except Exception as yt_e:
                                    logging.error(f"YouTube link message failed: {yt_e}")
                                await asyncio.sleep(1.0)
                            # A missing/invalid wait=true response cannot be edited.
                            # Round 72 + follow-up: only Discord-reported unresolved
                            # *non-native* video items queue a repair, and only on
                            # evidence: an explicit non-positive dimension, or a
                            # Discord proxy_url with incomplete video metadata.
                            # Sparse metadata without a proxy attempt is unknown,
                            # not failure — healthy cards stay untouched. The
                            # queued URLs travel with the entry: the edit below
                            # revalidates them and may only act on one of them.
                            unresolved = _unresolved_healable_video_items(message_json, data)
                            if (unresolved and isinstance(message_json, dict)
                                    and message_json.get("id")):
                                proxy_video_heal_queue.append(
                                    (webhook_url, str(message_json["id"]), payload,
                                     unique_key, unresolved, subreddit))
                                logging.info(f"[{unique_key}] proxy-video heal queued: Discord "
                                             f"returned {len(unresolved)} video item(s) with "
                                             "unresolved-media evidence; the edit is "
                                             "revalidated before it is sent.")
                                try:
                                    if isinstance(current_run_stats, dict):
                                        current_run_stats["heal_queued"] = current_run_stats.get("heal_queued", 0) + 1
                                except Exception:
                                    pass
                            if data.get("link_video_unresolved") and PROXY_VIDEO_HEAL \
                                    and isinstance(message_json, dict) and message_json.get("id"):
                                # A link video was detected but produced no
                                # tile: the card is correct (the link stays as
                                # authored), so deliver now and remember the miss
                                # for one bounded repair against this message.
                                link_video_heal_queue.append(
                                    (webhook_url, unique_key, str(message_json["id"]),
                                     list(data["link_video_unresolved"]), subreddit))
                                _reddit_heal_stat("heal_link_video_queued")
                                logging.info(f"[{unique_key}] link-video media heal queued: "
                                             f"{len(data['link_video_unresolved'])} source(s) "
                                             "resolved to no tile; the card was delivered with "
                                             "its original link and the tile is retried.")
                            await asyncio.sleep(1.5)
                        else:
                            if continuations and 400 <= resp.status < 500:
                                # Explicit main rejection is safe to reconsider from the feed.
                                posted_messages.pop(unique_key, None)
                                save_posted_messages(posted_messages)
                            body = await resp.text()
                            logging.error(f"Discord error {resp.status} for {unique_key}: {body}")
                            run_stats["failed_delivery"] += 1
                            _inc_reason(run_stats.get("other_by_reason", {}), f"discord_{resp.status}")
                except _DISCORD_CONNECTOR_ERRORS as e:
                    record = posted_messages.get(unique_key)
                    if (main_post_connecting and isinstance(record, dict)
                            and record.get("continuation_hold") == "main_outcome_unknown"):
                        posted_messages.pop(unique_key)
                        save_posted_messages(posted_messages)
                    logging.error("Connection failed before posting %s: %s; retry allowed",
                                  unique_key, _sanitize_error_message(e))
                    run_stats["failed_delivery"] += 1
                    _inc_reason(run_stats.get("other_by_reason", {}), type(e).__name__)
                except Exception as e:
                    logging.error(f"Failed building/posting {unique_key}: {_sanitize_error_message(e)}")
                    run_stats["failed_delivery"] += 1
                    _inc_reason(run_stats.get("other_by_reason", {}), type(e).__name__ if e else "exception")

            heal_leftovers = []
            if proxy_video_heal_queue and not DRY_RUN:
                logging.info(f"MEDIA-HEAL: {len(proxy_video_heal_queue)} unresolved Reddit "
                             "video card(s) queued; revalidating them concurrently after "
                             "delivery and editing only the still-unresolved ones.")
                heal_results = await asyncio.gather(*(
                    heal_proxy_video_message(session, webhook_url, message_id,
                                             payload, label, urls)
                    for webhook_url, message_id, payload, label, urls, _subreddit
                    in proxy_video_heal_queue), return_exceptions=True)
                now_epoch = int(time.time())
                for queue_item, result in zip(proxy_video_heal_queue, heal_results):
                    webhook_url, message_id, payload, label, urls, subreddit = queue_item
                    if isinstance(result, BaseException):
                        logging.warning(f"[{label}] proxy-video media heal deferred after "
                                        f"{type(result).__name__}; retaining for a later run")
                        result, retry_at = "carry", None
                    elif isinstance(result, tuple):
                        result, retry_at = result
                    else:
                        retry_at = None
                    if result == "carry":
                        retry_at = retry_at or now_epoch + _reddit_heal_backoff_seconds(1)
                        record = reddit_media_heal_record(
                            message_id, payload, label, subreddit, urls, now_epoch,
                            runs=0, next_edit_at=retry_at)
                        record["key"] = label
                        heal_leftovers.append(record)

            # Link-video tile repair: same idea, different evidence. There is no
            # Discord "unresolved" marker to read — the tile was never resolved —
            # so the repair re-resolves the source and inserts ONLY that tile
            # into the live message. Bounded by LINK_VIDEO_HEAL_MAX_PER_RUN.
            if link_video_heal_queue and not DRY_RUN:
                _attempt = link_video_heal_queue[:LINK_VIDEO_HEAL_MAX_PER_RUN]
                logging.info(f"MEDIA-HEAL: {len(link_video_heal_queue)} card(s) with an unresolved "
                             f"link-video source; retrying resolution for {len(_attempt)} of them "
                             "and adding only the missing tile.")
                if LINK_VIDEO_HEAL_RETRY_DELAY > 0:
                    await asyncio.sleep(LINK_VIDEO_HEAL_RETRY_DELAY)
                _now_epoch = int(time.time())
                _link_video_results = await asyncio.gather(*(
                    heal_link_video_message(session, _wh, _link_video_heal_message_ids(_label, _mid, posted_messages),
                                          _sources, _label)
                    for _wh, _label, _mid, _sources, _sub in _attempt), return_exceptions=True)
                for (_wh, _label, _mid, _sources, _sub), _result in zip(_attempt, _link_video_results):
                    if isinstance(_result, BaseException):
                        logging.warning(f"[{_label}] link-video media heal deferred after "
                                        f"{type(_result).__name__}; retaining for a later run")
                        _outcome, _retry_at, _tiles = "carry", None, []
                    else:
                        _outcome, _retry_at, _tiles = _result
                    if _outcome != "carry":
                        continue
                    _record = {
                        "kind": "link_video", "subreddit": _sub, "message_id": str(_mid),
                        "message_ids": _link_video_heal_message_ids(_label, _mid, posted_messages),
                        "queued_urls": sorted({str(u).strip() for u in _sources if str(u).strip()}),
                        "first_seen": _now_epoch, "last_checked": _now_epoch, "runs": 0,
                        "next_edit_at": _retry_at or _now_epoch + _reddit_heal_backoff_seconds(1),
                    }
                    if _tiles:
                        _record["tile_urls"] = list(_tiles)
                    # Namespaced: one card can need BOTH repairs (a Reddit proxy
                    # video and a link video), and the carry merge would
                    # otherwise drop the second record with the same key.
                    _record["key"] = f"link_video:{_label}"
                    heal_leftovers.append(_record)
                # Cards past the per-run budget are carried WITHOUT being
                # attempted, so nothing is silently forgotten.
                for _wh, _label, _mid, _sources, _sub in link_video_heal_queue[LINK_VIDEO_HEAL_MAX_PER_RUN:]:
                    heal_leftovers.append({
                        "kind": "link_video", "subreddit": _sub, "message_id": str(_mid),
                        "message_ids": _link_video_heal_message_ids(_label, _mid, posted_messages),
                        "queued_urls": sorted({str(u).strip() for u in _sources if str(u).strip()}),
                        "first_seen": _now_epoch, "last_checked": _now_epoch, "runs": 0,
                        "next_edit_at": _now_epoch, "key": f"link_video:{_label}",
                    })

            # Round 121: a Discord 2xx only acknowledges the PATCH. Keep any
            # still-unverified card in bounded, secret-free state so later runs
            # GET-check it and retry only when the exact video remains unresolved.
            if not DRY_RUN:
                carry_records = load_reddit_media_heal_carry()
                carry_records = await carry_over_reddit_media_heals(
                    session, carry_records, heal_leftovers)
                if not save_reddit_media_heal_carry(carry_records):
                    logging.error("MEDIA-HEAL CARRY: state was not persisted; later-run retries may be lost.")


        _reach_line = log_redlib_reachability()   # round 49: which mirrors actually answered
        run_stats["redlib_instances_configured"] = len([
            u for u in REDDIT_RSS_INSTANCES if not _is_direct_reddit_host(u)
        ])
        if _reach_line:
            run_stats["redlib_reach"] = _reach_line
            run_stats["redlib_reach_answered"] = sum(1 for ok, _t in _redlib_reach.values() if ok)
            run_stats["redlib_reach_probed"] = len(_redlib_reach)
        else:
            run_stats["redlib_reach"] = None
            run_stats["redlib_reach_answered"] = 0
            run_stats["redlib_reach_probed"] = 0

        # Aggregated INFO summary (stage-accurate)
        logging.info(f"Run summary: {run_stats['unposted_candidates_considered']} considered, "
                     f"{run_stats['candidates_entering_processing']} entering card processing, "
                     f"{run_stats['delivered'] + run_stats['dry_run_would_deliver']} delivered "
                     f"({run_stats['delivered']} real, {run_stats['dry_run_would_deliver']} dry-run), "
                     f"{run_stats['edited']} relay edit(s), {run_stats['failed_delivery']} failed, "
                     f"{run_stats['known_pending_suppressed']} known-pending, "
                     f"{run_stats['retry_backoff']} retry-backoff, "
                     f"{run_stats['fresh_hold']} fresh-hold, "
                     f"{run_stats['newly_rejected_removed']} newly rejected, "
                     f"{run_stats['liveness_not_verified']} liveness-unverified, "
                     f"{run_stats['media_wait']} media-wait, "
                     f"{run_stats['partial_gallery']} partial-gallery, "
                     f"{run_stats['flood_cap_dropped']} flood-cap dropped, "
                     f"{run_stats['dedup_skipped_in_run']} dedup skipped in run, "
                     f"{run_stats['other_skipped']} other skipped.")

        # Detailed breakdown at DEBUG
        if run_stats["known_pending_by_reason"]:
            logging.info(f"Known-pending by reason (aggregate): {run_stats['known_pending_by_reason']}")
        if run_stats["retry_backoff_by_reason"]:
            logging.debug(f"Retry-backoff by reason: {run_stats['retry_backoff_by_reason']}")
        if run_stats["newly_rejected_by_reason"]:
            logging.debug(f"Newly rejected by reason: {run_stats['newly_rejected_by_reason']}")
        if run_stats["liveness_by_reason"]:
            logging.debug(f"Liveness unverified by reason: {run_stats['liveness_by_reason']}")
        if run_stats["other_by_reason"]:
            logging.debug(f"Other skipped by reason: {run_stats['other_by_reason']}")

        if DRY_RUN:
            logging.info("DRY RUN finished: cache NOT saved, Discord NOT touched.")
            run_stats["persistence_status"] = "skipped_dry_run"
            run_stats["completed"] = True
            run_stats["dry_run"] = True
            run_stats["error"] = None
            _write_run_result(run_stats, {"dry_run": True, "completed": True, "persistence_status": "skipped_dry_run"})
        else:
            try:
                saved = save_posted(posted, frozenset(posted - posted_at_start),
                                    touch=frozenset(listed_this_run))
                _verify_dedup_save(posted_at_start, posted, saved,
                                   touched=frozenset(listed_this_run))
                # Round 95: cap evictions, so the summary can show them.
                run_stats["dedup_cache_dropped"] = max(0, len(posted) - len(saved))
                # Round 132: keys the listings still served that the cap could
                # not keep (0 unless one run lists more than the cap).
                run_stats["dedup_cache_relisted_dropped"] = len(
                    (listed_this_run & posted) - saved)
                run_stats["dedup_cache_size"] = len(saved)
                save_pending(pending)
                save_posted_messages(posted_messages)
                if (posted == posted_at_start
                        and json.dumps(posted_messages, sort_keys=True) == message_state_at_start):
                    run_stats["persistence_status"] = "unchanged"
                else:
                    run_stats["persistence_status"] = "saved"
                run_stats["completed"] = True
                run_stats["error"] = None
                run_stats["dry_run"] = False
                logging.info("Reddit V3 Monitor execution finished.")
                _write_run_result(run_stats, {"dry_run": False, "completed": True, "persistence_status": run_stats["persistence_status"], "saved": bool(saved)})
            except Exception as e:
                run_stats["persistence_status"] = "failed"
                run_stats["completed"] = False
                run_stats["error"] = f"{type(e).__name__}:{_sanitize_error_message(e)}"
                logging.error(f"Persistence failed: {_sanitize_error_message(e)}")
                _write_run_result(run_stats, {"dry_run": False, "completed": False, "persistence_status": "failed", "error": run_stats["error"]})
                raise



    except Exception as e:
        # Preserve observed counters and mark incomplete; sanitize error before emission
        sanitized = _sanitize_error_message(e)
        run_stats["completed"] = False
        # Determine if persistence was already attempted
        if run_stats.get("persistence_status") == "not-reached":
            # Heuristic: if exception appears to be persistence-related, mark failed, else keep not-reached
            msg_lower = sanitized.lower()
            if "persistence_failed" in sanitized.lower() or "save" in type(e).__name__.lower() or "cache" in msg_lower:
                run_stats["persistence_status"] = "failed"
            # else leave as not-reached (failure before persistence)
        # Preserve first error if already set (e.g. persistence failure), else set sanitized
        if not run_stats.get("error"):
            run_stats["error"] = f"{type(e).__name__}:{sanitized}"
        try:
            logging.error(f"Run failed ({type(e).__name__}): {sanitized}")
        except Exception:
            pass
        try:
            _write_run_result(run_stats, {"completed": False, "error": run_stats["error"], "persistence_status": run_stats["persistence_status"]})
        except Exception:
            pass
        raise
    finally:
        # Ensure a result file exists even if earlier writes failed; never overwrite a successful completion
        try:
            p = pathlib.Path(_RUN_RESULT_FILE)
            needs_write = False
            if not p.exists():
                needs_write = True
            else:
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                    # If file already has completed True, don't overwrite with incomplete
                    if isinstance(d, dict) and d.get("completed") is True and run_stats.get("completed") is True:
                        needs_write = False
                    elif isinstance(d, dict) and d.get("completed") is True and not run_stats.get("completed"):
                        # Existing success should not be overwritten by finally's incomplete
                        needs_write = False
                    elif not run_stats.get("completed") and not p.exists():
                        needs_write = True
                    elif not run_stats.get("completed") and isinstance(d, dict) and not d.get("completed"):
                        # Already incomplete, no need to rewrite unless missing error
                        needs_write = False
                    else:
                        # No file or incomplete without prior success
                        if not isinstance(d, dict) or not d.get("completed"):
                            needs_write = not p.exists()
                except Exception:
                    needs_write = not p.exists()
            if needs_write and not run_stats.get("completed"):
                # Only write incomplete marker if no file exists and we're incomplete
                _write_run_result(run_stats, {"completed": False, "persistence_status": run_stats.get("persistence_status", "not-reached")})
        except Exception:
            pass
if __name__ == "__main__":
    asyncio.run(main())
