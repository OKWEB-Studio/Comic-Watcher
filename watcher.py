"""
Comic news collector + phone alerts.

Every run it:
  1. reads each feed in FEEDS and saves any new story to the story store
     (the website reads these, and lets anyone filter by character, source, type...)
  2. sends a phone push (via ntfy.sh) for NEW stories that match YOUR alert rules below
  3. with BACKFILL=1, first downloads up to a year of history (see backfill.py)
"""

import calendar
import os
import re
import time
import urllib.error
import urllib.request

import feedparser  # pip install feedparser

from images import fill_images, image_from_html, tidy
from store import Store, clean_text, norm_link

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
    # Names must match backfill.py's WP_SOURCES so history and new stories share a label.
    # A "!" line in the Actions log means a feed failed; remove or fix it here.
    "Bleeding Cool": "https://bleedingcool.com/feed/",
    "CBR": "https://www.cbr.com/feed/",
    "Comicbook.com": "https://comicbook.com/feed/",
    "Downthetubes (UK comics)": "https://downthetubes.net/feed/",
    "AIPT": "https://aiptcomics.com/feed/",
    "Comics Beat": "https://www.comicsbeat.com/feed/",
    "ComicsAlliance": "https://comicsalliance.com/feed/",
    "Smash Pages": "https://smashpages.net/feed",
    "2000 AD": "https://2000ad.com/feed",
    "ScreenRant Comics": "https://screenrant.com/feed/comics/",
    "GamesRadar DC": "https://www.gamesradar.com/uk/feeds/tag/dc-comics/",
    "GamesRadar Marvel": "https://www.gamesradar.com/uk/feeds/tag/marvel-comics/",
    # Reddit blocks GitHub's servers (404/429), so it's left out. If you later run this on
    # your own computer, add feeds like "https://www.reddit.com/r/DCcomics/new/.rss".
}

# Only stories published within this many hours trigger a phone alert, so adding a new
# feed or running a backfill never floods your phone with old news.
ALERT_WINDOW_HOURS = 8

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


def entry_image(entry) -> str:
    """Picture supplied by the feed itself (media tags, enclosures, or an <img> in the post)."""
    for field in ("media_content", "media_thumbnail"):
        for media in entry.get(field) or []:
            url = tidy(media.get("url", ""))
            if url and media.get("medium", "image") == "image":
                return url
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image/"):
            url = tidy(link.get("href", ""))
            if url:
                return url
    bits = [entry.get("summary", "")] + [c.get("value", "") for c in entry.get("content") or []]
    url = image_from_html(" ".join(bits), entry.get("link", ""))
    # skip tracking pixels / emoji / avatars that sometimes appear in feed HTML
    if url and not re.search(r"gravatar|emoji|pixel|feedburner|stats\.wp|1x1", url, re.I):
        return url
    return ""


def entry_time(entry):
    stamp = entry.get("published_parsed") or entry.get("updated_parsed")
    return calendar.timegm(stamp) if stamp else None


def main() -> None:
    if os.environ.get("TEST_MODE") == "1":
        run_test()
        return

    store = Store()

    if os.environ.get("BACKFILL") == "1":
        from backfill import run_backfill
        run_backfill(store, days=365, minutes=int(os.environ.get("BACKFILL_MINUTES", "120")))

    now = int(time.time())
    added = alerts = 0
    for source, url in FEEDS.items():
        try:
            feed = get_feed(url)
        except Exception as e:
            print(f"! {source} failed: {e}")
            continue
        if not feed.entries:
            print(f"! {source}: no entries (feed may be wrong or blocked)")
            continue

        for entry in feed.entries[:60]:
            link = norm_link(entry.get("link") or entry.get("id") or "")
            if not link:
                continue
            ts = entry_time(entry)
            rec = {
                "t": clean_text(entry.get("title", ""), 300),
                "u": link,
                "s": source,
                "d": ts or now,
                "x": clean_text(entry.get("summary", ""), 220),
            }
            img = entry_image(entry)
            if img:
                rec["i"] = img  # otherwise fill_images() reads it from the article page
            if not store.add(rec):
                continue
            added += 1
            if ts and now - ts < ALERT_WINDOW_HOURS * 3600:
                tag = classify(f"{rec['t']} {rec['x']}")
                if tag:
                    alerts += 1
                    print(f"ALERT [{source}] {rec['t']}")
                    push(f"[{tag}] {source}: {rec['t']}", rec["t"], link)

    try:
        fill_images(store)
    except Exception as e:  # never lose the news because of pictures
        print(f"! image fill failed: {e}")

    store.save()
    print(f"Done: {added} new stories saved, {alerts} phone alerts sent.")


if __name__ == "__main__":
    main()
