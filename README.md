# Comic Watcher

Checks comic news feeds every ~15 minutes and pushes an alert to your phone when
something about DC, Justice League, signed editions, special editions or mystery
poly bags appears. Tap the notification to open the story.

## Setup (about 10 minutes, all free)

1. **Phone**: install the **ntfy** app (iOS / Android). Tap **+** and subscribe to a
   topic name only you know, e.g. `jl-comics-x7k29qpd`. Long and random = private.
2. **GitHub**: create a free account, make a new **private** repository, and upload
   everything in this folder (keep the `.github/workflows/watch.yml` path).
3. In the repo: **Settings > Secrets and variables > Actions > New repository secret**
   Name: `NTFY_TOPIC`  Value: your topic name from step 1.
4. Go to the **Actions** tab, open "Comic watcher", press **Run workflow**.
   The first run just records existing stories. After that it alerts on new ones.
5. To test the phone link, run in any browser or terminal:
   `curl -d "test" ntfy.sh/YOUR-TOPIC`

## The website (history, search, saved stories)

Every run, `watcher.py` saves every story it sees (matched or not) to
`docs/stories.json`, and `docs/index.html` shows them: filter by tag, search,
pick a source or time range, star stories to keep, and see a dot on anything new
since your last visit. "Relevant" hides the movie/TV noise, and "Everything" shows
it all, so nothing is ever lost.

To switch it on (once): in the repo go to **Settings > Pages**, set **Source** to
"Deploy from a branch", pick branch **main** and folder **/docs**, and save. After a
minute the site is at `https://<your-account-or-org>.github.io/Comic-Watcher/`.
Note: Pages on a *private* repo needs a paid GitHub plan. Making the repo public is
fine, since your ntfy topic lives in GitHub Secrets and never in the code.

## Forbidden Planet watching

`shop_watcher.py` checks Forbidden Planet's DC, Signed and Exclusives & Variants
listing pages every run. Any product it hasn't seen before whose name looks like a
signed / exclusive / variant / mystery bag DC item (or anything Justice League or
Snyder) sends you a push, and tapping it opens the product page.

If it ever prints "0 products on page" in the Actions log, FP has changed its page
layout or is blocking the request, so tell me and I'll adjust it.

## Tuning

Edit the lists at the top of `watcher.py`:
- `FEEDS`: add or remove sites (any RSS feed works, including shop "new products" feeds)
- `HIGH_PRIORITY`: words that always trigger an alert
- `IGNORE`: words that filter out movie/TV noise

Too many pings? Trim `HIGH_PRIORITY`. Missing things? Add words or sources.

## Limits to know about

- Forbidden Planet is checked by reading its web pages rather than a feed, so it's
  the most likely part to need a tweak. I couldn't test it live from here.
- Reddit sometimes blocks automated requests. If Reddit alerts stop, that's why.
