"""
Story storage for the comic watcher.

Stories live in one JSON file per month (data/2026-12.json etc.) plus a small
data/index.json that tells the website which months exist. The website loads only
the months it needs, so a year of history stays quick.

Each story is a compact record:
  t = title, u = link, s = source name, d = published time (unix seconds), x = short summary,
  i = image URL ("" = none found)
"""

import html
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DATA_DIR = Path(os.environ.get("DATA_DIR", "site/data"))
RETENTION_DAYS = 400  # older months are dropped so the site stays small

_MONTH_FILE = re.compile(r"^\d{4}-\d{2}\.json$")


def clean_text(raw: str, limit: int = 0) -> str:
    """Strip HTML tags and entities, collapse whitespace."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] if limit else text


def norm_link(link: str) -> str:
    """Drop tracking junk so the same story isn't stored twice."""
    if not link:
        return ""
    parts = urlsplit(link.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query)
             if not k.lower().startswith(("utm_", "ref", "fbclid", "gclid", "affid"))]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


class Store:
    def __init__(self, root=None):
        self.root = Path(root or DATA_DIR)
        self.root.mkdir(parents=True, exist_ok=True)
        self.months = {}   # "2026-12" -> {link: record}
        self.dirty = set()

    @staticmethod
    def month_key(ts: int) -> str:
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m")

    def _load(self, key: str) -> dict:
        if key not in self.months:
            try:
                records = json.loads((self.root / f"{key}.json").read_text())
            except Exception:
                records = []
            self.months[key] = {r["u"]: r for r in records}
        return self.months[key]

    def add(self, rec: dict) -> bool:
        """Add a story. Returns True if it was new."""
        key = self.month_key(rec["d"])
        month = self._load(key)
        if rec["u"] in month:
            return False
        month[rec["u"]] = rec
        self.dirty.add(key)
        return True

    def recent(self, months: int = 2):
        """Yield (month_key, {link: record}) for the newest months, loading them if needed."""
        keys = {p.stem for p in self.root.iterdir() if _MONTH_FILE.match(p.name)} | set(self.months)
        for key in sorted(keys, reverse=True)[:months]:
            yield key, self._load(key)

    def touch(self, key: str) -> None:
        """Mark a month as changed so save() writes it."""
        self.dirty.add(key)

    # -- small key/value state (backfill progress etc.) --
    def load_state(self) -> dict:
        try:
            return json.loads((self.root / "state.json").read_text())
        except Exception:
            return {}

    def save_state(self, state: dict) -> None:
        (self.root / "state.json").write_text(json.dumps(state, indent=1))

    def save(self) -> None:
        for key in sorted(self.dirty):
            records = sorted(self.months[key].values(), key=lambda r: r["d"], reverse=True)
            (self.root / f"{key}.json").write_text(
                json.dumps(records, ensure_ascii=False, separators=(",", ":")))
        self.dirty.clear()
        self._prune()
        self._write_index()

    def _prune(self) -> None:
        cutoff = self.month_key(int(time.time()) - RETENTION_DAYS * 86400)
        for p in self.root.iterdir():
            if _MONTH_FILE.match(p.name) and p.stem < cutoff:
                p.unlink()
                self.months.pop(p.stem, None)

    def _write_index(self) -> None:
        months, sources, total = [], {}, 0
        for p in sorted(self.root.iterdir(), reverse=True):
            if not _MONTH_FILE.match(p.name):
                continue
            records = self._load(p.stem).values()
            months.append({"m": p.stem, "n": len(records)})
            total += len(records)
            for r in records:
                sources[r["s"]] = sources.get(r["s"], 0) + 1
        index = {
            "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total": total,
            "months": months,
            "sources": dict(sorted(sources.items(), key=lambda kv: -kv[1])),
        }
        (self.root / "index.json").write_text(json.dumps(index, separators=(",", ":")))
