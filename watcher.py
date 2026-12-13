"""
Comic news watcher.
Checks RSS feeds for DC / Justice League news, signed editions, mystery bags etc.
and sends a push notification to your phone via ntfy.sh when something new matches.
"""

import html
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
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

# ---------------------------------------------------------------------------
# WHAT COUNTS AS WORTH A PING  (all case-insensitive; edit freely)
# Each alert gets a tag in its title so you can see WHY it fired:
#   [SPECIAL]    signed / mystery bag / winter special etc. (always alerts)
#   [COLLECT]    a DC story that mentions a variant, exclusive, foil, pre-order...
#   [YOUR TITLE] news about a series you collect
#   [EVENT]      an event / crossover / relaunch / announcement in the DC family
# ---------------------------------------------------------------------------

# 1. Always alert. Specific enough to never be noise.
HIGH_PRIORITY = [
    r"signed (edition|variant|copy|copies|bookplate)",
    r"signed by",
    r"signing",
    r"mystery (bag|pack|box)",
    r"poly ?bag",
    r"winter special",
    r"justice league unlimited",
    r"absolute (flash|batman|green arrow)",
    r"detective comics",
    r"\bdc k\.?o\.?(?!\w)",
    r"snyder",
]

# 2. Series you collect that are too common to alert on alone (a bare "Batman"
#    is in every film story), so they need a comic-ish word nearby.
BROAD_TITLES = [r"\bbatman\b", r"\bthe flash\b", r"\bjustice league\b", r"\bgreen arrow\b"]
COMIC_CONTEXT = [
    r"comic", r"issue", r"#\d", r"variant", r"cover", r"dc comics", r"graphic novel",
    r"hardcover", r"omnibus", r"paperback", r"\btpb\b", r"writer", r"artist",
    r"solicit", r"preview", r"collected", r"volume", r"relaunch", r"ongoing",
]

# 3. The wider DC family you follow (Superman and Batman families, Lanterns, Titans...).
DC_FAMILY = [
    r"\bdc\b", r"dc comics", r"dc all in", r"absolute universe",
    # Batman family
    r"batman", r"nightwing", r"\brobin\b", r"batgirl", r"batwoman", r"catwoman",
    r"harley quinn", r"\bjoker\b", r"gotham", r"red hood", r"birds of prey", r"batman family",
    # Superman family
    r"superman", r"supergirl", r"superboy", r"lois lane", r"krypton", r"\bzod\b",
    r"action comics", r"jimmy olsen", r"metropolis", r"lex luthor", r"bizarro",
    # Lanterns, Titans, League and friends
    r"green lantern", r"lanterns?\b", r"sinestro", r"green arrow", r"titans",
    r"justice league", r"wonder woman", r"aquaman", r"shazam", r"martian manhunter",
    r"\bthe flash\b", r"wally west", r"barry allen", r"jay garrick",
]

# Things that make DC news an "event" you'd want to know about, by TYPE not name.
EVENT_WORDS_STRICT = [
    r"\bevent\b", r"crossover", r"tie-?ins?", r"relaunch", r"reboot", r"mini-?series",
    r"limited series", r"one-?shot", r"\bannual\b", r"anniversary", r"finale",
    r"new series", r"takeover", r"crisis", r"\bwar\b", r"\bsaga\b", r"giant-?size",
    r"holiday special", r"\bspecial\b", r"launch", r"kicks? off", r"first look", r"#1\b",
]
EVENT_WORDS_LOOSE = [
    r"announce[sd]?", r"reveal(s|ed)?", r"returns?", r"teases?", r"coming", r"debut",
    r"\barc\b", r"storyline", r"villain", r"new creative team", r"solicitations?",
]
# "wide" = strict + loose words (more alerts).  "focused" = strict words only.
EVENT_SENSITIVITY = "wide"

COLLECTABLE_WORDS = [
    r"special edition", r"signed", r"signing", r"variant", r"exclusive",
    r"mystery", r"poly", r"limited edition", r"pre-?order", r"foil", r"slipcase",
    r"bookplate", r"virgin cover", r"trade dress",
]

# Probably a film / TV / game story, not a comic release. Skipped unless it also
# has a collectable word (signed, mystery bag etc.). Remove words to hear more.
IGNORE = [
    r"box office", r"trailer", r"casting", r"streaming", r"\bmovie\b", r"\bfilm\b",
    r"\bseason \d", r"\bepisode", r"tv series", r"video game", r"arkham", r"\bcast\b",
    r"\bcosplay", r"\bfunko\b", r"\blego\b",
]

DC_WORDS = DC_FAMILY  # kept so older code that refers to DC_WORDS still works

SEEN_FILE = Path(__file__).with_name("seen.json")
STORIES_FILE = Path(__file__).with_name("docs") / "stories.json"  # feeds the website

# ---------------------------------------------------------------------------


def _any(patterns, t: str) -> bool:
    return any(re.search(p, t) for p in patterns)


def classify(text: str):
    """Return a tag explaining why a story is worth a ping, or None to skip it."""
    t = text.lower()
    collectable = _any(COLLECTABLE_WORDS, t) or _any([r"mystery", r"poly"], t)
    if _any(IGNORE, t) and not collectable:
        return None
    if _any(HIGH_PRIORITY, t):
        return "SPECIAL"
    is_dc = _any(DC_FAMILY, t)
    if collectable and (is_dc or "forbidden planet" in t):
        return "COLLECT"
    if _any(BROAD_TITLES, t) and _any(COMIC_CONTEXT, t):
        return "YOUR TITLE"
    events = EVENT_WORDS_STRICT + (EVENT_WORDS_LOOSE if EVENT_SENSITIVITY == "wide" else [])
    if is_dc and _any(events, t):
        return "EVENT"
    return None


def matches(text: str) -> bool:
    return classify(text) is not None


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
            items.append((when, source, entry, classify(text)))

    items.sort(key=lambda x: x[0], reverse=True)
    hits = [i for i in items if i[3]][:5]
    if not hits:  # nothing matched, so show the newest stories so you can see it's alive
        hits = items[:5]

    if not push("Comic watcher test", f"Working! {ok_feeds} of {len(FEEDS)} feeds readable. Sending {len(hits)} recent stories.", "https://github.com"):
        raise SystemExit("Could not send the test notification. See the '!' line above for why.")
    for _, source, entry, tag in hits:
        push(f"[{tag or 'NO MATCH YET'}] {source}: {entry.get('title', '')}", entry.get("title", ""), entry.get("link", ""))
    print(f"Test sent: {ok_feeds}/{len(FEEDS)} feeds ok, {len(hits)} stories pushed.")


def load_stories() -> dict:
    try:
        return {s["id"]: s for s in json.loads(STORIES_FILE.read_text())}
    except Exception:
        return {}


def make_story(uid, entry, source, tag) -> dict:
    stamp = entry.get("published_parsed") or entry.get("updated_parsed")
    published = datetime(*stamp[:6], tzinfo=timezone.utc).isoformat() if stamp else None
    summary = html.unescape(re.sub(r"<[^>]+>", " ", entry.get("summary", "") or ""))
    summary = re.sub(r"\s+", " ", summary).strip()[:280]
    return {
        "id": uid,
        "title": html.unescape(entry.get("title", "") or "").strip(),
        "link": entry.get("link", ""),
        "source": source,
        "tag": tag,
        "published": published,
        "added": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
    }


def save_stories(stories: dict) -> None:
    def when(s):
        return s.get("published") or s["added"]
    ordered = sorted(stories.values(), key=when, reverse=True)
    tagged = [s for s in ordered if s["tag"]][:3000]
    other = [s for s in ordered if not s["tag"]][:1000]
    keep = sorted(tagged + other, key=when, reverse=True)
    STORIES_FILE.parent.mkdir(exist_ok=True)
    STORIES_FILE.write_text(json.dumps(keep, ensure_ascii=False, separators=(",", ":")))


def main() -> None:
    if os.environ.get("TEST_MODE") == "1":
        run_test()
        return

    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()
    new_seen = set(seen)
    stories = load_stories()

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
            if not uid:
                continue

            text = f"{entry.get('title', '')} {entry.get('summary', '')}"
            tag = classify(text)
            if uid not in stories:  # keep EVERYTHING for the website, matched or not
                stories[uid] = make_story(uid, entry, source, tag)
            if uid in seen:
                continue
            new_seen.add(uid)
            if tag and not feed_is_new:
                print(f"ALERT [{source}] {entry.get('title')}")
                push(f"[{tag}] {source}: {entry.get('title', '')}", entry.get("title", ""), entry.get("link", ""))

    # A feed's first look just records what's already out there (no flood of pings).
    markers = {s for s in new_seen if s.startswith("__init__:")}
    rest = sorted(new_seen - markers)[-4000:]
    SEEN_FILE.write_text(json.dumps(sorted(markers) + rest))
    save_stories(stories)


if __name__ == "__main__":
    main()
