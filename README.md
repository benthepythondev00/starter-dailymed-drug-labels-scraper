# DailyMed Drug Labels Scraper Starter: Python and Node.js CLI for Drug Label SPL Metadata

Look up FDA drug label metadata from DailyMed with the [DailyMed Drug Labels Scraper Apify Actor](https://apify.com/benthepythondev/dailymed-drug-labels-scraper) in one terminal command. Each row returns `set_id`, `title`, `spl_version`, `published_date`, `label_url`, `source` and `scraped_at`, plus starter fields `published_iso_date`, `label_age_days`, `labeler`, `product_title`, `ingredient` and run totals. Python 3.9+ and Node.js 18+ clients share the same flags and have no third-party dependencies. The Actor reads the public keyless `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json` endpoint, so you need only a free Apify API token.

On December 17, 2026 the upstream endpoint reported `total_elements: 1058` for `drug_name=aspirin` and `159044` for an unfiltered request. The Actor sends `page=1` and `pagesize=maxResults`, and DailyMed caps a page at 100 rows, so a run returns at most 100 rows even when `maxResults` is higher. The default input `{"drugName": "aspirin", "maxResults": 3}` returns the first 3 matching labels. When DailyMed returns no rows, the Actor fails the run with `DailyMed returned no matching records. Check the input filters and try again.` (exit code 91); it writes no sentinel row.

Last verified: December 17, 2026 against live Actor `97JSs7OuFX55yGZ2U`, build `1.0.1`, run `LecmJhqkZh40FdawK` (3 rows) and no-match run `aXFgP4ynIouB3wfOA` (FAILED, 0 rows).

## Quick start

1. Create a free Apify account and copy an API token from [Apify Console - API and Integrations](https://console.apify.com/settings/integrations). The Free plan includes $5 of monthly platform usage.
2. Export the token in your shell:

```bash
export APIFY_TOKEN="apify_api_..."
```

3. Fetch the default 3 aspirin labels with Python or Node.js:

```bash
python3 python/dailymed_cli.py
node node/dailymed_cli.mjs
```

4. Fetch 20 metformin labels and write JSON plus CSV:

```bash
python3 python/dailymed_cli.py --drug-name metformin --max-results 20 --output labels.json --csv labels.csv
```

5. Fetch the first 3 newest labels across all drugs (no `drug_name` filter):

```bash
node node/dailymed_cli.mjs --drug-name "" --max-results 3
```

Both commands print a JSON array of label rows. Add `--output labels.json` to save the full rows or `--csv labels.csv` to write a flat table for a spreadsheet, database or join.

### curl equivalent

```bash
curl -sS -X POST "https://api.apify.com/v2/acts/benthepythondev~dailymed-drug-labels-scraper/run-sync-get-dataset-items?maxTotalChargeUsd=0.00605&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"drugName":"aspirin","maxResults":3}'
```

For 20 rows use `maxResults=20` and `maxTotalChargeUsd=0.04005`.

## What is included

| File | Purpose |
| --- | --- |
| `python/dailymed_cli.py` | Zero-dependency Python 3.9+ CLI for `run-sync-get-dataset-items`, with `--drug-name`, dry-run preview, computed charge cap, JSON and CSV output |
| `node/dailymed_cli.mjs` | Zero-dependency Node.js 18+ ESM CLI with the same flags, validation, charge cap and dry-run output |
| `examples/sample-input.json` | Ready input for the default 3 aspirin rows |
| `examples/sample-output.json` | Three real rows from live Actor run `LecmJhqkZh40FdawK` on December 17, 2026 (dataset `dLMV1Ag0Xcnn0ceTe`), plus starter derived fields |
| `tests/test_starter.py` | Offline unit tests for input clamping, cost caps, date and title parsing, derived fields, sentinel filtering, CSV output, sample contracts and both CLIs in dry-run mode |
| `docs/starter-research.md` | Live pricing, adjacent listings, upstream source behavior, NLM data terms and verification notes |
| `schema/input-schema.json` | Input schema copied from the Actor package |
| `schema/dataset-schema.json` | Dataset view schema copied from the Actor package |
| `schema/output-schema.json` | Output schema copied from the Actor package |
| `schema/actor-snapshot.json` | Live Actor identity, per-plan pricing, sample run and no-match run snapshot |
| `skills/dailymed-drug-labels-scraper-starter/SKILL.md` | Agent Skill for coding assistants |
| `llms.txt` | Short machine-readable map for coding agents |

## CLI options

| Option | Python | Node.js | Description |
| --- | --- | --- | --- |
| Drug name | `--drug-name aspirin` | `--drug-name aspirin` | Drug name filter sent to DailyMed as `drug_name`. Default `aspirin`. Pass `--drug-name ""` to omit the filter and read the newest labels across all drugs. |
| Max results | `--max-results 3` | `--max-results 3` | Maximum records saved by the Actor, 1 to 1000 (default 3). DailyMed returns at most 100 rows per page. |
| Spending cap | `--max-charge 0.01` | `--max-charge 0.01` | Sent as Apify `maxTotalChargeUsd`. Default: computed worst case from `maxResults` and memory. |
| Timeout | `--timeout 300` | `--timeout 300` | Apify run timeout in seconds. |
| Memory | `--memory 512` | `--memory 512` | Apify run memory in MB (default 512, keeps `apify-actor-start` at one event). |
| Token | `--token ...` | `--token ...` | Apify token. Default: `APIFY_TOKEN` environment variable. |
| JSON file | `--output labels.json` | `--output labels.json` | Write full rows to a file. |
| CSV file | `--csv labels.csv` | `--csv labels.csv` | Write the flat label table. |
| Dry run | `--dry-run` | `--dry-run` | Print the exact request, input and charge cap without calling Apify. |

Examples:

```bash
# Preview the request and spending cap before running
python3 python/dailymed_cli.py --dry-run

# Filter by drug name and write JSON plus CSV
node node/dailymed_cli.mjs --drug-name metformin --max-results 10 --output metformin.json --csv metformin.csv

# Fetch the newest 20 labels across all drugs
python3 python/dailymed_cli.py --drug-name "" --max-results 20

# Set a lower spending ceiling than the computed worst case
python3 python/dailymed_cli.py --drug-name aspirin --max-results 20 --max-charge 0.02
```

## Output and derived fields

Every row keeps the Actor fields:

| Field | Meaning |
| --- | --- |
| `set_id` | DailyMed SPL set identifier (UUID), stable across label versions. |
| `title` | Full SPL title, usually `PRODUCT (INGREDIENT) FORM [LABELER]`. |
| `spl_version` | SPL version number reported by DailyMed. |
| `published_date` | Publication date text from DailyMed, for example `Dec 16, 2026`. |
| `label_url` | Direct DailyMed label page, `https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}`. |
| `source` | Constant `DailyMed`. |
| `scraped_at` | UTC ISO timestamp when the Actor built the row. |

The starter adds fields that make a label export easier to join, filter and load into a spreadsheet or database:

| Field | Meaning |
| --- | --- |
| `published_iso_date` | `published_date` parsed to `YYYY-MM-DD`, or `null` when the text is missing or unrecognized |
| `label_age_days` | Whole days between `published_iso_date` and the UTC date of `scraped_at`, clamped to 0, or `null` when either date is unusable |
| `labeler` | Text inside the trailing `[...]` segment of `title`, or `null` when the title has no bracket segment |
| `product_title` | `title` without the trailing `[labeler]` segment, or `null` when `title` is empty |
| `ingredient` | Last non-empty parenthetical group in `product_title`, which is the active ingredient on standard SPL titles, or `null` when the title has no parentheses |
| `records_returned` | Number of label rows in the run, excluding any sentinel row |
| `newest_published_date` | Latest `published_iso_date` in the run, or `null` |
| `oldest_published_date` | Earliest `published_iso_date` in the run, or `null` |
| `distinct_labelers` | Count of distinct non-empty `labeler` values in the run |
| `max_spl_version` | Largest integer `spl_version` in the run, or `null` when none parses as an integer |

The Actor stores the upstream SPL values as it receives them. The starter preserves every Actor field and adds the derived fields rather than rewriting Actor output.

## Filter, pagination and empty-result behavior

The Actor sends `GET https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json` with `page=1`, `pagesize=maxResults` and, when `drugName` is non-empty, `drug_name={drugName}`. The `drugName` filter runs server-side in DailyMed. On December 17, 2026 `drug_name=aspirin` reported `total_elements: 1058` and an omitted filter reported `total_elements: 159044`.

DailyMed caps `pagesize` at 100 rows: a request with `pagesize=1000` answered with `elements_per_page: 100` and 100 rows. The Actor requests page 1 only and does not paginate, so a run returns at most 100 rows even when `maxResults` is above 100. Set `maxResults` above 100 only if you accept that ceiling, and narrow `drugName` or query the DailyMed API directly when you need more than 100 matches.

DailyMed sorts results by its own relevance and publication rules. For `drug_name=aspirin` on December 17, 2026 the first rows had `published_date: "Dec 16, 2026"`, matching the endpoint's `db_published_date: "Dec 16, 2026 07:57:03PM EST"`. Newly published labels can appear first, but do not treat the ordering as a guaranteed sort when a monitor depends on it; sort by `published_iso_date` or `spl_version` in your own code.

When DailyMed returns no rows, the Actor raises an error and the run finishes FAILED:

```text
DailyMed returned no matching records. Check the input filters and try again.
```

Run `aXFgP4ynIouB3wfOA` returned that error with exit code 91 for `{"drugName":"zzzznosuchdrugxyzq","maxResults":3}`. There is no `no_results` dataset row in this Actor. Both CLIs surface the Apify error and exit non-zero. If a future build writes a `{"status": "no_results"}` sentinel row, the starter filters it out before output.

## Cost formula

The Actor uses pay-per-event pricing with no monthly fee:

| Event | Free | Bronze | Silver | Gold | Platinum | Diamond |
| --- | --- | --- | --- | --- | --- | --- |
| `apify-actor-start` | $0.00005 | $0.000045 | $0.0000425 | $0.00004 | $0.0000375 | $0.000035 |
| `apify-default-dataset-item` | $0.002 | $0.0018 | $0.0017 | $0.0016 | $0.0015 | $0.0014 |

The Free plan price is $2.00 per 1,000 results. The Store page lists "from $1.60 / 1,000 results", which is the Gold plan rate; the Diamond plan rate is $1.40 per 1,000 results. The start event is charged once per GB of memory, minimum one event.

The starter requests `memory=512` so the start event is charged once and sends `maxTotalChargeUsd` equal to `ceil(memory / 1024) * $0.00005 + maxResults * $0.002` on the Free plan. For the default `maxResults=3` the cap is `$0.00605`; for `maxResults=1` it is `$0.00205`; for `maxResults=20` it is `$0.04005`; for the schema maximum `maxResults=1000` it is `$2.00005`. The live 3-row sample run `LecmJhqkZh40FdawK` used `$0.000132`. The cap is a ceiling, not a fixed charge: Apify charges only for the result rows the Actor actually saves, and a failed no-match run still shows a small platform usage charge in the run record (no result events). Use `--dry-run` to inspect the exact request and cap before running, and `--max-charge` to set your own lower ceiling.

## What the Actor does, and what it does not do

The Actor validates `maxResults` as an integer clamped to 1 to 1000 (default 3), reads `drugName` from the input, and sends a GET request to `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json` with a 90 second timeout, a descriptive User-Agent and redirects enabled. It retries transient timeouts, 408, 425, 429, 500, 502, 503 and 504 responses up to 4 attempts with linear backoff (2, 4 and 6 seconds). It maps `setid` to `set_id`, `title`, `spl_version` and `published_date`, builds `label_url` from `set_id`, adds `source` (`DailyMed`) and `scraped_at` (UTC ISO timestamp), slices to `maxResults` and saves each row separately to the default dataset. A missing response or zero rows raises `RuntimeError` and fails the run.

It does not return full label sections (indications, warnings, dosage), NDC package codes, pack sizes, ingredients from DailyMed product detail, label version history, or archived labels. It does not paginate beyond page 1. It does not require a DailyMed account, login or API key.

## Data rights and attribution

DailyMed is a service of the U.S. National Library of Medicine (NLM), part of NIH. The Actor reads the public [DailyMed web services API](https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm) with GET requests and returns metadata from that endpoint.

The [NLM Terms and Conditions](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html) checked on December 17, 2026 state that no charges, usage fees or royalties are paid to NLM for the data. Users of the data agree to acknowledge NLM as the source by including the phrase "Courtesy of the U.S. National Library of Medicine" in a clear and conspicuous manner, and not to indicate or imply that NLM has endorsed their products, services or applications. Users who republish or redistribute the data agree to maintain the most current version or state clearly that the product or service does not reflect the most current or accurate data from NLM. NLM makes no warranties about accuracy or completeness and reserves the right to change the type and format of its machine-readable data.

The [NLM Web Policies](https://www.nlm.nih.gov/web_policies.html) page also notes that it is the user's responsibility to determine and satisfy copyright or other use restrictions for materials that are not in the public domain, and that NLM does not endorse commercial products or services. Drug label content is regulated labeling, not medical advice; verify any consequential clinical, legal or compliance decision against the linked label page and a qualified professional.

Preserve `set_id`, `label_url`, `source` and `scraped_at` when republishing rows, include the NLM source acknowledgment, and check the current NLM terms and DailyMed API documentation before commercial redistribution. This starter is an independent MIT-licensed project and is not affiliated with or endorsed by NLM, NIH, HHS or Apify.

## Who is this for?

Health-data engineers building a drug label catalogue or pharmacovigilance monitor; researchers tracking SPL versions and publication dates; terminology and pharmacovigilance teams joining labels to NDC or RxNorm data by `set_id`; data analysts exporting a quick CSV snapshot; and spreadsheet users who want clean DailyMed label metadata without writing an API client by hand.

## FAQ

### What is the DailyMed Drug Labels Scraper API?

It is an Apify Actor that returns drug label SPL metadata rows from DailyMed as normalized JSON. Each row contains `set_id`, `title`, `spl_version`, `published_date`, `label_url`, `source` and `scraped_at`. You call it with a free Apify API token; the public DailyMed endpoint needs no key.

### What does the `drugName` filter do?

The Actor passes `drugName` to DailyMed as the `drug_name` query parameter and DailyMed performs the search server-side. `aspirin` reported 1,058 matching SPLs on December 17, 2026. If `drugName` is empty or omitted, the Actor leaves `drug_name` out and DailyMed returns the newest labels across all drugs (159,044 total on December 17, 2026).

### Why does `maxResults=1000` not return 1,000 rows?

DailyMed caps a page at 100 rows, and the Actor requests page 1 only. A request with `pagesize=1000` on December 17, 2026 returned `elements_per_page: 100` with 100 rows. The schema allows `maxResults` up to 1,000, but one run cannot return more than 100 rows. Use a narrower `drugName` or the DailyMed API's paging for larger exports.

### What happens when no label matches?

The Actor fails the run with `RuntimeError: DailyMed returned no matching records. Check the input filters and try again.` and exit code 91. It does not write a `no_results` row. Run `aXFgP4ynIouB3wfOA` with `{"drugName":"zzzznosuchdrugxyzq","maxResults":3}` finished FAILED on December 17, 2026. Both CLIs exit non-zero with the API error.

### How does the starter parse the labeler and ingredient from `title`?

Standard SPL titles look like `PRODUCT (INGREDIENT) FORM [LABELER]`. The starter sets `labeler` to the text inside the trailing `[...]`, `product_title` to the title without that segment, and `ingredient` to the last non-empty parenthetical group in `product_title`. Titles without brackets or parentheses return `null` for the missing parts instead of guessing. For `FAMILY WELLNESS PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT [FAMILY WELLNESS SERVICES, INC.]` the starter returns labeler `FAMILY WELLNESS SERVICES, INC.`, product title `FAMILY WELLNESS PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT` and ingredient `ASPIRIN`.

### How is `label_age_days` computed?

It is the whole-day difference between `published_iso_date` and the UTC date of `scraped_at`, clamped to 0. The three rows in `examples/sample-output.json` were published `Dec 16, 2026` and scraped on `2026-12-17`, so `label_age_days` is `1`. Missing or unrecognized dates return `null`.

### How much does a run cost?

On the Apify Free plan, `$0.00005` for the start event plus `$0.002` per result row ($2.00 per 1,000 results). The starter's default `maxResults=3` sets a worst-case cap of `$0.00605`, while `maxResults=20` sets `$0.04005` and `maxResults=1000` sets `$2.00005`. The Store page lists "from $1.60 / 1,000 results" on the Gold plan. Preview the request with `--dry-run` before running.

### Can I export the rows to CSV?

Yes. Add `--csv labels.csv`. The CSV columns are `set_id, title, spl_version, published_date, label_url, source, scraped_at, published_iso_date, label_age_days, labeler, product_title, ingredient, records_returned, newest_published_date, oldest_published_date, distinct_labelers, max_spl_version`.

### Does the Actor need a DailyMed account or API key?

No. The Actor reads the public `dailymed.nlm.nih.gov` SPL service without a DailyMed key. You need only a free Apify API token. NLM's terms still apply to how you use and republish the data.

### Can I schedule it or run it from a workflow?

Yes. Save an Apify task with your `drugName` and `maxResults`, schedule it in Apify, or call the documented Apify API endpoint from your own service, cron job, n8n, Make or Zapier. Both scripts have no third-party dependencies and exit non-zero on input or API errors. A scheduled monitor should keep `maxResults` at or below 100 and compare `set_id`, `spl_version` and `published_iso_date` between runs.

### Is this an official product of NLM, NIH or DailyMed?

No. This is an independent MIT-licensed starter and an independent Apify Actor that read the public DailyMed API. It is not affiliated with or endorsed by the U.S. National Library of Medicine, NIH, HHS or Apify. Check the current NLM terms and DailyMed API documentation before commercial use or redistribution.

## Attribution and data source

- Apify Actor: [DailyMed Drug Labels Scraper - SPL Metadata](https://apify.com/benthepythondev/dailymed-drug-labels-scraper)
- Upstream source: [DailyMed](https://dailymed.nlm.nih.gov/dailymed/)
- Upstream endpoint used by the Actor: [DailyMed SPL web service](https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=aspirin&page=1&pagesize=3)
- DailyMed web services documentation: [Application Development Support: Web Services](https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm)
- NLM terms and policies: [NLM Terms and Conditions](https://www.nlm.nih.gov/databases/download/terms_and_conditions.html), [NLM Web Policies](https://www.nlm.nih.gov/web_policies.html)
- Independent MIT-licensed starter, not an official NLM, NIH, DailyMed or Apify product.

## Related links

- [DailyMed Drug Labels Scraper on Apify Store](https://apify.com/benthepythondev/dailymed-drug-labels-scraper)
- [Actor markdown twin](https://apify.com/benthepythondev/dailymed-drug-labels-scraper.md)
- [Actor OpenAPI definition](https://apify.com/benthepythondev/dailymed-drug-labels-scraper/api/openapi)
- [Apify API token and integrations](https://console.apify.com/settings/integrations)
- [Apify run-sync-get-dataset-items API](https://docs.apify.com/api/v2#/reference/actors/run-collection/run-sync-get-dataset-items)
- [Other Apify Actors by benthepythondev](https://apify.com/benthepythondev)
- [OpenFDA Drug Intelligence - Adverse Events + AI](https://apify.com/benthepythondev/openfda-drug-intelligence)
- [OpenFDA Scraper](https://apify.com/benthepythondev/openfda-scraper)
- [ClinicalTrials.gov Scraper](https://apify.com/benthepythondev/clinicaltrials-gov-scraper)

## Development

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

The tests call no external API. Live checks use `APIFY_TOKEN`, and `--dry-run` never reads it. MIT licensed.
