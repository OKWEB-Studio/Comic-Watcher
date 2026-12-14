"""
One-off history download. Many comic news sites run WordPress, which lets us page
through their posts by date, so we can collect up to a year of back-catalogue.
It's resumable: progress is saved, and if it runs out of time you just run it again.

Sites that aren't WordPress (or that block us) can't be backfilled this way. They
still fill up going forward from their normal feeds.
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from images import tidy
from store import Store, clean_text, norm_link

# Source name must match the name used in FEEDS in watcher.py
WP_SOURCES = {
    "Bleeding Cool": "https://bleedingcool.com",
    "Downthetubes (UK comics)": "https://downthetubes.net",
    "Comics Beat": "https://www.comicsbeat.com",
    "AIPT": "https://aiptcomics.com",
    "ComicsAlliance": "https://comicsalliance.com",
    "Smash Pages": "https://smashpages.net",
    "2000 AD": "https://2000ad.com",
}

PER_PAGE = 100
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def _get_json(url: str, tries: int = 4):
    """GET a URL and return parsed JSON. Raises HTTPError on 4xx/5xx after retries."""
    delay = 3
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.loads(resp.read().decode("utf-8", "ignore"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                wait = int(e.headers.get("Retry-After", delay)) if e.headers else delay
                time.sleep(min(wait, 60))
                delay *= 2
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < tries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise


def _to_record(post: dict, source: str):
    link = norm_link(post.get("link", ""))
    gmt = post.get("date_gmt") or post.get("date")
    if not link or not gmt:
        return None
    try:
        ts = int(datetime.fromisoformat(gmt).replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        return None
    rec = {
        "t": clean_text((post.get("title") or {}).get("rendered", ""), 300),
        "u": link,
        "s": source,
        "d": ts,
        "x": clean_text((post.get("excerpt") or {}).get("rendered", ""), 220),
    }
    img = tidy(post.get("jetpack_featured_media_url") or "")
    if not img:
        media = ((post.get("_embedded") or {}).get("wp:featuredmedia") or [{}])[0] or {}
        img = tidy(media.get("source_url", "")) if isinstance(media, dict) else ""
    if img:
        rec["i"] = img
    return rec


def run_backfill(store: Store, days: int = 365, minutes: int = 120) -> None:
    deadline = time.time() + minutes * 60
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
    state = store.load_state()
    progress = state.setdefault("backfill", {})

    for source, base in WP_SOURCES.items():
        info = progress.setdefault(source, {})
        if info.get("done"):
            print(f"[backfill] {source}: already complete")
            continue

        before = info.get("oldest")  # site-local time of the oldest post fetched so far
        added = pages = 0
        print(f"[backfill] {source}: starting" + (f" (resuming from {before})" if before else ""))

        while True:
            if time.time() > deadline:
                print(f"[backfill] time budget used up; run it again to continue ({source}: +{added})")
                store.save_state(state)
                store.save()
                return
            params = {
                "per_page": PER_PAGE, "after": cutoff, "order": "desc", "orderby": "date",
                "_fields": "date,date_gmt,link,title,excerpt,jetpack_featured_media_url,_links,_embedded",
                "_embed": "wp:featuredmedia",
            }
            if before:
                params["before"] = before
            url = f"{base}/wp-json/wp/v2/posts?{urllib.parse.urlencode(params)}"
            try:
                posts = _get_json(url)
            except urllib.error.HTTPError as e:
                if e.code == 400:  # ran past the last page
                    info["done"] = True
                else:
                    print(f"[backfill] {source}: HTTP {e.code}, skipping for now")
                break
            except Exception as e:
                print(f"[backfill] {source}: failed ({e}), skipping for now")
                break

            if not isinstance(posts, list) or not posts:
                info["done"] = True
                break

            for post in posts:
                rec = _to_record(post, source)
                if rec and store.add(rec):
                    added += 1
            pages += 1
            before = posts[-1].get("date") or before
            info["oldest"] = before

            if len(posts) < PER_PAGE:
                info["done"] = True
                break
            if pages % 15 == 0:  # save progress as we go
                store.save_state(state)
                store.save()
                print(f"[backfill] {source}: {added} stories so far (back to {before})")
            time.sleep(0.5)

        print(f"[backfill] {source}: +{added} stories" + (" (complete)" if info.get("done") else ""))
        store.save_state(state)
        store.save()
