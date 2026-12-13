"""
Comic news watcher.
Checks RSS feeds for DC / Justice League news, signed editions, mystery bags etc.
and sends a push notification to your phone via ntfy.sh when something new matches.
"""

import json
import os
import re
import urllib.request
from pathlib import Path

import feedparser  # pip install feedparser

# ---------------------------------------------------------------------------
# SETTINGS - edit these
# ---------------------------------------------------------------------------

# Your private ntfy topic. Make it long and random so nobody else can guess it.
# Set it as the NTFY_TOPIC secret in GitHub (see README), or paste it here to test.
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "change-me-to-something-random")

# Feeds to watch. Open each one in a browser once to check it still works,
# and add your favourite shops/blogs here.
FEEDS = {
    "Reddit r/DCcomics": "https://www.reddit.com/r/DCcomics/new/.rss",
    "Reddit r/comicbooks": "https://www.reddit.com/r/comicbooks/new/.rss",
    "Bleeding Cool": "https://bleedingcool.com/comics/feed/",
    "CBR": "https://www.cbr.com/feed/",
    "Comicbook.com": "https://comicbook.com/feed/",
}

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


def push(title: str, message: str, link: str) -> None:
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers={
            "Title": title.encode("ascii", "ignore").decode()[:120] or "Comic news",
            "Click": link,  # tapping the notification opens the story
            "Tags": "books",
        },
    )
    urllib.request.urlopen(req, timeout=15)


def main() -> None:
    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()
    first_run = not SEEN_FILE.exists()
    new_seen = set(seen)

    for source, url in FEEDS.items():
        try:
            feed = feedparser.parse(url, agent="Mozilla/5.0 comic-watcher")
        except Exception as e:
            print(f"! {source} failed: {e}")
            continue

        for entry in feed.entries[:40]:
            uid = entry.get("id") or entry.get("link")
            if not uid or uid in seen:
                continue
            new_seen.add(uid)

            text = f"{entry.get('title', '')} {entry.get('summary', '')}"
            if matches(text) and not first_run:
                print(f"ALERT [{source}] {entry.get('title')}")
                push(f"{source}: {entry.get('title', '')}", entry.get("title", ""), entry.get("link", ""))

    # First run just records what's already out there so you don't get 100 pings.
    SEEN_FILE.write_text(json.dumps(sorted(new_seen)[-3000:]))
    if first_run:
        print("First run: saved existing stories. Alerts start from the next run.")


if __name__ == "__main__":
    main()
