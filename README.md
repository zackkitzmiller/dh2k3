# DH²K³ (`zrk.dhhkkk`)

Omarchy bar widget: verbatim excerpts from [David Heinemeier Hansson’s public HEY blog](https://world.hey.com/dhh), with primary-source links, optional Hacker News discussion links, random reminders, and background HEY sync.

Quotes ship in `quotes.json` (built from primary URLs). Runtime sync does **not** write into the plugin directory (avoids reload loops).

## Install

```bash
omarchy plugin add https://github.com/zackkitzmiller/omarchy-dhhkkk.git --enable --yes
omarchy bar put zrk.dhhkkk --section left
```

Requires **Python 3** on `PATH` for optional HEY/HN sync scripts.

## Use

- **Left click** — toggle popup (date, title, quote, links).
- **Right click** — another random quote and open popup.
- **Refresh HEY feed** (in popup) — incremental sync; HN index updates in memory only.

Widget settings: reminder interval, notifications, sync interval, etc.

## Rebuild the quote catalog

After cloning, or to refresh bundled data:

```bash
python3 bin/build-quote-catalog.py
```

Writes `quotes.json`, `hey-slugs.json`, and `hn-discussions.json` in this folder.

## License

MIT — see [LICENSE](LICENSE). Quoted text remains © its respective authors/sources; this project only aggregates publicly published excerpts with URLs.