# DailyMed Drug Labels Scraper starter: research and verification notes

Checked on 2026-12-17 against the live Apify API, the live Actor build, the Actor source, the public DailyMed SPL API, NLM documentation and live Actor runs.

## Product facts

- Actor: `benthepythondev/dailymed-drug-labels-scraper` (id `97JSs7OuFX55yGZ2U`), page https://apify.com/benthepythondev/dailymed-drug-labels-scraper
- Live title: "DailyMed Drug Labels Scraper - SPL Metadata"
- Actor stats from the live API before this job's verification runs on 2026-12-17: 131 total runs, 2 total users, 1 monthly user (30 day and 90 day), 29 of 29 public runs succeeded in the last 30 days, no ratings or written reviews, 0 bookmarks
- Created 2026-07-16, last modified 2026-11-16; the only build is `1.0.1` (`j6ucfPgku6moFp2kw`, finished 2026-07-16T15:16:30.935Z)
- Default run options on the Actor: build `latest`, timeout 300 seconds, memory 512 MB (the starter pins `memory=512` so the start event is charged once)
- Input schema: `drugName` (string, default and prefill `aspirin`) and `maxResults` (integer 1 to 1000, default and prefill 3)
- Output: one row per matched SPL with `set_id`, `title`, `spl_version`, `published_date`, `label_url`, `source` and `scraped_at`. The live sample run rows match those 7 fields; the dataset schema view lists only 6 of them and leaves `label_url` out, so the starter documents all 7 fields its CLIs see.
- Live sample run used for example rows: run `LecmJhqkZh40FdawK`, dataset `dLMV1Ag0Xcnn0ceTe`, started 2026-12-17T01:40:50.777Z, finished 2026-12-17T01:40:53.813Z, build 1.0.1, SUCCEEDED, 3 rows for `{"drugName":"aspirin","maxResults":3}`, usage $0.000132
- Live no-match run: run `aXFgP4ynIouB3wfOA`, dataset `K2AYKWCkLhlcHBsjS`, started 2026-12-17T01:41:13.667Z, finished 2026-12-17T01:41:16.620Z, build 1.0.1, FAILED with exit code 91 and `RuntimeError: DailyMed returned no matching records. Check the input filters and try again.` for `{"drugName":"zzzznosuchdrugxyzq","maxResults":3}`, 0 rows

### Live pricing (pay per event, per plan)

| Event | Free | Bronze | Silver | Gold | Platinum | Diamond |
| --- | --- | --- | --- | --- | --- | --- |
| `apify-actor-start` | $0.00005 | $0.000045 | $0.0000425 | $0.00004 | $0.0000375 | $0.000035 |
| `apify-default-dataset-item` | $0.002 | $0.0018 | $0.0017 | $0.0016 | $0.0015 | $0.0014 |

The Free plan price is $2.00 per 1,000 results. The Store page lists "from $1.60 / 1,000 results", which is the Gold plan rate. The Diamond plan rate is $1.40 per 1,000 results. The start event is charged once per GB of memory, minimum one event. The pricing started on 2026-07-16 and plan tiers were added on 2026-08-02.

## Source behavior verified from dailymed-drug-labels-scraper/apify-actor/src/main.py

- Validates `maxResults` as an integer clamped to 1 to 1000 (default 3).
- Sends a GET request to `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json` with `page=1`, `pagesize={maxResults}` and `drug_name={drugName}` when `drugName` is non-empty. Empty or missing `drugName` is dropped from the params instead of sent as an empty string.
- Uses a 90 second timeout, redirects enabled, a User-Agent of `benthepythondev Apify Actor/1.0 (+https://apify.com/benthepythondev)` and retries transient timeouts, 408, 425, 429, 500, 502, 503 and 504 responses up to 4 attempts with linear backoff (2, 4 and 6 seconds).
- Reads rows from `data` and maps `setid` to `set_id`, `title`, `spl_version` and `published_date`. Computes `label_url` as `https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}`.
- Adds `source` (`DailyMed`) and `scraped_at` (UTC ISO timestamp), slices to `maxResults`, then saves each row separately to the default dataset.
- A missing usable response after retries raises `RuntimeError`. A response with no matching rows raises `RuntimeError` as well; the Actor does not write a `no_results` sentinel row.
- Uses no proxy, no upstream key, no DailyMed account and no pagination. It does not fetch full label sections, NDC codes, version history or archived labels.

## Live upstream probes (2026-12-17)

- `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=aspirin&page=1&pagesize=3` answered HTTP 200 with `total_elements: 1058`, `total_pages: 353`, `elements_per_page: 3`, `db_published_date: "Dec 16, 2026 07:57:03PM EST"` and `next_page_url` pointing at page 2. The first three rows were published `Dec 16, 2026`: FAMILY WELLNESS PAIN RELIEVER (ASPIRIN), CVS EFFERVESCENT PAIN RELIEVER (ASPIRIN) and EQUALINE EFFERVESCENT PAIN RELIEVER (ASPIRIN).
- `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=aspirin&page=1&pagesize=1000` answered HTTP 200 with `elements_per_page: 100` and 100 rows, so DailyMed caps a page at 100 rows. Since the Actor requests page 1 only, one run returns at most 100 rows even when `maxResults` is 101 to 1000.
- `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=zzzznosuchdrugxyzq&page=1&pagesize=3` answered HTTP 200 with `data: []`, `total_elements: 0`, `total_pages: 0`; the Actor turns that into the FAILED run above.
- `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?page=1&pagesize=5` (no `drug_name`) answered HTTP 200 with `total_elements: 159044` and five rows published `Dec 16, 2026`, starting with MESALAMINE (MESALAMINE) SUPPOSITORY, MESALAMINE (MESALAMINE) TABLET, DELAYED RELEASE and NIGHTTIME RELIEF COLD AND FLU (ACETAMINOPHEN, DEXTROMETHORPHAN HBR, ...).
- In the 100-row aspirin sample, `published_date` was `Mon D, YYYY` text on all 100 rows, and 82 of 100 titles had at least one parenthesized segment; 18 had none, for example `ASPIRIN TABLET [ADVANCE PHARMACEUTICAL INC.]`. One title had two parenthetical groups: `GENCARE-ASPIRIN LOW DOSE PAIN RELIEVER (NSAID) (ASPIRIN) TABLET [PIONEER LIFE SCIENCES, LLC]`. The starter's parser therefore treats a parenthetical group as optional, uses the last group as `ingredient`, and returns `null` instead of guessing when segments are absent.
- Actor page, markdown twin, OpenAPI definition, builder profile, DailyMed home page, DailyMed web services page, NLM Terms and Conditions and NLM Web Policies answered HTTP 200.

## Adjacent and competing Store listings (Apify Store API, 2026-12-17)

Store searches for `dailymed`, `drug label` and `openfda` returned several DailyMed SPL actors plus openFDA alternatives. Direct DailyMed listings were small: each had 0 to 2 monthly users and none had reviews. Our Actor had 2 total users, 1 in 30 days and 29 of 29 public runs succeeded in the last 30 days, so discovery and first-run clarity are the main gaps.

| Actor | Price on Free plan | Users (total / 30d) | Rating | Notes |
| --- | --- | --- | --- | --- |
| https://apify.com/chrisp1211/drug-label-scraper-max | $0.0008 per record, no start fee | 3 / 2 | No ratings | DailyMed label setid, title, SPL version, published date, drug name and query; failed and empty runs free; 123 runs |
| https://apify.com/lulzasaur/dailymed-scraper | $0.00005 start plus $0.01 per result | 2 / 1 | No ratings | DailyMed REST search plus HTML detail parsing: ingredients, dosage forms, NDCs, labelers; 169 runs |
| https://apify.com/acquistion-automation/dailymed-drug-labels-scraper | $0.0085 per result on Free ($0.0075 at the top tier) | 2 / 1 | No ratings | DailyMed index catalogue with labeler, set id, SPL version, link, packaging indicators; 47 runs |
| https://apify.com/scrapers_lat/dailymed-drug-labels-scraper | $0.018 per result on Free plus details $0.0088 and AI summary $0.0132 | 2 / 1 | No ratings | Drug name, manufacturer or NDC search; ingredients, dosage form, labeler, NDC packaging, optional AI summary; 102 runs |
| https://apify.com/plainkitbin/dailymed-spl-labels | $0.0008 per row on Free ($0.000557 at the top tier) | 2 / 1 | No ratings | DailyMed REST API rows with set ID, title, labeler, SPL version and published date; 40 runs |
| https://apify.com/pj_pai/dailymed-label-lookup | $0.001 per label | 2 / 1 | No ratings | DailyMed lookup by name, NDC or setid with NDCs, ingredients and packaging; 18 runs |
| https://apify.com/neuton/openfda-drug-labels-scraper | $0.003 per result | 3 / 2 | No ratings | openFDA labeling API with warnings, indications, dosage text, NDCs and SPL identifiers; 110 runs |
| https://apify.com/benthepythondev/dailymed-drug-labels-scraper | $0.00005 start plus $0.002 per result ($2.00 per 1,000; Gold $0.0016) | 2 / 1 | No ratings | This Actor: 7 output fields, server-side DailyMed drug_name search, fails clearly on no match; 131 runs before this job's verification runs |

The Store API does not return written review text for these listings and none of the DailyMed listings had a written review. Direct DailyMed competitors are priced between $0.0008 and $0.018 per label on Free, so our $0.002 per result is cheaper than most of the enriched listings and above the two $0.0008 metadata-only listings. The starter competes on first-run clarity and a computed spending cap rather than on price alone.

## Voice of the customer and market context

- FDA Food Recalls Scraper review (5.0 from 1 review) by gerald_o_cto, 6 months ago: "Already tested all the openFDA scrapers from these users and it's the only one on apify with this level of care and attention to detail!" at https://apify.com/scrapers_lat/openfda-food-recalls-scraper/reviews
- No DailyMed listing in the Store API had a written review on 2026-12-17, so no DailyMed review quote exists to cite.
- Apify buyer preferences recorded in the engine playbook: buyers value clean data, per-run spending caps and easy API or workflow use, and dislike costs that climb at scale and runs without a cost estimate (https://www.trustpilot.com/review/apify.com?page=3).

The starter answers these signals with a computed `maxTotalChargeUsd` cap, a `--dry-run` preview, zero-dependency CLIs, derived join and freshness fields, explicit handling of the Actor's FAILED no-match result and a plain statement of the 100-row page cap. Exact category revenue and conversion rates are not public, so this research makes no revenue claim.

## Data rights and attribution

- The Actor calls the official public DailyMed web service at `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json` without a key. The DailyMed web services documentation states the service supports only HTTP GET, returns XML or JSON depending on the extension, and is versioned at v2.
- The NLM Terms and Conditions page at https://www.nlm.nih.gov/databases/download/terms_and_conditions.html states: "No charges, usage fees or royalties are paid to NLM for this data." Users agree to acknowledge NLM as the source by including the phrase "Courtesy of the U.S. National Library of Medicine" in a clear and conspicuous manner, and not to indicate or imply that NLM has endorsed their products, services or applications. Users who republish or redistribute agree to maintain the most current version or state clearly that the product does not reflect the most current data. NLM makes no warranties about accuracy or completeness and reserves the right to change the type and format of its machine-readable data.
- The NLM Web Policies page at https://www.nlm.nih.gov/web_policies.html states it is the user's responsibility to determine and satisfy copyright or other use restrictions for materials that are not in the public domain, and that NLM does not endorse commercial products or services.
- Drug label metadata is regulated labeling, not medical advice. The README and SKILL tell readers to verify consequential decisions against the linked label page and a qualified professional, and to preserve `source`, `scraped_at`, `set_id` and `label_url`.
- Every row preserves `source` and `scraped_at`. The starter links only to Apify pages, Apify API documentation, DailyMed pages and NLM pages. It copies no competitor code, branding, listing text or review content into the package.
- The Actor package metadata paths in `.actor/actor.json` were changed from `./Dockerfile` and `./README.md` to `../Dockerfile` and `../README.md` so apify-cli accepts the package layout where the Dockerfile and README sit at the package root. The Actor source and Store listing text were not changed.

## Why a starter for this actor

- No public starter repository existed for this actor: `gh api repos/benthepythondev00/starter-dailymed-drug-labels-scraper` returned 404 on 2026-12-17, and no DailyMed starter directory existed under `_marketing/ecosystem/`.
- The Actor had 1 monthly user and 2 total users while 29 of 29 public runs succeeded in the last 30 days. Direct DailyMed listings also had 1 to 2 monthly users, so the gap is discovery and a clear first run rather than reliability.
- The default input returns 3 of 1,058 aspirin labels from one DailyMed page. The starter makes the `drugName` and `maxResults` behavior explicit, shows `--drug-name ""` for unfiltered newest labels, exposes the 100-row page cap, adds a cost cap preview and explains that a no-match run FAILS rather than returning a sentinel row.
- The Actor returns 7 SPL fields. The starter adds `published_iso_date`, `label_age_days`, `labeler`, `product_title`, `ingredient` and run-level totals so joins, freshness checks and spreadsheet exports need less glue code.

## What the starter adds beyond the raw Actor

| Field | Rule |
| --- | --- |
| `published_iso_date` | `published_date` parsed from `Mon D, YYYY` text to `YYYY-MM-DD`; `null` when missing or unrecognized |
| `label_age_days` | Whole days from `published_iso_date` to the UTC date of `scraped_at`, clamped to 0; `null` when either date is unusable |
| `labeler` | Text inside the trailing `[...]` segment of `title`; `null` when absent |
| `product_title` | `title` without the trailing `[labeler]` segment; `null` when `title` is empty |
| `ingredient` | Last non-empty parenthetical group in `product_title`; `null` when the title has no parentheses |
| `records_returned` | Number of label rows in the run, excluding any sentinel row |
| `newest_published_date` | Latest `published_iso_date` in the run, or `null` |
| `oldest_published_date` | Earliest `published_iso_date` in the run, or `null` |
| `distinct_labelers` | Count of distinct non-empty `labeler` values in the run |
| `max_spl_version` | Largest integer `spl_version` in the run, or `null` when none parses as an integer |

The CLIs also clamp `maxResults` to 1 to 1000, default `drugName` to `aspirin`, accept a trimmed drug name and an empty drug name, compute the Free-plan worst-case `maxTotalChargeUsd` from `maxResults` and memory, set `memory=512` so the start event is one event, support JSON and CSV output and print the exact request with `--dry-run` without reading `APIFY_TOKEN`.

## Verified commands

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 python/dailymed_cli.py --drug-name aspirin --max-results 3 --dry-run
node node/dailymed_cli.mjs --drug-name metformin --max-results 20 --dry-run
```

## Sources

- https://apify.com/benthepythondev/dailymed-drug-labels-scraper
- https://api.apify.com/v2/acts/97JSs7OuFX55yGZ2U
- https://apify.com/benthepythondev/dailymed-drug-labels-scraper.md
- https://apify.com/benthepythondev/dailymed-drug-labels-scraper/api/openapi
- https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=aspirin&page=1&pagesize=3
- https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm
- https://dailymed.nlm.nih.gov/dailymed/
- https://www.nlm.nih.gov/databases/download/terms_and_conditions.html
- https://www.nlm.nih.gov/web_policies.html
- https://apify.com/chrisp1211/drug-label-scraper-max
- https://apify.com/lulzasaur/dailymed-scraper
- https://apify.com/acquistion-automation/dailymed-drug-labels-scraper
- https://apify.com/scrapers_lat/dailymed-drug-labels-scraper
- https://apify.com/plainkitbin/dailymed-spl-labels
- https://apify.com/pj_pai/dailymed-label-lookup
- https://apify.com/neuton/openfda-drug-labels-scraper
- https://apify.com/scrapers_lat/openfda-food-recalls-scraper/reviews
- https://www.trustpilot.com/review/apify.com?page=3
- https://docs.apify.com/platform/actors/monetize/pay-per-event
