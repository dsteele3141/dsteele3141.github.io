# Clinical academic CV: Prof Douglas Steele

The source for https://dsteele3141.github.io/, a CV organised by topic in tabs.

## How it works

- `content/*.html` holds the text of each tab. Edit these to change the wording.
- `data/site.json` holds the tab list, links and the **Google Scholar h-index**. Scholar has no API, so update `scholar.h_index` and `scholar.checked_on` by hand. After 6 months the nightly build opens a GitHub issue as a reminder.
- `data/publications.json` holds the topic keyword rules, Zotero items to exclude or re-tag, and the hand-kept lists (reports, book chapters, CPD).
- `build.py` fetches Zotero "My Publications" (user 5652047) and OpenAlex (h-index, citations), then writes the static site to `_site/`. If a fetch fails it uses the last good copy in `data/cache/`.
- `.github/workflows/build.yml` rebuilds and deploys on every push and every night at 04:17 UTC.

## Local preview

```
python build.py
cd _site && python -m http.server 8765
```

Then open http://127.0.0.1:8765/.

`missing_from_zotero.md` is written at each local build. It lists works that OpenAlex attributes to you but that are not in Zotero "My Publications". Check each one before adding it to Zotero.
