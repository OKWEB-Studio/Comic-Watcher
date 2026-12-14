# Comic Watch

Collects comic news from many sites into a searchable website, and pings your phone
when something matches YOUR alert rules.

- **Website**: filter by time, publisher, character, story type (special/signed, events,
  movies and TV, previews...) and source. Works for any character from DC, Marvel and more.
- **Phone alerts** (ntfy): only for brand-new stories matching the rules at the top of `watcher.py`.
- **Runs hourly** on GitHub's free servers.

## Files
- `watcher.py`   feeds list, phone-alert rules, hourly collection
- `backfill.py`  one-off download of up to a year of history
- `store.py`     saves stories as one small file per month
- `shop_watcher.py`  Forbidden Planet listing alerts (may be blocked, see below)
- `web/`         the website (`index.html`, and `tagger.js` = characters/publishers/types)
- `.github/workflows/watch.yml`  the schedule

## One-time setup
1. Upload everything (keep the folder layout). Delete the old `docs` folder,
   `seen.json` and any old `stories.json`.
2. Repo **Settings > Secrets and variables > Actions**: secret `NTFY_TOPIC` = your ntfy topic.
3. **Actions > Comic watcher > Run workflow**, tick **Download up to a year of history**.
   This can take a while. If its log says it ran out of time, run it again to continue.
4. Repo **Settings > Pages**: Source "Deploy from a branch", branch **gh-pages**, folder **/ (root)**.
   Site: `https://<account>.github.io/<repo>/`
   (Pages on a private repo needs a paid plan; a public repo is fine, secrets stay hidden.)
5. To test phone alerts: run the workflow with **Send me the latest news now** ticked.

## Customising
- **Website**: add characters, publishers or story types in `web/tagger.js`. The site re-tags
  all history in your browser, so no re-collecting is needed.
- **Phone alerts**: edit the lists at the top of `watcher.py` (`HIGH_PRIORITY`, `BROAD_TITLES`,
  `DC_FAMILY`, `EVENT_WORDS_*`, `IGNORE`) and `ALERT_PRIORITY`.
- **Sources**: add feeds to `FEEDS` in `watcher.py`. WordPress sites can also go in
  `WP_SOURCES` in `backfill.py` so their history is downloaded.

## Known limits
- History only downloads from sites with a WordPress API. Others (and Reddit, which blocks
  GitHub's servers) fill going forward only.
- Forbidden Planet's shop pages returned 403 to GitHub. News about their exclusives still
  arrives through the news sites.
