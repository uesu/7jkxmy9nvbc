import json, os, pathlib

def env(k, d):
    return os.environ.get(k) or d

def load(name):
    p = pathlib.Path(name)
    if not p.exists():
        return {}, "missing"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"error": f"malformed_json: {type(exc).__name__}"}, "unreadable or malformed"
    return (d, "read") if isinstance(d, dict) else ({"error": "wrong_shape"}, "invalid shape")

def v(k, d="unavailable"):
    val = data.get(k)
    return str(val) if val is not None else d

def dstr(val):
    return ", ".join(f"{k}: {val[k]}" for k in sorted(val)) if isinstance(val, dict) and val else "none"

def line(label, key):
    print(f"- {label}: {v(key)}")

def cell(value):
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", "<br>")

def table(headers, rows):
    print("| " + " | ".join(cell(h) for h in headers) + " |")
    print("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        print("| " + " | ".join(cell(x) for x in row) + " |")

def num(val, tail):
    return f"{val}{tail}" if isinstance(val, (int, float)) else "unavailable"

data, result_status = load("reddit_run_result.json")
run_status = ("completed" if data.get("completed") is True else
              "incomplete" if data.get("completed") is False else "unavailable")
execution = ("dry run — no live delivery/persistence" if data.get("dry_run") is True
             else "live" if data.get("dry_run") is False else "unavailable")
print("## Reddit Feed Monitor — run summary")
print()
table(("Run", "Value"), [
    ("Result", env("JOB_STATUS", "unavailable")),
    ("Run status", run_status + " (" + execution + ")"),
    ("Monitor runtime", env("RUNTIME", "unavailable")),
    ("Run-result record", result_status),
    ("Repository persistence", env("CACHE_RESULT", "not-reached")),
    ("Local persistence", v("persistence_status")),
])
if data.get("error"):
    print("\n**Error:** " + cell(data["error"]))
if data.get("persistence_status") == "skipped_dry_run":
    print("\nDry-run: no local cache write (as intended).")
if data.get("settings_line"):
    print("\n" + data["settings_line"])
print()
print("### Feed")
relay = data.get("combined_fetch_status") == "relay"
if data.get("subreddits_represented") is not None:
    coverage = f"{v('subreddits_represented')} of {v('subreddits_configured')} configured"
else:
    coverage = f"{v('combined_subreddits_covered')} of {v('subreddits_configured')} configured"
table(("Measure", "Value"), [
    ("Listing source", "Devvit relay" if relay else "Combined Reddit feed"),
    ("Entries", v("combined_entries")),
    ("Subreddit coverage", coverage),
    ("Fetch status", v("combined_fetch_status")),
])
probe = data.get("json_probe_by_status")
if isinstance(probe, dict) and probe:
    print(f"- FULL MODE post-JSON probe: {dstr(probe)}")
    if any(str(k).startswith("http_") or k == "error" for k in probe):
        print("  - native mode this run: cards came from RSS + proxy media "
              "(no Reddit JSON body/comments).")
if data.get("arctic_candidates") is not None:
    line("Arctic candidates", "arctic_candidates")
if data.get("arctic_requests"):
    print(f"- Archive requests: {v('arctic_requests')} (retried {v('arctic_retries')}, failed {v('arctic_failures')})")
subs = data.get("feed_subreddits_with_entries")
if isinstance(subs, dict) and subs:
    print("\n**Feed entries by subreddit:**")
    table(("Subreddit", "Entries"), sorted(subs.items()))
missing = data.get("feed_subreddits_missing")
if isinstance(missing, list) and relay:
    print("- Subreddits with no new post in the relay window: "
          + (", ".join(str(x) for x in missing) if missing else "none") + " (quiet, not missing; no archive attempt)")
elif isinstance(missing, list):
    print("- Subreddits missing from the combined feed: "
          + (", ".join(str(x) for x in missing) + " (archive attempt below)" if missing else "none"))
arc = data.get("arctic_by_sub")
if isinstance(arc, dict) and arc:
    st = {k: (x if isinstance(x, dict) else {}) for k, x in arc.items()}
    def count(status):
        return sum(1 for x in st.values() if x.get("status") == status)
    print(f"- Archive coverage: {len(st)} subreddit(s) without RSS news tried — "
          f"{count('posts')} with posts, {count('empty')} empty (nothing inside the "
          f"posting window), {count('failed')} failed, {count('circuit_open')} skipped (circuit open)")
    print("\n**Archive coverage by subreddit:**")
    table(("Subreddit", "Status", "Posts"), [
        (k, x.get("status") or "unknown",
         x.get("posts", "—") if x.get("status") == "posts" else "—")
        for k, x in sorted(st.items())])
    if count("failed") or count("circuit_open"):
        print("  - WARNING: an archive lookup did not answer, so coverage for that "
              "subreddit is unconfirmed this run.")
print()
print("### Posts")
post_rows = [
    ("Unposted candidates considered", v("unposted_candidates_considered")),
    ("Candidates entering processing", v("candidates_entering_processing")),
    ("Delivered posts", v("delivered")),
    ("Failed deliveries", v("failed_delivery")),
]
if "dry_run_would_deliver" in data:
    post_rows.append(("Dry-run would-deliver", v("dry_run_would_deliver")))
table(("Measure", "Count"), post_rows)
deliveries = [item for item in (data.get("delivered_posts") or [])
              if isinstance(item, dict)]
if deliveries:
    print("\n**Delivered items (up to 10):**")
    table(("Post", "Media", "Mode", "Items", "Latency", "Prior hold"), [
        (item.get("key", "unavailable"), item.get("media", "unavailable"),
         item.get("mode", "unavailable"), item.get("items", "unavailable"),
         num(round(item["latency_seconds"] / 60, 1), " min")
         if isinstance(item.get("latency_seconds"), (int, float)) else "unavailable",
         (str(item.get("held_reason")) + " · "
          + num(item.get("held_minutes"), " min")) if item.get("held_reason") else "—")
        for item in deliveries[:10]])
print()
print("### Skipped and deferred")
line("Held posts Reddit listed again (relay restore)" if relay else "Held posts restored",
     "relay_restores")
line("Held posts the archive re-read clean (archive restore)", "arctic_restores")
for r in ((data.get("relay_restore_keys") or []) + (data.get("arctic_restore_keys") or []))[:10]:
    if isinstance(r, dict) and r.get("key"):
        print(f"  - restored: {r.get('key')} — held as '{str(r.get('held_reason') or '?')[:40]}' "
              f"for {num(r.get('held_minutes'), ' min')}")
line("Known-rejected candidates (held earlier; no newer listing)" if relay
     else "Known-rejected archive candidates", "known_pending_suppressed")
if data.get("known_pending_by_reason"):
    print(f"  - by reason: {dstr(data['known_pending_by_reason'])}")
keys = data.get("known_pending_keys")
if isinstance(keys, list) and keys:
    names = [str(k.get("key")) for k in keys if isinstance(k, dict)][:10]
    total = data.get("known_pending_suppressed")
    extra = int(total) - len(names) if isinstance(total, int) and total > len(names) else 0
    print("  - keys: " + ", ".join(names) + (f" … {extra} more" if extra else ""))
line("Retry backoff", "retry_backoff")
if data.get("retry_backoff_by_reason"):
    print(f"  - by reason: {dstr(data['retry_backoff_by_reason'])}")
line("Fresh-age hold", "fresh_hold")
fresh = data.get("fresh_hold_keys")
if isinstance(fresh, list) and fresh:
    shown = 0
    for f in fresh[:10]:
        if not isinstance(f, dict):
            continue
        floor = f.get("floor_seconds")
        print(f"  - waiting: {f.get('key')} — {num(f.get('age_seconds'), ' s old')}"
              + (f" (floor {int(floor)} s)" if isinstance(floor, (int, float)) else ""))
        shown += 1
    total = data.get("fresh_hold")
    if isinstance(total, int) and total > shown:
        print(f"  - … {total - shown} more waiting post(s) not shown")
line("Newly rejected removed/deleted", "newly_rejected_removed")
if data.get("newly_rejected_by_reason"):
    print(f"  - by reason: {dstr(data['newly_rejected_by_reason'])}")
line("Liveness not verified", "liveness_not_verified")
if data.get("liveness_by_reason"):
    print(f"  - by reason: {dstr(data['liveness_by_reason'])}")
held = data.get("hold_keys")
if isinstance(held, list) and held:
    shown = 0
    for h in held[:10]:
        if not isinstance(h, dict):
            continue
        detail = str(h.get("detail") or "")[:120]
        print(f"  - held: {h.get('key')} — '{h.get('reason')}' "
              f"({h.get('gate')}, source={h.get('source')})"
              + (f": {detail}" if detail else ""))
        shown += 1
    total = data.get("liveness_not_verified")
    if isinstance(total, int) and total > shown:
        print(f"  - … {total - shown} more held post(s) not shown")
line("Stale-snapshot overrides", "stale_snapshot_overrides")
for s in (data.get("stale_snapshot_keys") or [])[:10]:
    if isinstance(s, dict) and s.get("key"):
        print(f"  - overridden: {s.get('key')} — archive said "
              f"'{str(s.get('archive_reason') or '')[:60]}', listed "
              f"{num(s.get('rss_seen'), '')} run(s) in Reddit's own feed")
line("Held posts re-probed", "reclaim_checked")
if data.get("reclaim_checked"):
    print(f"  - re-admitted: {num(data.get('reclaim_clean'), '')} | "
          f"still removed: {num(data.get('reclaim_held'), '')}")
for r in (data.get("reclaim_keys") or [])[:10]:
    if isinstance(r, dict) and r.get("key"):
        print(f"  - probe: {r.get('key')} — {str(r.get('outcome') or '?')[:60]}")
for label, key in (("Media-wait", "media_wait"), ("Partial-gallery", "partial_gallery"),
                   ("Flood-cap dropped", "flood_cap_dropped"),
                   ("Dedup skipped in run", "dedup_skipped_in_run"),
                   ("Other skipped", "other_skipped")):
    line(label, key)
if data.get("other_by_reason"):
    print(f"  - by reason: {dstr(data['other_by_reason'])}")
if data.get("dedup_cache_size") is not None:
    text = f"- Dedup cache: {data['dedup_cache_size']} key(s)"
    dropped = data.get("dedup_cache_dropped")
    if isinstance(dropped, int) and dropped > 0:
        text += f", {dropped} least-recently-seen key(s) evicted this run"
    relisted_dropped = data.get("dedup_cache_relisted_dropped")
    if isinstance(relisted_dropped, int) and relisted_dropped > 0:
        text += (f", {relisted_dropped} key(s) STILL LISTED could not be kept "
                 f"(raise MAX_CACHE_SIZE_PER_SUB)")
    hot = data.get("dedup_cache_hot")
    if isinstance(hot, dict) and hot:
        text += f" (hot: {dstr(hot)})"
    print(text)
print()
print("### Liveness")
enabled = data.get("liveness_probe_enabled")
if enabled is None:
    print("- Probe: unavailable (no run-result record)")
elif enabled is False:
    print("- Probe: disabled (REDDIT_LIVENESS_PROBE=0)")
else:
    print("- Probe: enabled (" + ("strict" if data.get("liveness_probe_strict")
                                 else "lenient — holds only on positive evidence") + ")")
    line("Verified live", "liveness_probe_live")
    line("Held as removed/queued", "liveness_probe_removed")
    if data.get("liveness_probe_by_reason"):
        print(f"  - by reason: {dstr(data['liveness_probe_by_reason'])}")
    line("Unverified (posted)", "liveness_probe_unverified")
    if data.get("liveness_probe_by_source"):
        print("- Evidence source (all verdicts): "
              + dstr(data["liveness_probe_by_source"]))
    line("Probe skipped", "liveness_probe_skipped")
print()
print("### Providers and media")
warm = data.get("proxy_warmup_status", "unavailable")
services = data.get("proxy_warmup_services")
if warm == "ok" and isinstance(services, dict):
    warm += " (" + ", ".join(f"{k}: {'ok' if s.get('ok') else 'down'}"
                             for k, s in sorted(services.items())) + ")"
print(f"- Proxy warmup: {warm}")
print(f"- Video quality mode: {data.get('video_quality', 'unavailable')}")
reach = data.get("redlib_reach")
if not reach:
    log = pathlib.Path("monitor.log")
    if log.exists():
        try:
            for entry in reversed(log.read_text(encoding="utf-8", errors="ignore").splitlines()):
                if "REDLIB-REACH:" in entry:
                    reach = "REDLIB-REACH: " + entry.split("REDLIB-REACH:", 1)[1].strip()
                    break
        except Exception:
            pass
if isinstance(reach, str) and reach.strip():
    text = reach.strip()
    if text.upper().startswith("REDLIB-REACH:"):
        text = text.split(":", 1)[1].strip()
    print(f"- Instances (REDLIB-REACH): {text}")
elif data.get("redlib_instances_configured") is not None:
    print(f"- Instances (REDLIB-REACH): not probed this run "
          f"({data['redlib_instances_configured']} Redlib instance(s) configured)")
probed = data.get("redlib_reach_probed")
if isinstance(probed, int) and probed > 0 and data.get("redlib_reach_answered") == 0:
    print("  - WARNING: no Redlib mirror answered this run — page-based checks "
          "(gallery enrichment, removal comments) were unavailable; the liveness "
          "probe used the archive instead.")
via = data.get("media_resolved_via_provider")
if isinstance(via, dict) and via:
    print(f"- Media resolved via provider: {dstr(via)}")
elif data.get("unposted_candidates_considered") == 0:
    print("- Media resolved via provider: none (no candidates)")
endpoint = data.get("final_media_endpoint_category")
if isinstance(endpoint, dict) and endpoint:
    print(f"- Final media endpoint: {dstr(endpoint)}")
kinds = data.get("final_card_media_kind_counts")
if isinstance(kinds, dict) and kinds:
    print(f"- Final card media: kind={dstr(kinds)}, "
          f"tiles={data.get('final_card_media_tile_total', 'unavailable')}")
else:
    providers = data.get("selected_media_providers") or data.get("media_provider_counts")
    if isinstance(providers, dict) and providers:
        print(f"- Selected media provider: {dstr(providers)}")
    elif data.get("unposted_candidates_considered") == 0:
        print("- Final card media: none (no candidates)")
quality = data.get("optional_quality_candidate_result")
if isinstance(quality, dict) and quality:
    print(f"- Optional quality candidate: {dstr(quality)}")
elif data.get("quality_upgrades_accepted") is not None or data.get("quality_fallbacks"):
    if data.get("quality_upgrades_accepted") is not None:
        print(f"- Quality upgrades accepted: {data['quality_upgrades_accepted']}")
    if data.get("quality_fallbacks"):
        print(f"- Quality fallbacks (base retained): {data['quality_fallbacks']}")
        if data.get("quality_fallback_reasons"):
            print(f"  - by reason: {dstr(data['quality_fallback_reasons'])}")
elif data.get("delivered"):
    print("- Quality fallbacks (base retained): 0")
if data.get("validated_base_retained"):
    print(f"- Validated base retained: {data['validated_base_retained']}")
if data.get("terminal_media_fallbacks"):
    print(f"- Terminal media fallback (proxy -> native): {data['terminal_media_fallbacks']}")
heal = (data.get("heal_queued", 0), data.get("heal_edit_performed", 0),
        data.get("heal_skipped_after_revalidation", 0))
carry = tuple(data.get(k, 0) for k in (
    "heal_carry_checked", "heal_carry_resolved", "heal_carry_patch_accepted",
    "heal_carry_pending", "heal_carry_expired", "heal_carry_dropped"))
# Link-video (Bilibili / Streamable) tile repair: its own counters, printed only
# when it did something, so an ordinary run's summary line stays byte-identical.
link_video = tuple(data.get(k, 0) for k in (
    "heal_link_video_queued", "heal_link_video_patched", "heal_link_video_resolved",
    "heal_link_video_carry_pending"))
if any(heal) or any(carry) or any(link_video):
    print(f"- Heal: queued={heal[0]}, patch_accepted={heal[1] + carry[2]}, "
          f"resolved_before_patch={heal[2]}; carry={carry[0]} checked/"
          f"{carry[1]} resolved/{carry[2]} PATCH/{carry[3]} pending/"
          f"{carry[4]} expired/{carry[5]} dropped")
    if any(link_video):
        print(f"  - Link-video tile repair: queued={link_video[0]}, PATCH={link_video[1]}, "
              f"resolved={link_video[2]}, still pending={link_video[3]}")
    print("  - A Discord PATCH response does not confirm client playback; carry GETs observe later metadata.")
elif data.get("delivered"):
    print("- Heal: queued=0, patch_accepted=0, resolved_before_patch=0, "
          "carry=0 checked/0 pending (no unresolved evidence)")
fallback = data.get("fallback_status")
if fallback == "not_attempted":
    print("- Feed fallback: not attempted (" + ("relay is the listing" if relay else "combined succeeded") + ")")
elif fallback in ("ok", "partial", "all_failed"):
    print(f"- Feed fallback: {fallback} ({v('fallback_entries')} entries, "
          f"{v('fallback_subreddits_covered')} subreddits)")
elif fallback is not None:
    print(f"- Feed fallback: {v('fallback_status')}")
print("- Note: warmup/HTTP validation/'chain complete' do not prove audio "
      "inclusion; per-candidate detail stays in monitor.log")
print()
print("Counts are local observations, not a visibility or end-to-end audit.")
print("Summary source: reddit_run_result.json + monitor.log; no additional network requests.")
