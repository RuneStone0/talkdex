# Talkdex

A searchable index of conference talks, with each talk traced to the skills it produced.

Live site: https://runestone0.github.io/talkdex/ (custom domain `talkdex.dev` once the domain is
registered).

## What is in here

| Path | What |
|---|---|
| `data/defcon/channel-videos.json` | every talk on the DEF CON channel: id, duration, title (4,977 rows) |
| `skills/<category>/<name>/SKILL.md` | a skill written from one or more talks, with a caption ledger |
| `data/talkdex/checks.json` | deterministic checks derived from skills, with what each proves and does not |
| `scripts/build_talkdex.py` | builds the static site into `talkdex/` |
| `.github/workflows/pages.yml` | builds and publishes to GitHub Pages on every push |

## Build locally

```
pip install markdown==3.11.2
TALKDEX_ROOT=$PWD python3 scripts/build_talkdex.py --out talkdex
python3 -m http.server -d talkdex 8000
```

`TALKDEX_ROOT` defaults to the author's Hermes profile directory, so set it to the repo root when
building here.

## What a skill is

A skill is a procedure a hunter can run, not a summary of a talk. Every claim carries a citation in
the form `(DEF CON 34, Speaker Name, [12:34])`, and the skill ends with a caption ledger quoting the
lines it relied on so anyone can check them against the transcript.

Machine-transcribed talks garble names and jargon. Each skill has a "Garbled or unusable" section
listing what could not be recovered; those details are never guessed.

## What is deliberately not in this repo

Raw transcripts. They are ASR output derived from recordings the archive grants for educational,
non-profit use, so the repo carries the derived skill and the citations, not the transcript text.
The same build script includes transcripts automatically when a `data/defcon/transcripts/` directory
is present, which is how the private instance runs.

## Contributing

- **A talk we are missing**: add a row to `data/defcon/channel-videos.json` (id, duration, title) or
  open an issue with the link.
- **A skill**: follow the shape of an existing one, cite every claim, include the ledger and the
  garbled section, and set `source: [<video id>]` in the frontmatter so the site can link the talk.
- **A check**: add it to `data/talkdex/checks.json` with `proves` and `does_not_prove` filled in. A
  check without a false-positive story is not accepted.

## Licence

Code in this repository is MIT. Skill text is contributed under CC BY-SA 4.0. Talk titles and
recordings belong to their speakers and to DEF CON Communications; nothing here redistributes a
recording.
