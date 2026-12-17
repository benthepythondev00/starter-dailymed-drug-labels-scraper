import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import dailymed_cli  # noqa: E402

RAW_ROWS = [
    {
        "set_id": "075e19f4-1a58-aedd-e063-6294a90af708",
        "title": "FAMILY WELLNESS PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT [FAMILY WELLNESS SERVICES, INC.]",
        "spl_version": 3,
        "published_date": "Dec 16, 2026",
        "label_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=075e19f4-1a58-aedd-e063-6294a90af708",
        "source": "DailyMed",
        "scraped_at": "2026-12-17T01:40:53.488667+00:00",
    },
    {
        "set_id": "0761147f-1337-606e-e063-6394a90abd5d",
        "title": "CVS EFFERVESCENT PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT [CVS PHARMACY]",
        "spl_version": 3,
        "published_date": "Dec 16, 2026",
        "label_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=0761147f-1337-606e-e063-6394a90abd5d",
        "source": "DailyMed",
        "scraped_at": "2026-12-17T01:40:53.488697+00:00",
    },
    {
        "set_id": "0761299a-e913-7665-e063-6394a90a6003",
        "title": "EQUALINE EFFERVESCENT PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT [UNITED NATURAL FOODS, INC. DBA UNFI]",
        "spl_version": 3,
        "published_date": "Dec 16, 2026",
        "label_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=0761299a-e913-7665-e063-6394a90a6003",
        "source": "DailyMed",
        "scraped_at": "2026-12-17T01:40:53.488710+00:00",
    },
]

INCOMPLETE_ROW = {
    "set_id": "",
    "title": "Draft label",
    "spl_version": "not-a-version",
    "published_date": "not-a-date",
    "label_url": None,
    "source": "DailyMed",
    "scraped_at": "not-a-date",
}


class DailyMedStarterTests(unittest.TestCase):
    def test_build_input_defaults_and_clamping(self) -> None:
        self.assertEqual(
            dailymed_cli.build_input(),
            {"maxResults": 3, "drugName": "aspirin"},
        )
        self.assertEqual(
            dailymed_cli.build_input(5000), {"maxResults": 1000, "drugName": "aspirin"}
        )
        self.assertEqual(
            dailymed_cli.build_input(0), {"maxResults": 1, "drugName": "aspirin"}
        )
        self.assertEqual(
            dailymed_cli.build_input("-4"), {"maxResults": 1, "drugName": "aspirin"}
        )
        self.assertEqual(
            dailymed_cli.build_input("20"), {"maxResults": 20, "drugName": "aspirin"}
        )
        self.assertEqual(
            dailymed_cli.build_input("not-a-number"),
            {"maxResults": 3, "drugName": "aspirin"},
        )
        self.assertEqual(
            dailymed_cli.build_input(None), {"maxResults": 3, "drugName": "aspirin"}
        )
        self.assertEqual(
            dailymed_cli.build_input(5, "  metformin  "),
            {"maxResults": 5, "drugName": "metformin"},
        )
        self.assertEqual(dailymed_cli.build_input(5, ""), {"maxResults": 5})
        self.assertEqual(dailymed_cli.build_input(5, "   "), {"maxResults": 5})
        self.assertEqual(dailymed_cli.build_input(5, None), {"maxResults": 5})

    def test_estimate_cap_and_run_url(self) -> None:
        payload = dailymed_cli.build_input(max_results=3)
        self.assertAlmostEqual(dailymed_cli.estimate_cap(payload), 0.00605, places=6)
        one = dailymed_cli.build_input(max_results=1)
        self.assertAlmostEqual(dailymed_cli.estimate_cap(one), 0.00205, places=6)
        twenty = dailymed_cli.build_input(max_results=20)
        self.assertAlmostEqual(dailymed_cli.estimate_cap(twenty), 0.04005, places=6)
        schema_max = dailymed_cli.build_input(max_results=1000)
        self.assertAlmostEqual(dailymed_cli.estimate_cap(schema_max), 2.00005, places=6)
        self.assertAlmostEqual(
            dailymed_cli.estimate_cap(payload, memory_mb=2048),
            0.0061,
            places=6,
        )
        url = dailymed_cli.build_run_url(max_charge_usd=0.00605, memory_mb=512)
        self.assertIn(
            "/acts/benthepythondev~dailymed-drug-labels-scraper/run-sync-get-dataset-items?",
            url,
        )
        self.assertIn("maxTotalChargeUsd=0.00605", url)
        self.assertIn("memory=512", url)

    def test_published_date_parsing_and_age(self) -> None:
        self.assertEqual(dailymed_cli.published_iso_date("Dec 16, 2026"), "2026-12-16")
        self.assertEqual(dailymed_cli.published_iso_date("  Jan 2, 2024 "), "2024-01-02")
        self.assertIsNone(dailymed_cli.published_iso_date("12/16/2026"))
        self.assertIsNone(dailymed_cli.published_iso_date("Foo 16, 2026"))
        self.assertIsNone(dailymed_cli.published_iso_date("Feb 30, 2026"))
        self.assertIsNone(dailymed_cli.published_iso_date(""))
        self.assertIsNone(dailymed_cli.published_iso_date(None))
        self.assertEqual(
            dailymed_cli.label_age_days("Dec 16, 2026", "2026-12-17T01:40:53.488667+00:00"),
            1,
        )
        self.assertEqual(
            dailymed_cli.label_age_days("Dec 16, 2026", "2026-12-16T23:59:59Z"),
            0,
        )
        self.assertEqual(
            dailymed_cli.label_age_days("Dec 20, 2026", "2026-12-16T00:00:00Z"),
            0,
        )
        self.assertIsNone(dailymed_cli.label_age_days("", "2026-12-17T00:00:00Z"))
        self.assertIsNone(dailymed_cli.label_age_days("Dec 16, 2026", "not-a-date"))

    def test_parse_title_handles_labeler_and_ingredient(self) -> None:
        parsed = dailymed_cli.parse_title(
            "FAMILY WELLNESS PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT [FAMILY WELLNESS SERVICES, INC.]"
        )
        self.assertEqual(parsed["labeler"], "FAMILY WELLNESS SERVICES, INC.")
        self.assertEqual(
            parsed["product_title"],
            "FAMILY WELLNESS PAIN RELIEVER (ASPIRIN) TABLET, EFFERVESCENT",
        )
        self.assertEqual(parsed["ingredient"], "ASPIRIN")
        no_paren = dailymed_cli.parse_title("ASPIRIN TABLET [ADVANCE PHARMACEUTICAL INC.]")
        self.assertEqual(no_paren["labeler"], "ADVANCE PHARMACEUTICAL INC.")
        self.assertEqual(no_paren["product_title"], "ASPIRIN TABLET")
        self.assertIsNone(no_paren["ingredient"])
        multi = dailymed_cli.parse_title(
            "GENCARE-ASPIRIN LOW DOSE PAIN RELIEVER (NSAID) (ASPIRIN) TABLET [PIONEER LIFE SCIENCES, LLC]"
        )
        self.assertEqual(multi["labeler"], "PIONEER LIFE SCIENCES, LLC")
        self.assertEqual(multi["ingredient"], "ASPIRIN")
        plain = dailymed_cli.parse_title("ASPIRIN TABLET")
        self.assertIsNone(plain["labeler"])
        self.assertEqual(plain["product_title"], "ASPIRIN TABLET")
        self.assertIsNone(plain["ingredient"])
        empty = dailymed_cli.parse_title(None)
        self.assertEqual(
            empty, {"labeler": None, "product_title": None, "ingredient": None}
        )

    def test_normalize_rows_adds_derived_fields_and_run_stats(self) -> None:
        rows = dailymed_cli.normalize_rows(RAW_ROWS)
        self.assertEqual(len(rows), 3)
        first = rows[0]
        self.assertEqual(first["published_iso_date"], "2026-12-16")
        self.assertEqual(first["label_age_days"], 1)
        self.assertEqual(first["labeler"], "FAMILY WELLNESS SERVICES, INC.")
        self.assertEqual(first["ingredient"], "ASPIRIN")
        self.assertEqual(first["records_returned"], 3)
        self.assertEqual(first["newest_published_date"], "2026-12-16")
        self.assertEqual(first["oldest_published_date"], "2026-12-16")
        self.assertEqual(first["distinct_labelers"], 3)
        self.assertEqual(first["max_spl_version"], 3)
        self.assertEqual(first["set_id"], RAW_ROWS[0]["set_id"])
        self.assertEqual(first["label_url"], RAW_ROWS[0]["label_url"])
        self.assertEqual(first["source"], "DailyMed")
        self.assertEqual(rows[1]["labeler"], "CVS PHARMACY")
        self.assertEqual(rows[2]["labeler"], "UNITED NATURAL FOODS, INC. DBA UNFI")
        self.assertEqual(rows[2]["ingredient"], "ASPIRIN")

    def test_normalize_rows_filters_no_results_sentinel(self) -> None:
        sentinel = {
            "status": "no_results",
            "message": "The run finished and found no results for this input.",
        }
        self.assertEqual(dailymed_cli.normalize_rows([sentinel]), [])
        self.assertIsNone(dailymed_cli.normalize_row(sentinel))
        self.assertEqual(
            dailymed_cli.normalize_rows([sentinel, RAW_ROWS[0]]),
            dailymed_cli.normalize_rows([RAW_ROWS[0]]),
        )
        self.assertEqual(dailymed_cli.summarize([]), "0 label records returned")

    def test_derived_fields_handle_missing_and_invalid_values(self) -> None:
        row = dailymed_cli.normalize_row(INCOMPLETE_ROW)
        self.assertIsNone(row["published_iso_date"])
        self.assertIsNone(row["label_age_days"])
        self.assertIsNone(row["labeler"])
        self.assertEqual(row["product_title"], "Draft label")
        self.assertIsNone(row["ingredient"])
        self.assertEqual(row["records_returned"], 1)
        self.assertIsNone(row["newest_published_date"])
        self.assertIsNone(row["oldest_published_date"])
        self.assertEqual(row["distinct_labelers"], 0)
        self.assertIsNone(row["max_spl_version"])

        missing = dailymed_cli.normalize_row(
            {"set_id": "x", "source": "DailyMed", "scraped_at": "2026-12-17T00:00:00Z"}
        )
        self.assertEqual(missing["product_title"], None)
        self.assertIsNone(missing["published_iso_date"])
        self.assertIsNone(missing["label_age_days"])

    def test_summarize_counts_dates_and_labelers(self) -> None:
        rows = dailymed_cli.normalize_rows(RAW_ROWS)
        self.assertEqual(
            dailymed_cli.summarize(rows),
            "3 label record(s), published 2026-12-16 to 2026-12-16, 3 labeler(s)",
        )
        mixed = dailymed_cli.normalize_rows(
            [
                {**RAW_ROWS[0], "published_date": "Dec 10, 2025"},
                {**RAW_ROWS[1], "published_date": "Dec 16, 2026"},
            ]
        )
        self.assertEqual(
            dailymed_cli.summarize(mixed),
            "2 label record(s), published 2025-12-10 to 2026-12-16, 2 labeler(s)",
        )

    def test_csv_output_keeps_all_columns(self) -> None:
        rows = dailymed_cli.normalize_rows([RAW_ROWS[0], INCOMPLETE_ROW])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "labels.csv"
            dailymed_cli.write_csv(rows, str(path))
            with path.open(encoding="utf-8") as handle:
                out = list(csv.DictReader(handle))
        self.assertEqual(len(out), 2)
        self.assertEqual(list(out[0].keys()), dailymed_cli.CSV_COLUMNS)
        self.assertEqual(len(dailymed_cli.CSV_COLUMNS), 17)
        self.assertEqual(out[0]["set_id"], RAW_ROWS[0]["set_id"])
        self.assertEqual(out[0]["published_iso_date"], "2026-12-16")
        self.assertEqual(out[0]["label_age_days"], "1")
        self.assertEqual(out[0]["labeler"], "FAMILY WELLNESS SERVICES, INC.")
        self.assertEqual(out[0]["records_returned"], "2")
        self.assertEqual(out[1]["set_id"], "")
        self.assertEqual(out[1]["published_iso_date"], "")
        self.assertEqual(out[1]["labeler"], "")
        self.assertEqual(out[1]["max_spl_version"], "3")

    def test_python_cli_dry_run(self) -> None:
        result = subprocess.run(
            [sys.executable, "python/dailymed_cli.py", "--dry-run"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["input"], {"maxResults": 3, "drugName": "aspirin"})
        self.assertAlmostEqual(payload["max_total_charge_usd"], 0.00605, places=6)
        self.assertAlmostEqual(payload["estimated_max_charge_usd"], 0.00605, places=6)
        self.assertIn("memory=512", payload["url"])
        self.assertIn("maxTotalChargeUsd=0.00605", payload["url"])

        custom = subprocess.run(
            [
                sys.executable,
                "python/dailymed_cli.py",
                "--drug-name",
                "metformin",
                "--max-results",
                "20",
                "--max-charge",
                "0.06",
                "--dry-run",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        out = json.loads(custom.stdout)
        self.assertEqual(out["input"], {"maxResults": 20, "drugName": "metformin"})
        self.assertAlmostEqual(out["max_total_charge_usd"], 0.06, places=6)
        self.assertAlmostEqual(out["estimated_max_charge_usd"], 0.04005, places=6)

        empty_drug = subprocess.run(
            [
                sys.executable,
                "python/dailymed_cli.py",
                "--drug-name",
                "",
                "--dry-run",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(json.loads(empty_drug.stdout)["input"], {"maxResults": 3})

    def test_cli_invalid_input_exits_nonzero(self) -> None:
        py = subprocess.run(
            [sys.executable, "python/dailymed_cli.py", "--memory", "64", "--dry-run"],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertEqual(py.returncode, 2)
        self.assertIn("Input error", py.stderr)
        node = subprocess.run(
            ["node", "node/dailymed_cli.mjs", "--max-charge", "0", "--dry-run"],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertEqual(node.returncode, 2)
        self.assertIn("Input error", node.stderr)
        node_unknown = subprocess.run(
            ["node", "node/dailymed_cli.mjs", "--unknown", "--dry-run"],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertEqual(node_unknown.returncode, 2)
        self.assertIn("Input error", node_unknown.stderr)

    def test_node_cli_dry_run(self) -> None:
        result = subprocess.run(
            ["node", "node/dailymed_cli.mjs", "--dry-run"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["input"], {"maxResults": 3, "drugName": "aspirin"})
        self.assertAlmostEqual(payload["max_total_charge_usd"], 0.00605, places=6)
        self.assertIn("memory=512", payload["url"])

    def test_python_and_node_dry_run_agree(self) -> None:
        args = [
            "--drug-name",
            "metformin",
            "--max-results",
            "20",
            "--max-charge",
            "0.06",
            "--timeout",
            "120",
            "--dry-run",
        ]
        py = subprocess.run(
            [sys.executable, "python/dailymed_cli.py", *args],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        node = subprocess.run(
            ["node", "node/dailymed_cli.mjs", *args],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(json.loads(py.stdout), json.loads(node.stdout))

    def test_sample_output_and_snapshot_contract(self) -> None:
        sample = json.loads((ROOT / "examples/sample-output.json").read_text(encoding="utf-8"))
        self.assertEqual(sample, dailymed_cli.normalize_rows(RAW_ROWS))
        sample_input = json.loads(
            (ROOT / "examples/sample-input.json").read_text(encoding="utf-8")
        )
        self.assertEqual(sample_input, {"drugName": "aspirin", "maxResults": 3})
        snapshot = json.loads(
            (ROOT / "schema/actor-snapshot.json").read_text(encoding="utf-8")
        )
        self.assertEqual(snapshot["actor"]["id"], "97JSs7OuFX55yGZ2U")
        self.assertEqual(snapshot["actor"]["fullName"], "benthepythondev/dailymed-drug-labels-scraper")
        self.assertAlmostEqual(
            snapshot["pricing"]["apify-default-dataset-item"]["FREE"],
            0.002,
            places=6,
        )
        self.assertAlmostEqual(
            snapshot["pricing"]["apify-default-dataset-item"]["GOLD"],
            0.0016,
            places=6,
        )
        self.assertAlmostEqual(
            snapshot["pricing"]["apify-actor-start"]["FREE"],
            0.00005,
            places=6,
        )
        self.assertEqual(snapshot["sampleRun"]["runId"], "LecmJhqkZh40FdawK")
        self.assertEqual(snapshot["sampleRun"]["datasetId"], "dLMV1Ag0Xcnn0ceTe")
        self.assertEqual(snapshot["sampleRun"]["rows"], 3)
        self.assertEqual(snapshot["noMatchRun"]["runId"], "aXFgP4ynIouB3wfOA")
        self.assertEqual(snapshot["noMatchRun"]["status"], "FAILED")
        self.assertEqual(snapshot["defaultRunOptions"]["memoryMbytes"], 512)
        self.assertEqual(snapshot["verifiedAt"], "2026-12-17")

    def test_schema_copies_are_valid(self) -> None:
        input_schema = json.loads((ROOT / "schema/input-schema.json").read_text(encoding="utf-8"))
        self.assertEqual(input_schema["properties"]["maxResults"]["default"], 3)
        self.assertEqual(input_schema["properties"]["maxResults"]["prefill"], 3)
        self.assertEqual(input_schema["properties"]["maxResults"]["minimum"], 1)
        self.assertEqual(input_schema["properties"]["maxResults"]["maximum"], 1000)
        self.assertEqual(input_schema["properties"]["drugName"]["default"], "aspirin")
        self.assertEqual(input_schema["properties"]["drugName"]["prefill"], "aspirin")
        dataset_schema = json.loads(
            (ROOT / "schema/dataset-schema.json").read_text(encoding="utf-8")
        )
        fields = dataset_schema["views"]["overview"]["transformation"]["fields"]
        self.assertEqual(
            fields,
            [
                "set_id",
                "title",
                "spl_version",
                "published_date",
                "source",
                "scraped_at",
            ],
        )
        output_schema = json.loads(
            (ROOT / "schema/output-schema.json").read_text(encoding="utf-8")
        )
        self.assertIn("results", output_schema["properties"])

    def test_readme_and_skill_contract(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "https://apify.com/benthepythondev/dailymed-drug-labels-scraper",
            "python/dailymed_cli.py",
            "node/dailymed_cli.mjs",
            "maxTotalChargeUsd",
            "maxResults",
            "drugName",
            "dailymed.nlm.nih.gov",
            "label_url",
            "published_iso_date",
            "label_age_days",
            "0.00605",
            "100 rows",
            "no matching records",
        ):
            self.assertIn(needle, readme)
        skill = (
            ROOT / "skills/dailymed-drug-labels-scraper-starter/SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: dailymed-drug-labels-scraper-starter\n"))
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("DailyMed Drug Labels Scraper", llms)
        self.assertIn("maxResults", llms)
        self.assertIn("dailymed.nlm.nih.gov", llms)
        self.assertIn("published_iso_date", llms)
        self.assertIn("drugName", llms)


if __name__ == "__main__":
    unittest.main()
