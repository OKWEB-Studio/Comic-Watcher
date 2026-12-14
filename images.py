"""
Finds a picture for stories that don't have one.

Many feeds (and all stories collected before images were added) have no picture.
For those, this opens the article page and reads its share image (og:image /
twitter:image), which nearly every news site sets. Newest stories are done first,
a limited number per run, so the hourly job stays quick and older stories fill in
over the next few runs.

Record field:  i = image URL   ("" = looked, none found; missing = not looked yet)
"""

import html
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

LIMIT = int(os.environ.get("IMAGE_FILL_LIMIT", "300"))   # stories checked per run
MONTHS = int(os.environ.get("IMAGE_FILL_MONTHS", "2"))   # how far back to fill
MAX_TRIES = 3                                            # give up on a story after this

_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r'([a-zA-Z:_-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')')
_WANTED = ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src")
_IMG = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"'](https?://[^\"']+)", re.I)


def tidy(url: str, base: str = "") -> str:
    """Make an image URL absolute and https (the site is served over https)."""
    url = html.unescape((url or "").strip())
    if not url or url.startswith("data:"):
        return ""
    if base:
        url = urljoin(base, url)
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("http://"):
        url = "https://" + url[7:]
    return url if url.startswith("https://") else ""


def image_from_html(page: str, base: str) -> str:
    found = {}
    for tag in _META.findall(page):
        attrs = {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4))
                 for m in _ATTR.finditer(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        if key in _WANTED and attrs.get("content") and key not in found:
            found[key] = attrs["content"]
    for key in _WANTED:
        url = tidy(found.get(key, ""), base)
        if url:
            return url
    m = _IMG.search(page)  # last resort: first picture in the page
    return tidy(m.group(1), base) if m else ""


def page_image(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-GB,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        page = resp.read(400_000).decode("utf-8", "ignore")  # share tags are in <head>
    return image_from_html(page, url)


def fill_images(store, limit: int = LIMIT, months: int = MONTHS) -> None:
    todo = [(key, rec) for key, month in store.recent(months)
            for rec in month.values() if "i" not in rec]
    if not todo:
        print("[images] nothing to fill")
        return
    todo.sort(key=lambda kr: kr[1]["d"], reverse=True)
    todo = todo[:limit]
    started, found, failed = time.time(), 0, 0

    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = {pool.submit(page_image, rec["u"]): (key, rec) for key, rec in todo}
        for job in as_completed(jobs):
            key, rec = jobs[job]
            try:
                img = job.result()
                rec["i"] = img
                rec.pop("ia", None)
                found += bool(img)
            except Exception:
                failed += 1
                rec["ia"] = rec.get("ia", 0) + 1  # blocked / timed out: try again next run
                if rec["ia"] >= MAX_TRIES:
                    rec["i"] = ""
                    rec.pop("ia", None)
            store.touch(key)

    left = sum(1 for _, m in store.recent(months) for r in m.values() if "i" not in r)
    print(f"[images] checked {len(todo)}: {found} images found, {failed} pages failed, "
          f"{left} still to check ({time.time() - started:.0f}s)")
