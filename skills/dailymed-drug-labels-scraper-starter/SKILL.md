---
name: dailymed-drug-labels-scraper-starter
description: Look up FDA drug label SPL metadata from DailyMed with the DailyMed Drug Labels Scraper Apify Actor. Returns JSON rows with set_id, title, spl_version, published_date, label_url, source, scraped_at plus derived published_iso_date, label_age_days, labeler, product_title, ingredient and run totals. Use for drug label catalogues, SPL version monitors, CSV exports and agent workflows in Python or Node.js. No DailyMed API key needed.
---

# DailyMed Drug Labels Scraper Starter

## What this skill does

This skill runs the public [DailyMed Drug Labels Scraper Apify Actor](https://apify.com/benthepythondev/dailymed-drug-labels-scraper) and returns drug label SPL metadata from DailyMed as structured JSON. Each row carries `set_id`, `title`, `spl_version`, `published_date`, `label_url`, `source` and `scraped_at` plus starter fields `published_iso_date`, `label_age_days`, `labeler`, `product_title`, `ingredient`, `records_returned`, `newest_published_date`, `oldest_published_date`, `distinct_labelers` and `max_spl_version`. The Actor reads the public keyless `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json` endpoint, so only a free Apify token is needed.

Use it when a task asks for DailyMed drug label metadata, SPL set IDs, label publication dates or SPL version numbers, or a CSV of label rows for a catalogue, dashboard, database or agent workflow. The Actor sends `drug_name` from `drugName`, requests `page=1` and `pagesize=maxResults`, and saves at most `maxResults` rows (default 3, schema maximum 1000). DailyMed caps a page at 100 rows, so one run returns at most 100 rows. The Actor fails the run when DailyMed returns no rows. It does not return full label text sections, NDC codes, label version history or archived labels, and it does not paginate beyond page 1.

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/settings/integrations) and export it as `APIFY_TOKEN`.
2. Run the bundled starter from this repository:

```bash
python3 python/dailymed_cli.py --drug-name aspirin --max-results 3 --output labels.json --csv labels.csv
```

3. Or call the Actor directly:

```bash
curl -sS -X POST "https://api.apify.com/v2/acts/benthepythondev~dailymed-drug-labels-scraper/run-sync-get-dataset-items?maxTotalChargeUsd=0.00605&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"drugName":"aspirin","maxResults":3}'
```

4. Or use the Node.js client with the same flags:

```bash
node node/dailymed_cli.mjs --drug-name aspirin --max-results 3 --output labels.json --csv labels.csv
```

## Inputs

| Field | Type | Notes |
| --- | --- | --- |
| `drugName` | string | Drug name filter sent to DailyMed as `drug_name`. Actor default and prefill is `aspirin`; pass `--drug-name ""` in the CLI to omit the filter and read newest labels across all drugs. |
| `maxResults` | integer | 1 to 1000 records. Actor default and prefill is 3. DailyMed returns at most 100 rows per page, so one run returns at most 100 rows. |

The CLI also accepts `--max-charge`, `--timeout`, `--memory`, `--token`, `--output`, `--csv` and `--dry-run`.

## Output fields

| Field | Meaning |
| --- | --- |
| `set_id` | DailyMed SPL set identifier (UUID), stable across label versions. |
| `title` | Full SPL title, usually `PRODUCT (INGREDIENT) FORM [LABELER]`. |
| `spl_version` | SPL version number reported by DailyMed. |
| `published_date` | Publication date text from DailyMed, for example `Dec 16, 2026`. |
| `label_url` | Direct DailyMed label page, `https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}`. |
| `source` | Constant `DailyMed`. |
| `scraped_at` | UTC ISO timestamp when the Actor built the row. |
| `published_iso_date` | `published_date` parsed to `YYYY-MM-DD`, or `null` when missing or unrecognized. |
| `label_age_days` | Whole days between `published_iso_date` and the UTC date of `scraped_at`, clamped to 0, or `null` when either date is unusable. |
| `labeler` | Text inside the trailing `[...]` segment of `title`, or `null` when absent. |
| `product_title` | `title` without the trailing `[labeler]` segment, or `null` when `title` is empty. |
| `ingredient` | Last non-empty parenthetical group in `product_title`, or `null` when the title has no parentheses. |
| `records_returned` | Number of label rows in the run, excluding any sentinel row. |
| `newest_published_date` | Latest `published_iso_date` in the run, or `null`. |
| `oldest_published_date` | Earliest `published_iso_date` in the run, or `null`. |
| `distinct_labelers` | Count of distinct non-empty `labeler` values in the run. |
| `max_spl_version` | Largest integer `spl_version` in the run, or `null`. |

## Cost rule

The Free Apify plan charges $0.002 per result ($2.00 per 1,000 results) plus a $0.00005 Actor Start event. Gold plans pay $0.0016 per result ($1.60 per 1,000 from the Store page) and $0.00004 per start event; Diamond is $0.0014 per result. The starter computes `maxTotalChargeUsd` from `maxResults` and memory, sets `memory=512` so the start event is charged once, and prints the request with `--dry-run` before spending. Default `maxResults=3` caps at `$0.00605`; `maxResults=20` caps at `$0.04005`; `maxResults=1000` caps at `$2.00005`. Apify charges only for rows actually saved.

## Limits and data quirks

On December 17, 2026 `drug_name=aspirin` reported `total_elements: 1058`, and an omitted filter reported `total_elements: 159044`. A request with `pagesize=1000` answered with `elements_per_page: 100` and 100 rows. The Actor requests page 1 only, so it returns at most 100 rows even when `maxResults` is larger. When DailyMed returns no rows, the Actor raises `RuntimeError: DailyMed returned no matching records. Check the input filters and try again.` and finishes FAILED (verified run `aXFgP4ynIouB3wfOA`); there is no `no_results` dataset row. The CLI exits non-zero with that error. Titles vary: some have no parenthetical ingredient segment, so `ingredient` is `null` for those rows instead of a guess.

## Data rights

DailyMed is a service of the U.S. National Library of Medicine. The Actor reads the public DailyMed web services API. The [NLM Terms and Conditions](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html) state no charges, usage fees or royalties are paid to NLM; users agree to acknowledge NLM as the source with the phrase "Courtesy of the U.S. National Library of Medicine" in a clear and conspicuous manner, not to imply NLM endorsement, and to maintain the most current version or state that data may not be current. See the [DailyMed web services documentation](https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm) and [NLM Web Policies](https://www.nlm.nih.gov/web_policies.html) before commercial use or redistribution. Drug label content is not medical advice; verify consequential decisions against the linked label page. Preserve `source` and `scraped_at` when republishing.

## Files

- `python/dailymed_cli.py` and `node/dailymed_cli.mjs`: zero-dependency CLIs with `--drug-name`, `--dry-run`, `--output` and `--csv`
- `examples/sample-input.json` and `examples/sample-output.json`: real input and three rows from live run `LecmJhqkZh40FdawK`
- `docs/starter-research.md`: live pricing, adjacent listings, NLM data terms and verification notes
- `schema/`: input, dataset, output and actor snapshot JSON
- `llms.txt`: compact repository map
