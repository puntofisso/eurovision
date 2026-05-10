# notebooks

Pipeline that turns the raw Eurovision lyrics scrape into the JSON files the
browser fetches.

The notebooks fall into three groups:

- **Manual prep step** — converting the raw scrape (`data/eurovision-lyrics-2025.json`)
  into the master `bak-2026-05-02/analysis/data/songs.json`. **No notebook
  documents this step.** It was done by hand: each row of the scrape was
  reshaped into one record per song, columns renamed (`Country` → `country`
  etc.), a numeric `song_id` assigned, and the lyrics translated to English
  (the `lyrics_en` field). If you replace `eurovision-lyrics-2025.json` with a
  newer scrape you'll have to redo this conversion manually before any of the
  notebooks below will run.
- **Upstream** (`01`–`03`) — refresh the master data: clean the lyrics, classify
  themes via the Anthropic API, optional validation.
- **Demo build** (`04`–`07`) — consume the master and emit the JSON files
  the browser fetches.

## Canonical input

All notebooks read from **`bak-2026-05-02/analysis/data/songs.json`** (the
master, refreshed by `01-data-prep`). `clean_songs.csv` is no longer used —
notebooks `06-hapax` and `07-winning-words` were ported across to read
`songs.json` so there's a single source of truth.

> **Heads up.** The earlier version of `data/ch4-hapax.json` was built from
> `clean_songs.csv`, which used a slightly different cleaning pass. Re-running
> `06-hapax` against `songs.json` produces a different vocabulary count
> (≈10,008 vs the previous 10,413) and ≈5,404 hapax instead of 5,785. The HTML
> in `index.php` quotes the older number — update it if you regenerate.

## Pipeline

```
data/eurovision-lyrics-2025.json     ← raw scrape (manual prep, undocumented)
        │
        ▼
bak-2026-05-02/analysis/data/songs.json    ← master per-song record
        │
        ├──► [01-data-prep]           derives lyrics_en_clean, writes back, copies to songs-working.json
        │
        ├──► [02-llm-themes]          reads songs-working.json, classifies themes via Claude
        │                              → bak-2026-05-02/analysis/data/llm-themes.jsonl
        │                              → bak-2026-05-02/analysis/data/themes-by-year.json
        │
        ├──► [03-themes-exploration]  (optional) plotnine visualisations to validate themes
        │
        ├──► [04-build-scrolly-dots]  songs.json + llm-themes.jsonl
        │                              → data/scrolly-dots.json
        │
        ├──► [05-build-ngram-index]   songs.json (lyrics_en_clean)
        │                              → data/ch6-ngram-index.json
        │                              → data/ch6-songs.json
        │
        ├──► [06-hapax]               songs.json (lyrics_en_clean)
        │                              → data/ch4-hapax.json
        │
        └──► [07-winning-words]       songs.json (lyrics_en_clean)
                                       → data/ch4-tfidf-winners-losers.json
                                       → data/ch4-complexity.json
```

## What each notebook produces

| Notebook                              | Reads | Writes |
|---------------------------------------|-------|--------|
| `01-data-prep.ipynb`                  | `bak-2026-05-02/analysis/data/songs.json` | refreshes `songs.json` (adds `lyrics_en_clean`), copies to `songs-working.json` |
| `02-llm-themes.ipynb`                 | `bak-2026-05-02/analysis/data/songs-working.json` | `bak-2026-05-02/analysis/data/llm-themes.jsonl`, `themes-by-year.json` |
| `03-themes-exploration.ipynb`         | `songs-working.json` | (validation only — plotnine charts) |
| `04-build-scrolly-dots.ipynb`         | `songs.json`, `llm-themes.jsonl` | `data/scrolly-dots.json` |
| `05-build-ngram-index.ipynb`          | `songs.json` | `data/ch6-ngram-index.json`, `data/ch6-songs.json` |
| `06-hapax.ipynb`                      | `songs.json` | `data/ch4-hapax.json` |
| `07-winning-words.ipynb`              | `songs.json` | `data/ch4-tfidf-winners-losers.json`, `data/ch4-complexity.json` |

## Walkthrough — building from scratch

1. **Acquire the raw scrape.** Drop the latest Eurovision lyrics dump into
   `data/eurovision-lyrics-2025.json`. (Source: a public scrape; if you need
   to refresh, point at whichever copy you have. Schema: row-indexed dict
   with `Country` / `Artist` / `Song` / `Language` / `Place` / `Score` /
   `Eurovision Number` / `Year` / `Host Country` / `Host City` / `Lyrics`.)

2. **Manual prep — reshape into `songs.json`.** Convert each row of the scrape
   into a record-per-song dict with the keys: `song_id`, `year`, `country`,
   `artist`, `song`, `language`, `place`, `score`, `eurovision_number`,
   `host_country`, `host_city`, `detected_lang`, `lyrics_original`,
   `lyrics_en`. Save as
   `bak-2026-05-02/analysis/data/songs.json`. *No notebook for this step.*

3. **`01-data-prep`** — run it. Adds `lyrics_en_clean` (lowercased, punctuation
   stripped) to `songs.json` in place, copies the result to `songs-working.json`.

4. **`02-llm-themes`** — needs `ANTHROPIC_API_KEY` in your environment.
   Resumable: skips songs already cached in `llm-themes.jsonl`. Delete that
   file to force a full reclassification (e.g. after a taxonomy change).
   Writes per-song themes back into `songs-working.json` and emits
   `themes-by-year.json`.

5. **`03-themes-exploration`** *(optional)* — sanity-check the theme split
   visually before regenerating the demo.

6. **`04-build-scrolly-dots`** — produces `data/scrolly-dots.json`.

7. **`05-build-ngram-index`** — produces `data/ch6-ngram-index.json` (the
   ~2.3 MB fetched lazily by the N-grams widget) and `data/ch6-songs.json`.

8. **`06-hapax`** — produces `data/ch4-hapax.json`.

9. **`07-winning-words`** — produces `data/ch4-tfidf-winners-losers.json` and
   `data/ch4-complexity.json`.

After this, `index.php` will pick up the regenerated files via plain `fetch`.

## Partial rebuilds

- **Theme taxonomy changed?** Re-run `02-llm-themes` (after deleting
  `llm-themes.jsonl`), then `04-build-scrolly-dots`. Also update `THEME_PALETTE`
  in `scrolly.js` and `explore.js` if theme names changed.
- **English lyrics changed?** Re-run `04`, `05`, `06`, `07`.
- **Song metadata changed** (artist names, place corrections)?
  Re-run `04` and `05`.

## Conventions

- Every notebook uses `Path('..').resolve()` so `ROOT` is the project root
  regardless of how Jupyter was launched, as long as you're inside
  `notebooks/`.
- All outputs are written compact (`separators=(',', ':')` where the size
  matters) to minimise the payload the browser has to download.
- The unigram filter (`MIN_SONGS = 3`) drops tokens that appear in fewer than
  three distinct songs across the corpus. Tune in the notebook if needed.

## Hand-edited content (NOT auto-regenerated)

The narrative copy in `index.php` references specific theme names, songs, and
decades. After re-running these notebooks, scan the HTML for things like:

- The 8 winner-spotlight cards (`Waterloo`, `Ne partez pas sans moi`, `Insieme`,
  `Rise Like a Phoenix`, `1944`, `Amar pelos dois`, `Toy`, `Stefania`)
- The 10 per-theme cluster cards and the 6 line-chart deep dives
- The hapax intro card (quotes "5,785 hapax legomena" — re-runs may differ)
- The `STEPS` map in `scrolly.js` which hard-codes step indices to theme names
  — those strings must still exist in any new taxonomy
