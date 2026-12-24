# flight-bot-winter

One-time Google Flights scrape: BOS round trips to Hong Kong (HKG), Beijing (PEK) and
Shanghai (PVG), departing every day Jan 1 - Feb 28 2027, stays of 14 or 21 days. Each
date pair is searched with Google's per-leg stop filter at 0 (nonstop both ways) and
at 1 (at most one stop each way). 708 searches, about 13 minutes with 4 workers.

    .venv/bin/python run.py            # full run (resumable), then summary
    .venv/bin/python run.py --summary  # rebuild output/summary.txt and data/results.csv

Config: `config/search.yaml`. Raw rows: `data/raw_w*.csv`. Merged: `data/results.csv`.
Summary: `output/summary.txt`. First run: 2026-12-24.

Price page: https://xiangao.github.io/flight-bot-winter/ (`site/index.html`, built by
`code/page.py` from `data/results.csv`; `.github/workflows/pages.yml` deploys `site/` on push).
