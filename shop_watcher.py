"""
Forbidden Planet shop watcher.
Looks at FP's DC, Signed and Exclusives/Variants listing pages, spots NEW products
(by their product link) and sends a phone push when one looks like your kind of thing.
Reuses the keyword lists and push() from watcher.py.
"""

import json
import re
import urllib.request
from pathlib import Path

from watcher import BROAD_TITLES, COLLECTABLE_WORDS, HIGH_PRIORITY, push

BASE = "https://forbiddenplanet.com"

# (label, url, implies_dc)  implies_dc=True means every item on that page is DC already
PAGES = [
    ("FP DC comics", f"{BASE}/catalog/comics-and-graphic-novels/?tag=universe%3Adc", True),
    ("FP Signed", f"{BASE}/catalog/comics-and-graphic-novels/?signed=on&sort=relevance&page=1", False),
    ("FP Exclusives", f"{BASE}/catalog/comics-and-graphic-novels/?tag=promotion%3Aforbidden-planet-exclusives-variants", False),
]

DC_HINTS = [r"\bdc\b", r"batman", r"superman", r"wonder-?woman", r"flash", r"absolute",
            r"justice", r"snyder", r"dceased", r"lantern", r"aquaman", r"robin", r"titans"]

SEEN_FILE = Path(__file__).with_name("seen_shop.json")
PRODUCT_RE = re.compile(r'href="(/(\d+)-([a-z0-9-]+)/?)(?:\?[^"]*)?"')


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-GB,en;q=0.9",
    })
    return urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")


def worth_alerting(slug_text: str, implies_dc: bool) -> bool:
    t = slug_text.lower().replace("-", " ")
    if any(re.search(p, t) for p in HIGH_PRIORITY):
        return True
    # a new listing for a series you collect (Batman, The Flash, Justice League...)
    if any(re.search(p, t) for p in BROAD_TITLES):
        return True
    is_dc = implies_dc or any(re.search(p, t) for p in DC_HINTS)
    collectable = any(re.search(p, t) for p in COLLECTABLE_WORDS)
    return is_dc and collectable


def main() -> None:
    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()
    first_run = not seen  # an empty baseline counts as a first run
    new_seen = set(seen)
    any_page_ok = False

    for label, url, implies_dc in PAGES:
        try:
            html = fetch(url)
        except Exception as e:
            print(f"! {label} failed: {e}")
            continue

        any_page_ok = True
        found = {m.group(2): (m.group(1), m.group(3)) for m in PRODUCT_RE.finditer(html)}
        print(f"{label}: {len(found)} products on page")

        for pid, (path, slug) in found.items():
            if pid in seen:
                continue
            new_seen.add(pid)
            if first_run:
                continue
            if worth_alerting(slug, implies_dc):
                title = slug.replace("-", " ").title()
                print(f"ALERT [{label}] {title}")
                push(f"{label}: new listing", title, BASE + path)

    if not any_page_ok:
        print("No pages could be read, so nothing was saved.")
        return
    SEEN_FILE.write_text(json.dumps(sorted(new_seen)[-5000:]))
    if first_run:
        print("First run: saved existing products. Alerts start next run.")


if __name__ == "__main__":
    main()
