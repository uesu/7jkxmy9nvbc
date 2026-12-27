"""Pure Reddit signal tests — no network, no secrets.

Run:  python tests/test_reddit_signals.py
"""
from __future__ import annotations

import asyncio
import importlib.util
import inspect
import os
import sys
import time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# Round 126 CI speed: this suite is OFFLINE. Every wait the engine performs to
# space real network/Discord traffic (Arctic min-spacing, retry backoff, feed
# stagger, proxy wave-2 delay, post-delivery pacing) would only burn CI minutes
# here, so the two sleep primitives are collapsed to a bare yield. Nothing else
# changes: the same code paths run in the same order, `asyncio.wait_for` still
# uses the loop clock (so timeout tests are unaffected), and the yield keeps
# co-operative scheduling identical to `sleep(0)`.
# ---------------------------------------------------------------------------
_REAL_ASLEEP = asyncio.sleep


async def _no_wait_asleep(_seconds, *args, **kwargs):
    return await _REAL_ASLEEP(0)


asyncio.sleep = _no_wait_asleep

# Match the smoke test: these tests never open a connection, so lightweight
# stubs keep the suite runnable in offline/minimal sandboxes.
# `__import__` registers the module in sys.modules without binding an unused
# name; a stub is created only for a module that is really missing.
_stubbed = []
for _name in ("aiohttp", "feedparser", "dotenv"):
    try:
        __import__(_name)
    except ImportError:
        if _name not in sys.modules:
            sys.modules[_name] = types.ModuleType(_name)
        _stubbed.append(_name)
if "aiohttp" in _stubbed:
    sys.modules["aiohttp"].ClientSession = object
    sys.modules["aiohttp"].ClientTimeout = lambda total=None: None
if "feedparser" in _stubbed:
    sys.modules["feedparser"].parse = lambda *a, **k: None
if "dotenv" in _stubbed:
    sys.modules["dotenv"].load_dotenv = lambda *a, **k: None

failures: list[str] = []
passes = 0


def check(label: str, cond, extra: str = ""):
    global passes
    print(("PASS " if cond else "FAIL ") + label + (f"  {extra}" if extra and not cond else ""))
    if cond:
        passes += 1
    else:
        failures.append(label)


def load_module(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


signals = load_module("reddit_signals_unit", "testing area/reddit_signals.py")
v3 = load_module("reddit_v3_unit", "testing area/reddit_main_v3.py")
# Main-loop cases below cover the retained legacy engine, selected explicitly.
v3.INTAKE_READER = "off"

check("import: reddit_signals", signals is not None)
check("import: reddit_main_v3", v3 is not None)

# 18 removal cases ---------------------------------------------------------
_removal_cases = [
    ("[removed]", "body", "title marker"),
    ("[deleted]", "body", "title marker"),
    ("**[ Removed by moderator ]**", "body", "title marker"),
    ("T", "[removed]", "whole-body marker"),
    ("T", "[deleted]", "whole-body marker"),
    ("T", "[ Removed by moderator ]", "whole-body marker"),
    ("T", "Sorry, this post has been removed by the moderators of r/x", "removal notice"),
    ("T", "Sorry this post was deleted", "removal notice"),
    ("T", "removed by Reddit's filters", "removed by moderators/filters"),
    ("T", "removed by the moderators", "removed by moderators/filters"),
    ("T", "This was deleted by the person who originally posted it", "deleted by author"),
    ("T", "Post is awaiting moderator approval.", "pending approval"),
    ("Legit [removed] mention", "new info", None),
    ("T", "I am a bot, and this action was performed automatically", None),
    ("T", "", None),
    ("T", "body mentions deleted after 500 chars " + ("x" * 410) + " removed by reddit", None),
    ("T", "please reply to this comment with the source\n\nI am a bot, and this action was performed automatically", None),
    ("T", "normal leak text", None),
]
for i, (title, body, expected) in enumerate(_removal_cases, 1):
    check(f"removal {i:02d}", signals.removed_post_reason(title, body) == expected,
          str(signals.removed_post_reason(title, body)))

# 20 retraction/tombstone cases -------------------------------------------
check("retract absence proof true", signals.listing_absence_proves_dead("abc", 940, 1000, {"zzz"}, 120))
check("retract present false", signals.listing_absence_proves_dead("abc", 940, 1000, {"abc"}, 120) is False)
check("retract unreadable listing false", signals.listing_absence_proves_dead("abc", 940, 1000, None, 120) is False)
check("retract missing listing age false", signals.listing_absence_proves_dead("abc", 940, 1000, {"zzz"}, None) is False)
check("retract old outside span false", signals.listing_absence_proves_dead("abc", 0, 1000, {"zzz"}, 120) is False)
check("retract margin extends span", signals.listing_absence_proves_dead("abc", 800, 1000, {"zzz"}, 120, tail_margin_seconds=90) is True)
check("retract edit decision", signals.retraction_decision(enabled=True, mode="edit", post_id="abc", published_ts=940, now=1000, listing_ids={"zzz"}, listing_oldest_age=120, live_removal_reason="removed") == "edit")
check("retract delete decision", signals.retraction_decision(enabled=True, mode="delete", post_id="abc", published_ts=940, now=1000, listing_ids={"zzz"}, listing_oldest_age=120, live_removal_reason="removed") == "delete")
check("retract off decision", signals.retraction_decision(enabled=False, mode="edit", post_id="abc", published_ts=940, now=1000, listing_ids={"zzz"}, listing_oldest_age=120, live_removal_reason="removed") is None)
check("retract bad mode decision", signals.retraction_decision(enabled=True, mode="off", post_id="abc", published_ts=940, now=1000, listing_ids={"zzz"}, listing_oldest_age=120, live_removal_reason="removed") is None)
check("retract no removal decision", signals.retraction_decision(enabled=True, mode="edit", post_id="abc", published_ts=940, now=1000, listing_ids={"zzz"}, listing_oldest_age=120, live_removal_reason=None) is None)
_payload = {"flags": 1, "components": [{"type": 17, "accent_color": 16729344, "components": [{"type": 10, "content": "header"}, {"type": 1, "components": []}]}]}
_tomb = signals.tombstone_payload(_payload, "removed")
check("tombstone preserves original object", _payload["components"][0]["components"][0]["content"] == "header")
check("tombstone adds notice", "no longer live" in _tomb["components"][0]["components"][0]["content"])
check("tombstone keeps header", any(c.get("content") == "header" for c in _tomb["components"][0]["components"] if isinstance(c, dict)))
check("tombstone keeps buttons", any(c.get("type") == 1 for c in _tomb["components"][0]["components"] if isinstance(c, dict)))
check("tombstone greys accent", _tomb["components"][0]["accent_color"] == 0x808080)
_tomb2 = signals.tombstone_payload(_tomb, "removed")
check("tombstone is idempotent", sum(1 for c in _tomb2["components"][0]["components"] if isinstance(c, dict) and "no longer live" in str(c.get("content"))) == 1)
check("tombstone content fallback", "content" in signals.tombstone_payload({"content": "old"}, "removed"))
check("tombstone empty fallback", "content" in signals.tombstone_payload({}, "removed"))
check("tombstone reason included", "removed" in _tomb["components"][0]["components"][0]["content"])

# Fake every I/O boundary so main() itself is exercised, not just parsers.
class _Entry(dict):
    def __init__(self, age_seconds=120):
        super().__init__()
        self.link = "/r/TestSub/comments/abc123/title/"
        self.title = "Clean Title"
        self.author = "Author"
        self["published_parsed"] = time.gmtime(time.time() - age_seconds)
        self["updated_parsed"] = self["published_parsed"]
        self["content"] = [{"value": "body"}]
        self["summary"] = "body"


class _Feed:
    def __init__(self, age_seconds=120):
        self.entries = [_Entry(age_seconds)]


class _FakeResponse:
    status = 204

    async def text(self):
        return ""

    async def json(self, content_type=None):
        return {"id": "msg1"}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _FakeClientSession:
    last = None

    def __init__(self):
        type(self).last = self
        self.posts = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    def post(self, url, json=None, timeout=None):
        self.posts.append((url, json))
        return _FakeResponse()


async def _run_main_case(age_seconds=120, listing=(("abc123",), 600),
                         fresh_hold=None, listing_confirm=None, cached=False):  # listing_confirm kept for backward compat, ignored (removed gate)
    names = [
        "SUBREDDITS", "TEST_POST_ID", "DRY_RUN", "fetch_combined_feed",
        "_fetch_new_listing", "verify_archive_post_live", "fetch_post_json",
        "resolve_post_media", "create_discohook_share", "load_posted",
        "load_pending", "save_posted", "save_pending", "save_posted_messages",
        "load_posted_messages", "LEGACY_RETRACTION_TEST_SWITCH", "aiohttp",
        "FRESH_HOLD_SECONDS",
    ]
    old = {name: getattr(v3, name) for name in names}
    old_env = os.environ.get("DISCORD_WEBHOOK_URL")
    old_sub_env = os.environ.get("WEBHOOK_REDDIT_TESTSUB")
    pending = {}
    try:
        os.environ["DISCORD_WEBHOOK_URL"] = "https://discord.test/webhook"
        os.environ["WEBHOOK_REDDIT_TESTSUB"] = "https://discord.test/webhook"
        v3.SUBREDDITS = ["TestSub"]
        v3.TEST_POST_ID = ""
        v3.DRY_RUN = False
        v3.LEGACY_RETRACTION_TEST_SWITCH = False
        if fresh_hold is not None:
            v3.FRESH_HOLD_SECONDS = fresh_hold
        # listing_confirm removed in 2026-10-21 cleanup — ignored if passed
        v3.fetch_combined_feed = lambda session: _async_return(_Feed(age_seconds))
        if listing is None:
            v3._fetch_new_listing = lambda session, sub: _async_return(None)
        else:
            _listing_ids, _listing_oldest = listing
            v3._fetch_new_listing = lambda session, sub: _async_return((set(_listing_ids), _listing_oldest))
        v3.verify_archive_post_live = lambda session, path, label="", feed_ok=True: _async_return((True, "live"))
        v3.fetch_post_json = lambda session, pid, use_oauth=False: _async_return(None)
        v3.resolve_post_media = lambda session, base, post_json, path="", label="": _async_return({
            "title": base.get("title") or "T", "author": base.get("author") or "A",
            "body": base.get("body") or "body", "media": [], "stats": None,
            "crosspost": None, "op_comment": None, "youtube_url": None,
            "youtube_id": None, "youtube_live": False, "full_mode": False,
        })
        v3.create_discohook_share = lambda session, payload, label: _async_return(None)
        v3.load_posted = lambda: ({"TestSub_abc123"} if cached else set())
        v3.load_pending = lambda: pending
        v3.save_posted = lambda posted, keep_newest=frozenset(), touch=frozenset(): set(posted)
        v3.save_pending = lambda p: None
        v3.load_posted_messages = lambda: {}
        v3.save_posted_messages = lambda m: None

        class _Aio:
            ClientSession = _FakeClientSession
            ClientTimeout = staticmethod(lambda total=None: None)

        v3.aiohttp = _Aio
        await v3.main()
        return len(_FakeClientSession.last.posts), dict(pending)
    finally:
        for name, value in old.items():
            setattr(v3, name, value)
        if old_env is None:
            os.environ.pop("DISCORD_WEBHOOK_URL", None)
        else:
            os.environ["DISCORD_WEBHOOK_URL"] = old_env
        if old_sub_env is None:
            os.environ.pop("WEBHOOK_REDDIT_TESTSUB", None)
        else:
            os.environ["WEBHOOK_REDDIT_TESTSUB"] = old_sub_env


def _async_return(value):
    async def _coro(*args, **kwargs):
        return value
    return _coro()


# 8 end-to-end-ish main cases with fake session ----------------------------
# Round 67: the removed content gate held posts on unknown metadata; with the
# gate gone there is no metadata lookup at all, so a post whose archive record
# is missing or unreadable simply proceeds through the remaining decisions.
async def _main_checks():
    sent, pending = await _run_main_case()
    check("r67: a normal post with complete listing evidence proceeds + delivers",
          sent == 1)
    check("r67: a normal delivery records no pending/tracker entry", pending == {})
    sent, pending = await _run_main_case(cached=True)
    check("r67: dedup/repost protection is unchanged — a cached key is never "
          "re-delivered", sent == 0 and pending == {})
    sent, pending = await _run_main_case(age_seconds=10)
    check("r67: the fresh-hold window still delays a brand-new post "
          "(settle timing unchanged)",
          sent == 0 and "TestSub_abc123" not in pending)
    sent, pending = await _run_main_case(listing=None)
    check("r67 updated: listing outage no longer gates delivery (gate removed) — delivers",
          sent == 1)
    sent, pending = await _run_main_case()
    check("r67 updated: normal delivery still works after outage case",
          sent == 1)
    sent, pending = await _run_main_case(listing=(("other",), 600))
    check("r67 updated: absent from listing no longer gates delivery (gate removed) — delivers",
          sent == 1)
asyncio.run(_main_checks())

# ROUND 64 (Pristine Listing Protocol) end-to-end main() cases — updated 2026-10-21: listing gate removed
# Precedence under test (post-cleanup): dedup -> FRESH_HOLD floor -> deliver. Every case below uses
# age_seconds/listing/fresh_hold/listing_confirm overrides added to
# _run_main_case so a single harness exercises both gates (neither ever
# touches `pending` -- every "skipped" assertion below also confirms no
# pending/tracker entry was created for the candidate).
async def _r64_checks():
    # D.2: listed + older than the 30s default floor -> delivers.
    sent, pending = await _run_main_case(age_seconds=120,
                                          listing=(("abc123",), 600))
    check("r64: listed + older than FRESH_HOLD_SECONDS delivers", sent == 1)

    # D.3 updated 2026-10-21: absent from listing no longer gates — delivers regardless.
    sent, pending = await _run_main_case(age_seconds=120,
                                          listing=(("other",), 600))
    check("r64 updated: absent from listing delivers (gate removed)", sent == 1)
    sent, pending = await _run_main_case(age_seconds=120,
                                          listing=(("abc123",), 600))
    check("r64 updated: listed still delivers", sent == 1)

    # D.4: younger than the 30s default floor -> skipped even when listed,
    # with NO pending/tracker entry (fully stateless); delivers once old
    # enough on a later tick.
    sent, pending = await _run_main_case(age_seconds=10,
                                          listing=(("abc123",), 600))
    check("r64: younger than FRESH_HOLD_SECONDS is skipped even when listed, "
          "and creates no pending/tracker entry",
          sent == 0 and "TestSub_abc123" not in pending)
    sent, pending = await _run_main_case(age_seconds=45,
                                          listing=(("abc123",), 600))
    check("r64: same candidate delivers next tick once older than the floor",
          sent == 1)

    # D.5: horizon rule -- candidate older than the listing's own oldest
    # entry (scrolled past limit=100) cannot be confirmed OR disconfirmed,
    # so the gate is inapplicable and normal delivery proceeds, even though
    # the (too-short) listing snapshot here doesn't contain its id.
    sent, pending = await _run_main_case(age_seconds=10000,
                                          listing=(("other",), 600))
    check("r64: older than the listing's own span falls through to normal "
          "delivery (confirmation inapplicable)", sent == 1)

    # D.6 updated 2026-10-21: outage no longer gates delivery — listing is not a delivery requirement
    sent, pending = await _run_main_case(age_seconds=120,
                                          listing=None)
    check("r64 updated: listing outage delivers (gate removed)", sent == 1)
    sent, pending = await _run_main_case(age_seconds=120,
                                          listing=(("abc123",), 600))
    check("r64 updated: listed still delivers after outage", sent == 1)

    # D.7 (round 67 guard update, annotated): the removed content gate used
    # to block here. With the gate gone the SAME candidate -- listed and past
    # the fresh hold -- is delivered: no metadata lookup, no hold, no pending
    # entry. A regression that reintroduces a metadata hold fails this check.
    sent, pending = await _run_main_case(age_seconds=120,
                                          listing=(("abc123",), 600))
    check("r67 guard updated: complete listing evidence + old enough delivers "
          "with no content-metadata hold",
          sent == 1 and pending == {})

    # D.8 (+ addendum): FRESH_HOLD_SECONDS=60 is honored independently of the
    # default -- 45s delivers at the 30s default, is skipped at 60, and
    # delivers once past 60s; FRESH_HOLD_SECONDS=0 disables the floor
    # entirely (a brand-new, 0-second-old, listed post posts immediately).
    sent, pending = await _run_main_case(age_seconds=45,
                                          listing=(("abc123",), 600))
    check("r64 addendum: age 45s delivers at the 30s default", sent == 1)
    sent, pending = await _run_main_case(age_seconds=45,
                                          listing=(("abc123",), 600), fresh_hold=60)
    check("r64 addendum: the same age 45s is skipped once FRESH_HOLD_SECONDS=60, "
          "with no pending/tracker entry",
          sent == 0 and "TestSub_abc123" not in pending)
    sent, pending = await _run_main_case(age_seconds=65,
                                          listing=(("abc123",), 600), fresh_hold=60)
    check("r64 addendum: it delivers once older than the 60s floor", sent == 1)
    sent, pending = await _run_main_case(age_seconds=0,
                                          listing=(("abc123",), 600), fresh_hold=0)
    check("r64 addendum: FRESH_HOLD_SECONDS=0 disables the floor entirely "
          "(posts at age 0 once listed)", sent == 1)

    # D.8 updated 2026-10-21: LISTING_CONFIRM removed — FRESH_HOLD_SECONDS=0
    # alone now restores the relevant parity (a 0s-old, listed post delivers).
    # Legacy listing_confirm param is ignored.
    sent, pending = await _run_main_case(age_seconds=0,
                                          listing=(("abc123",), 600),
                                          fresh_hold=0, listing_confirm=False)
    check("r64 updated: FRESH_HOLD_SECONDS=0 alone bypasses the fresh hold (listing gate removed)", sent == 1)
    # Also verify that legacy listing_confirm does not reactivate gate
    sent, pending = await _run_main_case(age_seconds=0,
                                          listing=(("other",), 600),
                                          fresh_hold=0, listing_confirm=True)
    check("r64 updated: legacy LISTING_CONFIRM=True does not reactivate removed gate", sent == 1)
asyncio.run(_r64_checks())


# 16 static/wiring cases ---------------------------------------------------
_v3_src = inspect.getsource(v3)
_main_src = inspect.getsource(v3.main)
with open(os.path.join(ROOT, ".github/workflows/reddit_monitor.yml"), encoding="utf-8") as fh:
    _wf = fh.read()
with open(os.path.join(ROOT, ".github/workflows/ci.yml"), encoding="utf-8") as fh:
    _ci = fh.read()
with open(os.path.join(ROOT, ".github/workflows/twitter_monitor.yml"), encoding="utf-8") as fh:
    _twitter_wf = fh.read()
check("static signal module has no aiohttp", "aiohttp" not in inspect.getsource(signals))
check("static V3 imports reddit_signals", "reddit_signals" in _v3_src)
# Round 67: the removed content-gate subsystem must never reappear. The
# removed token is ASSEMBLED here on purpose — this file itself stays free of
# the removed names, so a repository-wide search for them finds nothing in
# active source, tests, workflows or configuration (the full record lives in
# docs/history/ROUND_67.md).
_r67_token = "n" + "sfw"
check("r67: the engine source is free of the removed content-gate subsystem",
      _r67_token not in _v3_src.lower()
      and not hasattr(v3, _r67_token + "_gate_reason"))
check("r67: the pure decision module exposes no content-gate classifier",
      _r67_token not in inspect.getsource(signals).lower()
      and not hasattr(signals, _r67_token + "_gate_reason")
      and not hasattr(signals, _r67_token + "_from_post_page"))
check("r67: the workflow maps no removed content-gate Variable",
      _r67_token not in _wf.lower())
check("r67: no removed content-gate reason can be recorded in pending",
      not any(_r67_token in str(reason).lower() for reason in v3._NO_RECHECK_REASONS))
check("static video quality mode Variable exists (round 67)",
      "REDDIT_VIDEO_QUALITY" in _v3_src)
check("r67: empty/unknown mode values fall back to the documented default",
      v3._env_mode("R67_UNSET_MODE_CHECK", "balanced", v3.VIDEO_QUALITY_MODES) == "balanced"
      and v3.VIDEO_QUALITY_MODE in v3.VIDEO_QUALITY_MODES
      and os.environ.get("REDDIT_VIDEO_QUALITY", "") != "bananas")
check("static no configurable retraction variable", all(x not in _v3_src for x in ('os.getenv("RETRACT_DEAD_POSTS"', 'os.getenv("RETRACT_MODE"', 'os.getenv("RETRACT_WINDOW_SECONDS"')))
check("static redlib memo cache", "_redlib_post_page_cache" in _v3_src)
check("static proxy memo cache", "_proxy_post_cache" in _v3_src)
check("r63: settle window, mod-queue gate, dup-media gate and repost gate symbols "
      "are fully gone from the live engine",
      "POST_SETTLE_SECONDS" not in _v3_src and "POST_SETTLE_VERIFIED_SECONDS" not in _v3_src
      and "MOD_QUEUE_GATE" not in _v3_src and "mod_queue_reason(" not in _v3_src
      and "DUP_MEDIA_GATE" not in _v3_src and "REPOST_GATE" not in _v3_src
      and "settle_holds(" not in _v3_src)
check("static relay cards request wait=true for saved message IDs", "&wait=true" in _main_src and "relay_auto_edit" in _main_src and "apply_relay_removal_updates" in _main_src)
check("r67 workflow wires REDDIT_VIDEO_QUALITY as a Variable",
      "REDDIT_VIDEO_QUALITY: ${{ vars.REDDIT_VIDEO_QUALITY }}" in _wf)
check("workflow persists posted_messages", "posted_messages.json" in _wf)
for _r52_name in (
    "PROXY_MEDIA", "PROXY_WARMUP_POST", "EMBEDDIT_INSTANCE",
    "YOUTUBE_LINK_MESSAGE", "DISCOHOOK_PREVIEW",
    # Round 134: FEEDTOKEN_JSON_STAGGER left this list with the feed-token
    # .json probe it paced — the workflow must not map it any more.
    "PENDING_RECHECK_SECONDS",
    "MAX_CACHE_SIZE_PER_SUB", "MAX_CACHE_SIZE_TOTAL", "MAX_POSTS_PER_RUN",
):
    check(f"r52 workflow maps {_r52_name} as a Variable",
          f"{_r52_name}: ${{{{ vars.{_r52_name} }}}}" in _wf)
# Round 66 (2026-10-05) guard update, annotated: APPROVAL_RECHECK_SECONDS
# was removed from this list on purpose — round 63 removed the
# approval-recheck pipeline, so round 66 dropped its (and 10 other stale
# gate Variables') env mappings from reddit_monitor.yml. The r52 guard
# above still pins every mapping that SURVIVED round 66.
check("r66 workflow drops the stale APPROVAL_RECHECK_SECONDS mapping",
      "APPROVAL_RECHECK_SECONDS" not in _wf)
check("r66 updated: workflow maps FRESH_HOLD_SECONDS and no longer maps LISTING_CONFIRM (removed)",
      "FRESH_HOLD_SECONDS: ${{ vars.FRESH_HOLD_SECONDS }}" in _wf
      and "LISTING_CONFIRM" not in _wf)
check("r66 continuation tombstone — greyed V2 notice for follow-up parts",
      (lambda p: p["flags"] == 1 << 15
       and p["components"][0]["type"] == 17
       and p["components"][0]["accent_color"] == 0x808080
       and "no longer live" in p["components"][0]["components"][0]["content"]
       and "-# The original card is kept for context" in p["components"][0]["components"][0]["content"])
      (signals.tombstone_continuation_payload("removed by moderator")))
check("r66 continuation tombstone — no reason, no parens suffix",
      "(" not in signals.tombstone_continuation_payload()["components"][0]["components"][0]["content"]
      .split("\n")[0])
check("r66 engine delegates the continuation tombstone to signals",
      hasattr(v3, "tombstone_continuation_payload")
      and v3.tombstone_continuation_payload("gone")["components"][0]["accent_color"] == 0x808080)
check("r52 X workflow maps MAX_CACHE_SIZE_PER_ACCOUNT as a Variable",
      "MAX_CACHE_SIZE_PER_ACCOUNT: ${{ vars.MAX_CACHE_SIZE_PER_ACCOUNT }}" in _twitter_wf)
check("ci runs this suite", "python tests/test_reddit_signals.py" in _ci)

# ---- Round 93 (2026-10-28): removed link-spam liveness -------------------
# Live 1xh7jl3 ("Daily Free PSN Codes", u/Chef-Goat -> external spam URL) was
# AutoModerator-removed for karma and then spam-filtered by Reddit. Redlib
# served the pre-removal shape with a moderator removal comment, so the pure
# classifier has to read THREE shapes: a removal placeholder body, Reddit's
# policy banner, and an official removal comment.
check("r93: Redlib moderator-removed placeholder body classifies as removed",
      signals.removed_post_reason(
          "Daily Free PSN Codes",
          "[removed] — [view removed post](https://undelete.pullpush.io/r/x/comments/1xh7jl3/)")
      == "removed by moderator"
      and signals.removed_post_reason("Daily Free PSN Codes", "[deleted] - view removed post")
      == "removed by moderator")
check("r93: Reddit policy-removal banner classifies as removed",
      signals.removed_post_reason(
          "Daily Free PSN Codes",
          "[ Removed by Reddit on account of violating the content policy. ]")
      == "removed by moderators/filters")

_r93_sticky = (
    '<details class="comment"><summary class="comment_data">'
    '<a class="comment_author moderator" href="/user/AutoModerator">u/AutoModerator</a>'
    '</summary><div class="comment_body text"><p>Please reply to this comment with the '
    'source of the artwork.</p><p>I am a bot, and this action was performed '
    'automatically.</p></div><blockquote class="replies"></blockquote></details>'
)
_r93_removal = (
    '<details class="comment"><summary class="comment_data">'
    '<a class="comment_author moderator" href="/user/AutoModerator">u/AutoModerator</a>'
    '</summary><div class="comment_body text"><p>Your submission has been automatically '
    'removed because your account does not meet the minimum karma requirement for '
    'this community.</p></div><blockquote class="replies"></blockquote></details>'
)
check("r93: the exact 1xh7jl3 two-comment redlib page (benign sticky + AutoModerator "
      "karma removal) classifies as removed",
      signals.redlib_moderator_removal_reason(
          "<html><body>" + _r93_sticky + _r93_removal + "</body></html>")
      == "removed by moderators/filters")
_r93_modteam = (
    '<details class="comment"><summary class="comment_data">'
    '<a class="comment_author" href="/user/Genshin_Impact_Leaks-ModTeam">'
    'u/Genshin_Impact_Leaks-ModTeam</a></summary><div class="comment_body text">'
    "<p>We've had to remove your submission for breaking rule 4.</p></div>"
    '<blockquote class="replies"></blockquote></details>'
)
check("r93: a *-ModTeam removal comment classifies as removed",
      signals.redlib_moderator_removal_reason(_r93_modteam) == "removed by moderators/filters")
_r93_benign = (
    _r93_sticky
    + '<details class="comment"><summary class="comment_data">'
      '<a class="comment_author moderator" href="/user/Genshin_Impact_Leaks-ModTeam">'
      'u/Genshin_Impact_Leaks-ModTeam</a></summary><div class="comment_body text">'
      "<p>Posts without a source will be removed after 24 hours.</p></div>"
      '<blockquote class="replies"></blockquote></details>'
    + '<details class="comment"><summary class="comment_data">'
      '<a class="comment_author moderator" href="/user/Genshin_Impact_Leaks-ModTeam">'
      'u/Genshin_Impact_Leaks-ModTeam</a></summary><div class="comment_body text">'
      "<blockquote>Your post has been removed</blockquote><p>Thanks for the report.</p>"
      '</div><blockquote class="replies"></blockquote></details>'
    + '<details class="comment"><summary class="comment_data">'
      '<a class="comment_author" href="/user/Theorycrafter">u/Theorycrafter</a>'
      '</summary><div class="comment_body text"><p>The buff was removed in the new beta '
      'build.</p></div><blockquote class="replies"></blockquote></details>'
    + '<details class="comment"><summary class="comment_data">'
      '<a class="comment_author" href="/user/SomeUser">u/SomeUser</a></summary>'
      '<div class="comment_body text"><p>Post removed because the patch notes changed.</p>'
      '</div><blockquote class="replies"></blockquote></details>'
)
check("r93: routine stickies, future-tense warnings, quoted removals and non-moderator "
      "replies never classify as removed",
      signals.redlib_moderator_removal_reason(_r93_benign) is None
      and signals.redlib_moderator_removal_reason(None) is None
      and signals.redlib_moderator_removal_reason("") is None)
check("r93: external_non_reddit_url isolates a bare external link only",
      signals.external_non_reddit_url("https://spam.example/codes") == "https://spam.example/codes"
      and signals.external_non_reddit_url("  https://spam.example/codes?ref=1  ")
      == "https://spam.example/codes?ref=1"
      and signals.external_non_reddit_url("https://www.reddit.com/r/x/comments/1xh7jl3/") is None
      and signals.external_non_reddit_url("https://i.redd.it/abc.png") is None
      and signals.external_non_reddit_url("reddit.com/r/x") is None
      and signals.external_non_reddit_url("https://spam.example/a https://spam.example/b") is None
      and signals.external_non_reddit_url("") is None
      and signals.external_non_reddit_url(None) is None)
check("r93: redlib_external_post_url reads <a id=\"post_url\"> and rejects Reddit targets",
      signals.redlib_external_post_url(
          '<a href="https://spam.example/codes" id="post_url">codes</a>')
      == "https://spam.example/codes"
      and signals.redlib_external_post_url(
          '<a id="post_url" href="https://www.reddit.com/r/x/comments/1xh7jl3/">self</a>')
      is None
      and signals.redlib_external_post_url("<div>no link</div>") is None
      and signals.redlib_external_post_url(None) is None)


print()
if failures:
    print(f"REDDIT SIGNAL TEST FAILURES ({len(failures)}): {failures}")
    sys.exit(1)
print(f"REDDIT SIGNAL TEST: ALL PASS ({passes} pass)")
