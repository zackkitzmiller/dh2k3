# DH²K³ (`zrk.dhhkkk`)

An Omarchy bar widget that, at a random interval, reminds you what David
Heinemeier Hansson has written about race, immigration, DEI and privilege.
Every quote is his own words, verbatim, with a link to where he published it.

## Install

```bash
omarchy plugin add https://github.com/zackkitzmiller/dh2k3.git --enable --yes
```

Update with `omarchy plugin update zrk.dhhkkk`. If the bar still shows the old
version afterwards (a card that reads `popup.title` is the tell), run
`omarchy restart shell`.

## Use

- **Left click** the `DH²K³` label to open or close the quote card.
- **Right click** for another quote.
- A reminder turns the label red, opens the card and sends a notification with
  a button that opens the source.

Settings (in the bar widget's settings): reminders on or off, the minimum and
maximum minutes between them, whether a reminder opens the card and sends a
notification, and how often to check for new posts.

## Where the quotes come from

`quotes.json` holds passages hand-picked from his
[HEY blog](https://world.hey.com/dhh) and his posts on X. Each one was read in
context and is a contiguous run of his sentences, never edited or stitched.
Passages where he is quoting or paraphrasing someone else are left out.
`python3 bin/dh2k3.py verify` fetches every source and fails if any quote is
not found there word for word.

### New posts

With "Check for new posts" on, once a day the plugin fetches two things:

- his public HEY feed. Paragraphs from posts newer than the catalog's
  `reviewedThrough` date that match a short keyword list are added, shown with
  a "new, not yet reviewed" label. A keyword match is not a judgment, which is
  why they are labeled.
- this repository's `quotes.json`, so reviewed additions arrive without
  reinstalling. Once a review covers a post, its unreviewed paragraphs are
  replaced by whatever the review picked.

The result is kept in `~/.local/state/zrk.dhhkkk/catalog.json`. Nothing else is
sent or fetched, and the check can be turned off.

## Adding quotes

```bash
python3 bin/dh2k3.py candidates   # paragraphs of posts not yet reviewed
# add picks to quotes.json, move reviewedThrough forward, then:
python3 bin/dh2k3.py verify
python3 bin/dh2k3.py selftest && node tests/quotes.test.js
omarchy plugin validate .
```

Rules for a pick: his own voice, copied exactly, understandable on its own,
with `url`, `postTitle`, `published` and a `topic`.

## License

MIT, see [LICENSE](LICENSE). Quoted text remains © its author; this project
reproduces short excerpts with attribution for the purpose of commentary.
