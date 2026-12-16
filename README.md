# Pharma · MedTech · AI Live Wall

A stock-exchange style live wall for our "AI research analyst" portfolio project.
It updates itself every morning from free, public, no-registration data. No AI, no API keys.

一个交易所风格的实时大屏。每天早上自动从免费、公开、免注册的数据源更新。不用 AI，也不需要 key。

- Live page 网页: https://hhelenhu1101.github.io/live-wall/
- Design preview 设计预览 (Claude artifact): https://claude.ai/artifact/VFU6mfqfCySMYhh8QoR8qv

## How it works 怎么运转

```
GitHub Actions (every day 11:30 UTC)
  1 fetch_counts.py     count trials / papers / NIH projects per topic   ->  raw/counts.json
  2 fetch_sponsors.py   who leads each topic's trials                   ->  raw/sponsors.json
  3 fetch_latest.py     newest trials (ticker, Watchlist)                ->  raw/latest.json
  4 fetch_preprints.py  medRxiv preprints, last 30 days                  ->  raw/medrxiv_*.json
  5 build_site_data.py  turn raw/ into the page's data                   ->  site/data/wall.json
  6 commit wall.json, then publish site/ on GitHub Pages
```

`raw/` stays on GitHub's machine and is thrown away; only `wall.json` is saved (see `.gitignore`).
原始数据只在 GitHub 的临时机器上，用完就丢；仓库里只存脚本和最后的 wall.json。

## Folders 文件夹

- `site/` — the web page: `index.html` + `data/wall.json`.
- `scripts/` — plain Python (standard library only, nothing to install).
  - `config.py` — the one date everything hangs on (`AS_OF`, default yesterday) and all time windows; polite downloading with retries.
  - `sources.py` — one small function per data source.
  - `topics.py` — the 19 topics, their search queries, and our Watch topics (`WATCH`).
- `.github/workflows/daily-update.yml` — the daily job.

## Run it on your own computer 在自己电脑上跑

```bash
python3 scripts/fetch_counts.py && python3 scripts/fetch_sponsors.py && python3 scripts/fetch_latest.py && python3 scripts/fetch_preprints.py
python3 scripts/build_site_data.py site/data/wall.json
python3 -m http.server 8000 --directory site     # then open http://localhost:8000
```

Optional settings 可选设置: `AS_OF=2026-12-15` (pretend today is another day), `RAW_DIR=somewhere`, `INCLUDE_BIORXIV=1` (adds bioRxiv; slow).

## Data rules 数据规则

Only public, free, no-registration sources: ClinicalTrials.gov v2, PubMed E-utilities (max 3 requests/s),
NIH RePORTER (max 1 request/s), medRxiv/bioRxiv API. Every script waits between calls and retries, and the job
fails (keeping yesterday's page) rather than publishing broken numbers.

## Method 方法

- Growth = the last 12 months vs the 12 months before (rolling window). 同比 = 近12个月 vs 再往前12个月。
- "vs market" = a topic's growth ÷ the whole source's growth. "vs 大盘" = 主题增长 ÷ 整个数据源增长。
- Heat = weighted geometric mean of the "vs market" ratios (trials 1, papers 1, preprints 0.5, NIH 0.5), small counts smoothed.
- Traps we handle: MASH was called NASH before 2023; one company has many names (Janssen = J&J); new drug codes escape keyword search.
