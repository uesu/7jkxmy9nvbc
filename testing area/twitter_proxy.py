# ---------------------------------------------------------------------------
# ■ TWEET DATA SERVICES (round 11, 2026-09-17) — twitter_proxy.py
# ---------------------------------------------------------------------------
# Tweet data (text, author, stats, media, quotes, articles) normally comes
# from FxTwitter's API (api.fxtwitter.com — the engine behind fxtwitter.com).
# When it cannot answer, this module tries the rest of the chain, in
# priority order:
#
#   1. fxtwitter   — primary. Most feature-complete: media, quoted tweets,
#                    X Articles, /en translation, view counts.
#   2. fixupx      — the same FxEmbed service on a second domain (fixupx.com,
#                    same creator, same Cloudflare worker; not a separate
#                    provider). It has no v2 route: /2/ exists only on
#                    api.fxtwitter.com. api.fixupx.com is not in FxEmbed's
#                    documented or default API host list, so it normally
#                    answers with HTML or a redirect, not JSON, and the chain
#                    continues. It runs only after v1 has failed: one request.
#   3. vxtwitter   — BetterTwitFix's public API (api.vxtwitter.com, see
#                    their api.md): text, media (including type=gif),
#                    quoted tweets (qrt), lang, epoch date, stats. No view
#                    counts, no X Article bodies.
#   4. twitterez   — the EmbedEZ backend behind twitterez.com (the same one
#                    redditez uses for Reddit): the keyless search API maps
#                    the tweet URL to a stable key, then the bot embed page
#                    (Discordbot UA) exposes og: tags — media as embedez
#                    redirect URLs (GIFs arrive as animated .webp, which
#                    Discord loops natively), the text + a stats line
#                    (💬 N  🔁 N  💜 N, plus an optional 👀 N) inside og:description.
#
# Every service's result is normalized to the FxTwitter "tweet" shape, so
# the card pipeline (media handling, GIF chain, quotes, payload) is
# unchanged. fetch_tweet_details_any() returns (tweet, service) — service is
# the winner's name, for logging. A missing or broken module never breaks
# the run: the caller falls back to the legacy direct FxTwitter call.
# ---------------------------------------------------------------------------
import re
import math
import html as html_lib
import logging
from urllib.parse import quote as url_quote

import aiohttp

FXTWITTER_API_BASE = "https://api.fxtwitter.com"    # v1 — legacy, still supported
# Round 138: FxEmbed's current surface. The v2 routes shipped 2024-11-30 (FxEmbed
# "Add API v2 routes (#686)"; public OpenAPI 2.0.0 in April 2026) and v1 is kept for
# backward compatibility only ("still work … but don't support all the latest
# features"). v2 is asked FIRST and v1 stays right behind it: verified live
# 2027-01-01 — v2 answers with the tweet under `status`, v1 with `tweet`.
FXTWITTER_API_V2_BASE = "https://api.fxtwitter.com/2"
FIXUPX_API_BASE = "https://api.fixupx.com"          # not a documented JSON host — see module header, item 2
VXTWITTER_API_BASE = "https://api.vxtwitter.com"
TWITTEREZ_SEARCH_ENDPOINT = "https://embedez.com/api/v1/providers/search"
TWITTEREZ_EMBED_PAGE = "https://embedez.com/embed/{key}"

# The embedez bot page (og tags) is served to social-preview bots only — a
# normal browser UA is redirected to the /download landing page instead.
TWITTEREZ_BOT_UA = "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)"

USER_AGENT = "NewsFlashBot/3.0"
TIMEOUT = aiohttp.ClientTimeout(total=15)

BROWSER_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
}

GIF_WEBP_BASE = "https://gif.fxtwitter.com/tweet_video/"
GIF_RAILWAY_BASE = "https://fastgif-production.up.railway.app/tweet_video/"
GIFCONVERT_BASE = "https://gifconvert.vxtwitter.com/convert."
SYNDICATION_TWEET_ENDPOINT = "https://cdn.syndication.twimg.com/tweet-result"

# The first line of a twitterez og:description is a compact stats line,
# e.g.  **💬 2  🔁 140  💜 1K  👀 16.7K**  (replies/retweets/likes/views)
# Round 138: EmbedEZ's og:description used to carry FOUR stats (replies/retweets/
# likes/views). Its bot page has since dropped the 👀 views segment — verified in
# live Discord embeds on 2027-01-01 ("**💬 6  🔁 312  💜 1.7K**") — so the views
# group is OPTIONAL. Without this, the whole line matched nothing: the card would
# print 0/0/0 and the raw "**💬 … 🔁 … 💜 …**" text would leak into the body.
# EmbedEZ also escapes the decimal point ("1\\.7K" in the raw og:description, so
# Discord does not autolink it), hence the backslash in the digit class.
TWSTATS_RE = re.compile(
    r"💬\s*([\d.,\\]+[KkMm]?)\s*🔁\s*([\d.,\\]+[KkMm]?)\s*💜\s*([\d.,\\]+[KkMm]?)"
    r"(?:\s*👀\s*([\d.,\\]+[KkMm]?))?")


def _compact_int(s) -> int:
    """'1.1K' -> 1100, '2M' -> 2000000, '1,234' -> 1234, '57' -> 57, junk -> 0.

    Round 138: a backslash can appear inside the number — it is EmbedEZ's escape
    for the decimal point (so Discord does not autolink "1.7K"). It is not part of
    the number: strip it before parsing.
    """
    s = (s or "").strip().replace(",", "").replace("\\", "")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([KkMm])?", s)
    if not m:
        return 0
    n = float(m.group(1))
    if m.group(2):
        n *= 1_000_000 if m.group(2).upper() == "M" else 1_000
    return int(n)


def syndication_token(tweet_id: str) -> str | None:
    """Generate the same base-36 tweet token used by X's public syndication API."""
    if not re.fullmatch(r"\d{1,40}", str(tweet_id or "")):
        return None
    number = (int(tweet_id) / 1e15) * math.pi
    integer = int(number)
    fraction = number - integer
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    encoded = ""
    while integer:
        integer, digit = divmod(integer, 36)
        encoded = alphabet[digit] + encoded
    if fraction:
        encoded += "."
        # Ten fractional digits are sufficient for this opaque token. X accepts
        # this representation; the endpoint's required path/query are exact.
        for _ in range(10):
            fraction *= 36
            digit = int(fraction)
            encoded += alphabet[digit]
            fraction -= digit
    return re.sub(r"(0+|\.)", "", encoded)


def extract_syndication_poll_images(data: dict, choice_count: int = 4) -> list[str | None]:
    """Read ordered choice image URLs from the raw X syndication card payload.

    The result keeps one slot per poll choice so a missing image doesn't shift
    a later option onto the wrong position. URLs are taken verbatim from X's
    IMAGE bindings; no CDN URL rewriting or image probe is performed.
    """
    if not isinstance(data, dict):
        return []
    card = data.get("card") or {}
    if not isinstance(card, dict) or "poll" not in str(card.get("name") or "").lower():
        return []
    bindings = card.get("binding_values") or {}
    if isinstance(bindings, list):
        bindings = {
            item.get("key"): item.get("value")
            for item in bindings if isinstance(item, dict) and item.get("key")
        }
    if not isinstance(bindings, dict):
        return []

    results: list[str | None] = []
    for index in range(1, min(max(int(choice_count or 0), 0), 4) + 1):
        image_url = None
        # Prefer X's original/full-resolution image for clearer poll artwork.
        # Keep the other variants as fallbacks for cards lacking that binding.
        for suffix in ("_original", "_x_large", "_large", "", "_small"):
            item = bindings.get(f"choice{index}_image{suffix}")
            if not isinstance(item, dict):
                continue
            value = item.get("value") if "value" in item else item
            if not isinstance(value, dict):
                continue
            image = value.get("image_value")
            candidate = image.get("url") if isinstance(image, dict) else None
            if (isinstance(candidate, str)
                    and candidate.startswith("https://pbs.twimg.com/card_img/")):
                image_url = candidate
                break
        results.append(image_url)
    return results


async def fetch_syndication_poll_images(session, tweet_id: str, *,
                                        choice_count: int = 4,
                                        label: str = "") -> list[str | None]:
    """Fetch raw poll-card bindings once, only for a poll missing option images.

    This is a conditional fallback to the public syndication endpoint, not a
    vote refresh. It never fetches the image files themselves; Discord receives
    the exact URLs exposed by X. Any failure degrades to poll text/results only.
    """
    token = syndication_token(tweet_id)
    if not token:
        return []
    try:
        async with session.get(
            SYNDICATION_TWEET_ENDPOINT,
            params={"id": str(tweet_id), "lang": "en", "token": token},
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status != 200:
                logging.info(f"[{label or tweet_id}] syndication poll-image lookup HTTP {resp.status}")
                return []
            data = await resp.json(content_type=None)
    except Exception as exc:
        logging.info(f"[{label or tweet_id}] syndication poll-image lookup unavailable: {exc}")
        return []
    if not isinstance(data, dict) or str(data.get("id_str") or "") != str(tweet_id):
        return []
    return extract_syndication_poll_images(data, choice_count)


def _og_meta(page_html: str) -> dict:
    """og:/twitter: meta tags -> dict. og:image collects ALL occurrences in
    order (galleries emit one tag per photo); every other key keeps the
    first value. HTML entities are unescaped.
    (Same logic as reddit_proxy._og_meta — kept local so this module has no
    cross-module dependency.)"""
    meta = {}
    for m in re.finditer(r"<meta[^>]+>", page_html or "", re.I):
        tag = m.group(0)
        pm = re.search(r'property="([^"]+)"', tag) or re.search(r'name="([^"]+)"', tag)
        cm = re.search(r'content="([^"]*)"', tag)
        if not (pm and cm):
            continue
        key = pm.group(1).strip().lower()
        val = cm.group(1).strip()
        for _ in range(3):  # unescape until stable (double-escaped pages)
            k2, v2 = html_lib.unescape(key), html_lib.unescape(val)
            if (k2, v2) == (key, val):
                break
            key, val = k2, v2
        if key == "og:image":
            meta.setdefault("og:image", []).append(val)
        else:
            meta.setdefault(key, val)
    return meta


async def _probe_image_url(session, url: str,
                           referer: str | None = None) -> bool:
    """HEAD-checks that a URL answers 200 with an image content type.
    ROUND 11: optional referer for header-gated converters (gifconvert)."""
    try:
        headers = dict(BROWSER_HEADERS)
        if referer:
            headers["Referer"] = referer
        async with session.head(url, headers=headers, allow_redirects=True,
                                timeout=aiohttp.ClientTimeout(total=8)) as resp:
            content_type = resp.headers.get("Content-Type") or ""
            return resp.status == 200 and content_type.startswith("image/")
    except Exception:
        return False


async def resolve_gif_image(session,
                            video_url: str) -> tuple[str | None, str]:
    """
    X GIFs ship as tweet_video/*.mp4. Community converters re-encode them
    into REAL animated images that Discord renders inline (better than an mp4
    player for tiny loops). Probed in order — never forced (round 11):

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

    Returns (url, source) with source "gif.fxtwitter" | "gifconvert" |
    "fastgif", or (None, "") when nothing answers — caller then keeps the
    mp4 (it still plays, just as a video).
    """
    match = re.search(r"tweet_video/([^./]+)\.mp4", video_url)
    if not match:
        return None, ""
    key = match.group(1)
    webp_url = GIF_WEBP_BASE + key + ".webp"
    if await _probe_image_url(session, webp_url):
        return webp_url, "gif.fxtwitter"
    vc_webp = GIFCONVERT_BASE + "webp?url=" + url_quote(video_url, safe="")
    if await _probe_image_url(session, vc_webp, referer="https://vxtwitter.com"):
        return vc_webp, "gifconvert"
    vc_gif = GIFCONVERT_BASE + "gif?url=" + url_quote(video_url, safe="")
    if await _probe_image_url(session, vc_gif, referer="https://vxtwitter.com"):
        return vc_gif, "gifconvert"
    gif_url = GIF_RAILWAY_BASE + key + ".gif"
    if await _probe_image_url(session, gif_url):
        return gif_url, "fastgif"
    return None, ""


# ---------------------------------------------------------------------------
# ■ NORMALIZERS — every service's result becomes the FxTwitter "tweet" shape
# ---------------------------------------------------------------------------
def normalize_vxtwitter_poll(poll_data: dict | None) -> dict | None:
    """BetterTwitFix pollData -> the common FxTwitter poll shape.

    The live vxTwitter schema exposes option names, counts and percentages as
    pollData.options. It does not expose X's poll-card choice images or, in the
    observed response, the end/time-left fields.
    """
    if not isinstance(poll_data, dict):
        return None
    options = poll_data.get("choices") or poll_data.get("options") or []
    if not isinstance(options, list):
        return None
    choices = []
    for option in options:
        if not isinstance(option, dict):
            continue
        label = option.get("label") or option.get("name") or option.get("text")
        if not isinstance(label, str) or not label.strip():
            continue
        choice = {"label": label.strip()}
        count = option.get("count", option.get("votes"))
        percentage = option.get("percentage", option.get("percent"))
        if count is not None:
            choice["count"] = count
        if percentage is not None:
            choice["percentage"] = percentage
        image = (option.get("image_url") or option.get("imageUrl")
                 or option.get("image") or option.get("thumbnail_url"))
        if isinstance(image, dict):
            image = image.get("url") or image.get("src")
        if isinstance(image, str) and image.startswith(("https://", "http://")):
            choice["image_url"] = image
        choices.append(choice)
    if not choices:
        return None

    total_votes = poll_data.get("total_votes", poll_data.get("totalVotes"))
    if total_votes is None:
        try:
            total_votes = sum(int(choice.get("count") or 0) for choice in choices)
        except (TypeError, ValueError):
            total_votes = None
    result = {"choices": choices}
    if total_votes is not None:
        result["total_votes"] = total_votes
    for target, keys in (
        ("ends_at", ("ends_at", "end_datetime_utc", "end_time")),
        ("time_left_en", ("time_left_en", "time_left")),
    ):
        value = next((poll_data.get(key) for key in keys if poll_data.get(key)), None)
        if value:
            result[target] = value
    return result


def normalize_vxtwitter(data: dict) -> dict | None:
    """vxtwitter JSON (api.md) -> FxTwitter "tweet" shape, or None."""
    if not isinstance(data, dict) or not data.get("tweetID"):
        return None
    videos, photos = [], []
    for m in data.get("media_extended") or []:
        if not isinstance(m, dict) or not m.get("url"):
            continue
        size = m.get("size") or {}
        if m.get("type") == "image":
            photos.append({"url": m["url"]})
        else:
            is_gif = m.get("type") == "gif" or "tweet_video" in str(m.get("url"))
            videos.append({
                "url": m["url"],
                "thumbnail_url": m.get("thumbnail_url"),
                "duration": round((m.get("duration_millis") or 0) / 1000),
                "width": size.get("width") or 0,
                "height": size.get("height") or 0,
                "type": "gif" if is_gif else "video",
                "formats": [{"url": m["url"], "container": "mp4", "bitrate": 0}],
            })
    qrt = data.get("qrt")
    normalized = {
        "id": str(data.get("tweetID")),
        "url": data.get("tweetURL") or "",
        "text": data.get("text") or "",
        "lang": data.get("lang"),
        "color": None,
        "author": {"name": data.get("user_name") or "",
                   "screen_name": data.get("user_screen_name") or ""},
        "replies": data.get("replies") or 0,
        "retweets": data.get("retweets") or 0,
        "likes": data.get("likes") or 0,
        "views": "N/A",  # vxtwitter does not report views
        "created_at": data.get("date"),
        "created_timestamp": data.get("date_epoch"),
        "replying_to": data.get("replyingTo"),
        "replying_to_status": data.get("replyingToID"),
        "media": {"videos": videos, "photos": photos},
        "quote": normalize_vxtwitter(qrt) if isinstance(qrt, dict) and qrt else None,
        # vxtwitter's `article` field is present but not in the shape this engine
        # renders (null on a non-article post, verified 2027-01-01); FxTwitter stays
        # the article source, so nothing is passed through here.
        "article": None,
    }
    poll = normalize_vxtwitter_poll(data.get("pollData") or data.get("poll"))
    if poll:
        normalized["poll"] = poll
    return normalized


def normalize_twitterez(meta: dict, tweet_id: str | None = None) -> dict | None:
    """twitterez (embedez) bot-page og: tags -> FxTwitter "tweet" shape.

    og:description starts with the stats line (💬 replies /  retweets /
    💜 likes, and an optional 👀 views — compact numbers like 16.7K or 1.5M); the rest is
    the tweet text, and EmbedEZ sometimes APPENDS a promo/ad line at the
    end, which is dropped. og:video(secure_url) -> video (tweet_video mp4
    = GIF); each og:image -> a photo (embedez redirect URLs, in gallery
    order — a GIF tweet's image is an animated .webp that Discord loops
    natively). For VIDEO tweets the og:image is the video poster, not a
    photo, so it is skipped.
    """
    if not isinstance(meta, dict):
        return None
    description = meta.get("og:description") or ""
    text = description
    replies = retweets = likes = 0
    views = "N/A"
    sm = TWSTATS_RE.search(description)
    if sm:
        replies = _compact_int(sm.group(1))
        retweets = _compact_int(sm.group(2))
        likes = _compact_int(sm.group(3))
        views = _compact_int(sm.group(4)) if sm.group(4) else "N/A"
        text = description[:sm.start()] + description[sm.end():]
    text = re.sub(r"\*\*", "", text)
    videos, photos = [], []
    video_url = meta.get("og:video:secure_url") or meta.get("og:video")
    if video_url:
        is_gif = "tweet_video" in str(video_url)
        videos.append({"url": video_url, "thumbnail_url": None, "duration": 0,
                       "width": 0, "height": 0,
                       "type": "gif" if is_gif else "video",
                       "formats": [{"url": video_url, "container": "mp4", "bitrate": 0}]})
    raw_images = meta.get("og:image") or []
    if isinstance(raw_images, str):
        raw_images = [raw_images]
    for img in raw_images:
        s = str(img)
        # video tweets: a lone og:image is the video poster, not a photo
        if videos and ("proxy.embedez.com/thumbnail" in s or s.split("?")[0].endswith(".mp4")):
            continue
        photos.append({"url": s})
    if not videos and not photos and not text.strip():
        return None
    # Drop EmbedEZ promo/ad lines (verified in live og pages, e.g.
    # "[Add](https://embedez.com/t/test-bot) the EmbedEZ bot to your server
    #  *(ad)*" and "[Save](https://embedez.com/t/test-premium) any embed to
    #  your library with Premium *(ad)*").
    kept = [ln for ln in text.splitlines()
            if "embedez.com" not in ln.lower()
            and not ln.rstrip().lower().endswith("*(ad)*")
            and not ln.rstrip().lower().endswith("(ad)")]
    text = re.sub(r"[ \t]+", " ", "\n".join(kept)).strip()
    return {
        "id": tweet_id,
        "url": meta.get("og:url") or "",
        "text": text,
        "lang": None,
        "color": None,
        "author": {"name": meta.get("og:title") or "", "screen_name": ""},
        "replies": replies, "retweets": retweets, "likes": likes, "views": views,
        "created_at": None, "created_timestamp": None,  # -> RSS timestamp fallback
        "replying_to": None, "replying_to_status": None,
        "media": {"videos": videos, "photos": photos},
        "quote": None,
        "article": None,
    }


# ---------------------------------------------------------------------------
# ■ CHAIN FETCHERS (in priority order)
# ---------------------------------------------------------------------------
def normalize_fxtwitter(data: dict | None) -> dict | None:
    """FxEmbed payload -> the v1 tweet dict the rest of the engine already reads.

    Round 138: v2 (2024-11-30, the current surface) puts the tweet under `status`
    and renamed four v1 keys. Every consumer downstream (twitter_v3 cards, media,
    build_reply_line: "retweets", "replying_to", "replying_to_status",
    "twitter_card") still speaks v1, so the swap happens HERE, once, and v1 and
    v2 payloads become indistinguishable above this line.

    The renames, all verified against FxEmbed's OpenAPI 2.0.0 spec:
      reposts            -> retweets
      replying_to {}     -> replying_to = screen_name, replying_to_status = status
      embed_card         -> twitter_card
    (`color` is already defaulted to None by this module and stays so.)
    A v1 payload passes through untouched, so this is safe for both versions.
    """
    if not isinstance(data, dict):
        return None
    # v2 carries the tweet under `status`; v1 under `tweet`. Pick the one that is a dict:
    # a truthy non-dict `status` (v1 sending a string status, or a v2 error body) must not
    # hide a real v1 `tweet`.
    tweet = data.get("status")
    if not isinstance(tweet, dict):
        tweet = data.get("tweet")
    if not isinstance(tweet, dict):
        return None
    if "reposts" in tweet:                       # v2 payload
        reply = tweet.get("replying_to")
        if isinstance(reply, dict):
            tweet["replying_to"] = reply.get("screen_name") or None
            tweet["replying_to_status"] = reply.get("status")
        tweet.setdefault("retweets", tweet.get("reposts") or 0)
        if not tweet.get("twitter_card"):
            tweet["twitter_card"] = tweet.get("embed_card")
    return tweet


async def _fetch_fxtwitter(session, screen_name: str, tweet_id: str, label: str = ""):
    """1st in the chain. FxEmbed's FxTwitter API: v2 first, v1 immediately behind it.

    Round 138: v2 (the documented current surface since 2024-11-30 — 1000 req/min/IP,
    more endpoints) is the first request; v1 stays live behind it, because FxEmbed still
    serves v1 for backward compatibility and a v2 outage must cost one extra request,
    never a card. Both shapes are normalised above, so the engine cannot tell which one
    answered — the rendered card is identical either way, verified against a live v2
    payload (2027-01-01: media, author, timestamps and raw_text facets all intact).
    """
    tag = label or tweet_id
    for version, base in (("v2", FXTWITTER_API_V2_BASE), ("v1", FXTWITTER_API_BASE)):
        try:
            async with session.get(f"{base}/status/{tweet_id}",
                                   headers={"User-Agent": USER_AGENT},
                                   timeout=TIMEOUT) as resp:
                if resp.status != 200:
                    logging.info(f"[{tag}] fxtwitter {version} HTTP {resp.status}")
                    continue
                data = await resp.json(content_type=None)
        except Exception as e:
            logging.info(f"[{tag}] fxtwitter {version} unavailable: {e}")
            continue
        tweet = normalize_fxtwitter(data)
        if tweet:
            # Name the version that answered, so a live log shows v2 or v1 (logging only).
            logging.info(f"[{tag}] fxtwitter {version} answered.")
            return tweet
    return None


async def _fetch_fixupx(session, screen_name: str, tweet_id: str, label: str = ""):
    """2nd in the chain. The same FxEmbed service on its second domain
    (fixupx.com, same creator, same worker). FxEmbed's JSON API is served on
    api.fxtwitter.com only (and its canary); api.fixupx.com is not in the
    documented or default API host list, so it normally returns HTML or a
    redirect, which fails the JSON parse and the chain continues. The host may
    also not resolve (DNS failure, instant). Kept because the cost is one
    request, and only after v1 has failed. Any JSON it does return goes through
    the same normaliser."""
    url = f"{FIXUPX_API_BASE}/status/{tweet_id}"
    try:
        async with session.get(url, headers={"User-Agent": USER_AGENT},
                               timeout=TIMEOUT) as resp:
            if resp.status != 200:
                logging.info(f"[{label or tweet_id}] fixupx HTTP {resp.status}")
                return None
            data = await resp.json(content_type=None)
    except Exception as e:
        logging.info(f"[{label or tweet_id}] fixupx unavailable: {e}")
        return None
    return normalize_fxtwitter(data)


async def _fetch_vxtwitter(session, screen_name: str, tweet_id: str, label: str = ""):
    """3rd in the chain. BetterTwitFix's public API — /<screen_name>/status/
    <id> (the screen-name path is required here)."""
    if not screen_name:
        return None
    url = f"{VXTWITTER_API_BASE}/{screen_name}/status/{tweet_id}"
    try:
        async with session.get(url, headers={"User-Agent": USER_AGENT},
                               timeout=TIMEOUT) as resp:
            if resp.status != 200:
                logging.info(f"[{label or tweet_id}] vxtwitter HTTP {resp.status}")
                return None
            data = await resp.json(content_type=None)
    except Exception as e:
        logging.info(f"[{label or tweet_id}] vxtwitter unavailable: {e}")
        return None
    return normalize_vxtwitter(data)


async def _fetch_twitterez(session, screen_name: str, tweet_id: str, label: str = ""):
    """4th (last-resort) in the chain. The EmbedEZ backend behind
    twitterez.com — the same mechanism redditez uses for Reddit: keyless
    search API -> stable key -> bot embed page (Discordbot UA) -> og: tags."""
    if not screen_name:
        return None
    tweet_url = f"https://x.com/{screen_name}/status/{tweet_id}"
    try:
        async with session.get(TWITTEREZ_SEARCH_ENDPOINT, params={"url": tweet_url},
                               headers={"User-Agent": USER_AGENT},
                               timeout=TIMEOUT) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
    except Exception as e:
        logging.info(f"[{label or tweet_id}] twitterez search unavailable: {e}")
        return None
    key = (data.get("data") or {}).get("key") if isinstance(data, dict) else None
    if not key:
        return None
    try:
        async with session.get(TWITTEREZ_EMBED_PAGE.format(key=key),
                               headers={"User-Agent": TWITTEREZ_BOT_UA,
                                        "Accept": "text/html"},
                               allow_redirects=True, timeout=TIMEOUT) as resp:
            if resp.status != 200:
                return None
            page = (await resp.content.read(512 * 1024)).decode("utf-8",
                                                                errors="ignore")
    except Exception as e:
        logging.info(f"[{label or tweet_id}] twitterez page unavailable: {e}")
        return None
    tweet = normalize_twitterez(_og_meta(page), tweet_id)
    if tweet:
        # og:title is "Name (@screen)" — trim the handle we already know.
        name = (tweet["author"].get("name") or "").strip()
        suffix = f"(@{screen_name})"
        if name.endswith(suffix):
            name = name[:-len(suffix)].strip()
        tweet["author"]["name"] = name or screen_name
        tweet["author"]["screen_name"] = screen_name
        if not tweet.get("url"):
            tweet["url"] = tweet_url
    return tweet


async def fetch_tweet_details_any(session, screen_name: str, tweet_id: str,
                                  label: str = "") -> tuple:
    """Runs the full chain and returns (tweet, service) — tweet normalized
    to the FxTwitter "tweet" shape, service = the winner's name (for
    logging), or (None, None) when every service fails. Each service is
    soft-timeout bounded; any failure just moves to the next in the chain.
    (The fetchers are referenced by name per call, so tests can monkeypatch
    them on this module.)"""
    fetchers = (
        ("fxtwitter", _fetch_fxtwitter),
        ("fixupx", _fetch_fixupx),
        ("vxtwitter", _fetch_vxtwitter),
        ("twitterez", _fetch_twitterez),
    )
    for name, fetch in fetchers:
        try:
            tweet = await fetch(session, screen_name, tweet_id, label)
        except Exception as e:
            logging.info(f"[{label or tweet_id}] {name} error: {e}")
            tweet = None
        if tweet:
            if name != "fxtwitter":
                logging.info(f"[{label or tweet_id}] tweet data via {name} (fallback).")
            return tweet, name
    return None, None
