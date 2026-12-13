"""
Comic news watcher.
Checks RSS feeds for DC / Justice League news, signed editions, mystery bags etc.
and sends a push notification to your phone via ntfy.sh when something new matches.
"""

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

import feedparser  # pip install feedparser

# ---------------------------------------------------------------------------
# SETTINGS - edit these
# ---------------------------------------------------------------------------

# Your private ntfy topic. Make it long and random so nobody else can guess it.
# Set it as the NTFY_TOPIC secret in GitHub (see README), or paste it here to test.
PLACEHOLDER_TOPIC = "change-me-to-something-random"
NTFY_TOPIC = (os.environ.get("NTFY_TOPIC") or PLACEHOLDER_TOPIC).strip()

# Feeds to watch. Open each one in a browser once to check it still works,
# and add your favourite shops/blogs here.
FEEDS = {
    # --- Reddit (often first for signed editions and mystery bags) ---
    "Reddit r/DCcomics": "https://www.reddit.com/r/DCcomics/new/.rss",
    "Reddit r/comicbooks": "https://www.reddit.com/r/comicbooks/new/.rss",
    "Reddit r/comicbookcollecting": "https://www.reddit.com/r/comicbookcollecting/new/.rss",
    "Reddit r/ukcomics": "https://www.reddit.com/r/ukcomics/new/.rss",
    "Reddit search: Forbidden Planet": "https://www.reddit.com/search.rss?q=%22forbidden+planet%22&sort=new",
    "Reddit search: signed edition": "https://www.reddit.com/search.rss?q=%22signed+edition%22+DC&sort=new",
    "Reddit search: Justice League special": "https://www.reddit.com/search.rss?q=%22justice+league%22+special+edition&sort=new",
    # --- Comic news sites ---
    "Bleeding Cool": "https://bleedingcool.com/comics/feed/",
    "Bleeding Cool DC": "https://bleedingcool.com/comics/comics-publishers/dc-comics/feed/",
    "Bleeding Cool: Forbidden Planet": "https://bleedingcool.com/tag/forbidden-planet/feed/",
    "CBR": "https://www.cbr.com/feed/",
    "Comicbook.com": "https://comicbook.com/feed/",
    "Newsarama": "https://www.newsarama.com/feeds.xml",
    "Downthetubes (UK comics)": "https://downthetubes.net/feed/",
    "AIPT": "https://aiptcomics.com/feed/",
    "Comics Beat": "https://www.comicsbeat.com/feed/",
    "Multiversity": "https://multiversitycomics.com/feed/",
    "Previews World": "https://www.previewsworld.com/Home/1/1/71/952?format=rss",
}

# Push priority for EVERY alert: "default", "high" or "urgent" (urgent = loudest).
ALERT_PRIORITY = "urgent"

# Things that make a story worth a ping. Case-insensitive.
# HIGH = always alert. Everything else needs a DC word AND a collectable word.
HIGH_PRIORITY = [
    r"justice league",
    r"snyder",
    r"signed (edition|variant|copy|copies)",
    r"mystery (bag|pack)",
    r"poly ?bag",
    r"winter special",
]

DC_WORDS = [r"\bdc\b", r"dc comics", r"batman", r"superman", r"wonder woman", r"flash", r"absolute"]
COLLECTABLE_WORDS = [
    r"special edition", r"signed", r"signing", r"variant", r"exclusive",
    r"mystery", r"poly", r"limited edition", r"pre-?order", r"foil", r"slipcase",
]

# Words that mean it's probably just a movie/TV story, not a comic release.
# Remove this list if you want those too.
IGNORE = [r"box office", r"trailer", r"casting", r"streaming"]

SEEN_FILE = Path(__file__).with_name("seen.json")

# ---------------------------------------------------------------------------


def matches(text: str) -> bool:
    t = text.lower()
    if any(re.search(p, t) for p in IGNORE) and not any(
        re.search(p, t) for p in [r"signed", r"mystery", r"poly", r"special edition"]
    ):
        return False
    if any(re.search(p, t) for p in HIGH_PRIORITY):
        return True
    if "forbidden planet" in t and any(re.search(p, t) for p in DC_WORDS):
        return True
    return any(re.search(p, t) for p in DC_WORDS) and any(
        re.search(p, t) for p in COLLECTABLE_WORDS
    )


def push(title: str, message: str, link: str) -> bool:
    """Send a phone notification. Returns True if it was sent."""
    if not NTFY_TOPIC or NTFY_TOPIC == PLACEHOLDER_TOPIC:
        print("! NTFY_TOPIC is not set. Add it as a repository secret (Settings > Secrets and variables > Actions).")
        return False
    clean_title = re.sub(r"[\r\n]+", " ", title).encode("ascii", "ignore").decode()[:120] or "Comic news"
    headers = {"Title": clean_title, "Tags": "books", "Priority": ALERT_PRIORITY}
    if link and link.startswith("http"):
        headers["Click"] = link  # tapping the notification opens the story
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=re.sub(r"[\r\n]+", " ", message).encode("utf-8"),
        headers=headers,
    )
    try:
        urllib.request.urlopen(req, timeout=15)
        return True
    except urllib.error.HTTPError as e:
        print(f"! Push failed: HTTP {e.code} {e.read()[:200]!r}")
    except Exception as e:
        print(f"! Push failed: {e}")
    return False


def get_feed(url: str):
    """Download a feed with browser-like headers, so fewer sites turn us away."""
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5",
        "Accept-Language": "en-GB,en;q=0.9",
    })
    data = urllib.request.urlopen(req, timeout=25).read()
    return feedparser.parse(data)


def run_test() -> None:
    """Send the most recent matching stories to your phone so you can see it working.
    Doesn't touch the seen list, so it won't affect real alerts."""
    import time
    items = []
    ok_feeds = 0
    for source, url in FEEDS.items():
        try:
            feed = get_feed(url)
        except Exception as e:
            print(f"! {source} failed: {e}")
            continue
        if not feed.entries:
            print(f"! {source}: no entries")
            continue
        ok_feeds += 1
        for entry in feed.entries[:40]:
            stamp = entry.get("published_parsed") or entry.get("updated_parsed")
            when = time.mktime(stamp) if stamp else 0
            text = f"{entry.get('title', '')} {entry.get('summary', '')}"
            items.append((when, source, entry, matches(text)))

    items.sort(key=lambda x: x[0], reverse=True)
    hits = [i for i in items if i[3]][:5]
    label = "Latest matching story"
    if not hits:  # nothing matched, so show the newest stories so you can see it's alive
        hits = items[:5]
        label = "Latest story (no keyword match yet)"

    if not push("Comic watcher test", f"Working! {ok_feeds} of {len(FEEDS)} feeds readable. Sending {len(hits)} recent stories.", "https://github.com"):
        raise SystemExit("Could not send the test notification. See the '!' line above for why.")
    for _, source, entry, _m in hits:
        push(f"{label} - {source}: {entry.get('title', '')}", entry.get("title", ""), entry.get("link", ""))
    print(f"Test sent: {ok_feeds}/{len(FEEDS)} feeds ok, {len(hits)} stories pushed.")


def main() -> None:
    if os.environ.get("TEST_MODE") == "1":
        run_test()
        return

    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()
    new_seen = set(seen)

    for source, url in FEEDS.items():
        try:
            feed = get_feed(url)
        except Exception as e:
            print(f"! {source} failed: {e}")
            continue

        marker = f"__init__:{source}"
        feed_is_new = marker not in seen  # first time we've looked at this feed
        if feed.entries:
            new_seen.add(marker)
        else:
            print(f"! {source}: no entries (feed may be wrong or blocked)")

        for entry in feed.entries[:40]:
            uid = entry.get("id") or entry.get("link")
            if not uid or uid in seen:
                continue
            new_seen.add(uid)

            text = f"{entry.get('title', '')} {entry.get('summary', '')}"
            if matches(text) and not feed_is_new:
                print(f"ALERT [{source}] {entry.get('title')}")
                push(f"{source}: {entry.get('title', '')}", entry.get("title", ""), entry.get("link", ""))

    # A feed's first look just records what's already out there (no flood of pings).
    markers = {s for s in new_seen if s.startswith("__init__:")}
    rest = sorted(new_seen - markers)[-4000:]
    SEEN_FILE.write_text(json.dumps(sorted(markers) + rest))


if __name__ == "__main__":
    main()
