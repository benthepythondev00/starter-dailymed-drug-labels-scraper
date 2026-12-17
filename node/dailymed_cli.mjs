#!/usr/bin/env node
// Zero-dependency CLI starter for the DailyMed Drug Labels Scraper Apify Actor.
//
// Usage:
//   export APIFY_TOKEN="apify_api_..."
//   node node/dailymed_cli.mjs
//   node node/dailymed_cli.mjs --drug-name metformin --max-results 5
//   node node/dailymed_cli.mjs --drug-name "" --max-results 20 --csv labels.csv
//   node node/dailymed_cli.mjs --dry-run

import { writeFileSync } from "node:fs";

const ACTOR_ID = "benthepythondev~dailymed-drug-labels-scraper";
const API_BASE = "https://api.apify.com/v2";
const PRODUCT_URL = "https://apify.com/benthepythondev/dailymed-drug-labels-scraper";
const TOKEN_URL = "https://console.apify.com/settings/integrations";
const DEFAULT_DRUG_NAME = "aspirin";
const DEFAULT_MAX_RESULTS = 3;
const MAX_RESULTS_LIMIT = 1000;
const START_EVENT_USD = 0.00005;
const RESULT_EVENT_USD = 0.002;
const DEFAULT_MEMORY_MB = 512;

const ACTOR_FIELDS = [
  "set_id",
  "title",
  "spl_version",
  "published_date",
  "label_url",
  "source",
  "scraped_at",
];

const DERIVED_FIELDS = [
  "published_iso_date",
  "label_age_days",
  "labeler",
  "product_title",
  "ingredient",
  "records_returned",
  "newest_published_date",
  "oldest_published_date",
  "distinct_labelers",
  "max_spl_version",
];

const CSV_COLUMNS = [...ACTOR_FIELDS, ...DERIVED_FIELDS];

const MONTHS = {
  jan: 1,
  feb: 2,
  mar: 3,
  apr: 4,
  may: 5,
  jun: 6,
  jul: 7,
  aug: 8,
  sep: 9,
  oct: 10,
  nov: 11,
  dec: 12,
};

const DATE_RE = /^([A-Za-z]{3})\s+(\d{1,2}),\s+(\d{4})$/;
const LABELER_RE = /\[([^[\]]+)\]\s*$/;
const PAREN_RE = /\(([^()]*)\)/g;

function buildInput(maxResults = DEFAULT_MAX_RESULTS, drugName = DEFAULT_DRUG_NAME) {
  let maxInt = Number.parseInt(String(maxResults), 10);
  if (Number.isNaN(maxInt)) maxInt = DEFAULT_MAX_RESULTS;
  const clamped = Math.max(1, Math.min(MAX_RESULTS_LIMIT, maxInt));
  const payload = { maxResults: clamped };
  const text = drugName === null || drugName === undefined ? "" : String(drugName).trim();
  if (text) payload.drugName = text;
  return payload;
}

function estimateCap(actorInput, memoryMb = DEFAULT_MEMORY_MB) {
  const results = Math.max(0, Number.parseInt(String(actorInput.maxResults ?? 0), 10) || 0);
  const startEvents = Math.max(1, Math.ceil(Number(memoryMb) / 1024));
  return Number((startEvents * START_EVENT_USD + results * RESULT_EVENT_USD).toFixed(6));
}

function buildRunUrl(maxChargeUsd = null, timeoutSecs = null, memoryMb = null, apiBase = API_BASE) {
  const params = new URLSearchParams();
  if (maxChargeUsd !== null) params.set("maxTotalChargeUsd", Number(maxChargeUsd).toFixed(5));
  if (timeoutSecs !== null) params.set("timeout", String(Number.parseInt(timeoutSecs, 10)));
  if (memoryMb !== null) params.set("memory", String(Number.parseInt(memoryMb, 10)));
  const query = params.toString();
  return `${apiBase}/acts/${ACTOR_ID}/run-sync-get-dataset-items${query ? `?${query}` : ""}`;
}

function parsePublishedDate(value) {
  if (value === null || value === undefined) return null;
  const text = String(value).trim();
  const match = DATE_RE.exec(text);
  if (!match) return null;
  const month = MONTHS[match[1].toLowerCase()];
  if (!month) return null;
  const day = Number.parseInt(match[2], 10);
  const year = Number.parseInt(match[3], 10);
  const check = new Date(Date.UTC(year, month - 1, day));
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return null;
  }
  return check;
}

function publishedIsoDate(value) {
  const parsed = parsePublishedDate(value);
  if (!parsed) return null;
  return parsed.toISOString().slice(0, 10);
}

function labelAgeDays(publishedDate, scrapedAt) {
  const published = parsePublishedDate(publishedDate);
  if (!published) return null;
  if (scrapedAt === null || scrapedAt === undefined) return null;
  const text = String(scrapedAt).trim();
  if (!text) return null;
  const millis = Date.parse(text);
  if (Number.isNaN(millis)) return null;
  const scrapedDay = new Date(millis);
  const scrapedUtc = Date.UTC(
    scrapedDay.getUTCFullYear(),
    scrapedDay.getUTCMonth(),
    scrapedDay.getUTCDate(),
  );
  const diff = Math.floor((scrapedUtc - published.getTime()) / 86400000);
  return Math.max(0, diff);
}

function parseTitle(title) {
  if (title === null || title === undefined) {
    return { labeler: null, product_title: null, ingredient: null };
  }
  const text = String(title).trim();
  if (!text) return { labeler: null, product_title: null, ingredient: null };
  let labeler = null;
  let head = text;
  const match = LABELER_RE.exec(text);
  if (match) {
    labeler = match[1].trim() || null;
    head = text.slice(0, match.index).trim();
  }
  const groups = [];
  let group;
  PAREN_RE.lastIndex = 0;
  while ((group = PAREN_RE.exec(head)) !== null) {
    const cleaned = group[1].trim();
    if (cleaned) groups.push(cleaned);
  }
  return {
    labeler,
    product_title: head || null,
    ingredient: groups.length ? groups[groups.length - 1] : null,
  };
}

function integerOrNull(value) {
  if (value === null || value === undefined || typeof value === "boolean") return null;
  if (typeof value === "number") return Number.isInteger(value) ? value : null;
  const text = String(value).trim();
  if (!/^-?\d+$/.test(text)) return null;
  return Number.parseInt(text, 10);
}

function rowFields(row) {
  const titleFields = parseTitle(row.title);
  return {
    published_iso_date: publishedIsoDate(row.published_date),
    label_age_days: labelAgeDays(row.published_date, row.scraped_at),
    labeler: titleFields.labeler,
    product_title: titleFields.product_title,
    ingredient: titleFields.ingredient,
  };
}

function runStats(rows) {
  const dates = rows.map((row) => row.published_iso_date).filter(Boolean);
  const labelers = new Set(rows.map((row) => row.labeler).filter(Boolean));
  const versions = rows
    .map((row) => integerOrNull(row.spl_version))
    .filter((value) => value !== null);
  dates.sort();
  return {
    records_returned: rows.length,
    newest_published_date: dates.length ? dates[dates.length - 1] : null,
    oldest_published_date: dates.length ? dates[0] : null,
    distinct_labelers: labelers.size,
    max_spl_version: versions.length ? Math.max(...versions) : null,
  };
}

function normalizeRows(rows) {
  const normalized = [];
  for (const row of rows) {
    if (row === null || typeof row !== "object" || Array.isArray(row)) continue;
    // The current Actor fails a run when nothing matches; drop a sentinel if a future build writes one.
    if (row.status === "no_results" && !row.set_id) continue;
    normalized.push({ ...row, ...rowFields(row) });
  }
  const stats = runStats(normalized);
  return normalized.map((row) => ({ ...row, ...stats }));
}

function csvValue(value) {
  if (value === null || value === undefined) return "";
  const text = String(value);
  if (/[",\r\n]/.test(text)) return `"${text.replaceAll('"', '""')}"`;
  return text;
}

function writeCsv(rows, path) {
  const lines = [CSV_COLUMNS.join(",")];
  for (const row of rows) {
    lines.push(CSV_COLUMNS.map((column) => csvValue(row[column])).join(","));
  }
  writeFileSync(path, `${lines.join("\n")}\n`, "utf8");
}

function summarize(rows) {
  if (!rows.length) return "0 label records returned";
  const stats = runStats(rows);
  let summary = `${stats.records_returned} label record(s)`;
  if (stats.newest_published_date) {
    summary += `, published ${stats.oldest_published_date} to ${stats.newest_published_date}`;
  }
  summary += `, ${stats.distinct_labelers} labeler(s)`;
  return summary;
}

function parseArgs(argv) {
  const args = {
    drugName: DEFAULT_DRUG_NAME,
    maxResults: DEFAULT_MAX_RESULTS,
    maxCharge: null,
    timeout: null,
    memory: DEFAULT_MEMORY_MB,
    token: null,
    output: null,
    csvPath: null,
    dryRun: false,
  };
  const valueFlags = new Map([
    ["--drug-name", "drugName"],
    ["--max-results", "maxResults"],
    ["--max-charge", "maxCharge"],
    ["--timeout", "timeout"],
    ["--memory", "memory"],
    ["--token", "token"],
    ["--output", "output"],
    ["--csv", "csvPath"],
  ]);
  for (let i = 0; i < argv.length; i += 1) {
    const item = argv[i];
    if (item === "--dry-run") {
      args.dryRun = true;
      continue;
    }
    if (item === "--help" || item === "-h") {
      printHelp();
      process.exit(0);
    }
    if (!valueFlags.has(item)) {
      fail(`unknown option ${item}`);
    }
    const key = valueFlags.get(item);
    i += 1;
    if (i >= argv.length) fail(`${item} requires a value`);
    const raw = argv[i];
    if (["maxResults", "timeout", "memory"].includes(key)) {
      if (!/^-?\d+$/.test(raw)) fail(`${item} requires an integer`);
      args[key] = Number.parseInt(raw, 10);
    } else if (key === "maxCharge") {
      const num = Number(raw);
      if (!Number.isFinite(num)) fail(`${item} requires a number`);
      args[key] = num;
    } else {
      args[key] = raw;
    }
  }
  return args;
}

function printHelp() {
  console.log(
    [
      "Look up DailyMed drug label SPL metadata with the DailyMed Drug Labels Scraper Apify Actor.",
      "",
      "Options:",
      '  --drug-name TEXT     Drug name filter sent as drug_name (default "aspirin"; pass "" for newest labels across all drugs)',
      "  --max-results N      Maximum records saved by the Actor, 1-1000 (default 3; DailyMed returns at most 100 per page)",
      "  --max-charge USD     Apify maxTotalChargeUsd cap; defaults to the computed worst case",
      "  --timeout SECS       Apify run timeout in seconds",
      "  --memory MB          Apify run memory in MB (default 512)",
      "  --token TOKEN        Apify token (default: APIFY_TOKEN environment variable)",
      "  --output FILE        Write the full JSON rows to this file",
      "  --csv FILE           Write a flat CSV to this file",
      "  --dry-run            Print the request without calling Apify",
      "",
      `Actor page: ${PRODUCT_URL}`,
    ].join("\n"),
  );
}

function fail(message) {
  console.error(`Input error: ${message}`);
  process.exit(2);
}

async function fetchRows(actorInput, token, maxChargeUsd, timeoutSecs, memoryMb) {
  const url = buildRunUrl(maxChargeUsd, timeoutSecs, memoryMb);
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
        "User-Agent": "starter-dailymed-drug-labels-scraper/1.0",
      },
      body: JSON.stringify(actorInput),
    });
  } catch (error) {
    throw new Error(`Could not reach the Apify API: ${error.message}`);
  }
  const text = await response.text();
  if (!response.ok) {
    throw new Error(`Apify API returned HTTP ${response.status}: ${text.slice(0, 500)}`);
  }
  let payload;
  try {
    payload = JSON.parse(text);
  } catch (error) {
    throw new Error(`Unexpected response from the Apify API: ${text.slice(0, 500)}`);
  }
  if (!Array.isArray(payload)) {
    throw new Error(`Unexpected response from the Apify API: ${text.slice(0, 500)}`);
  }
  return payload;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (args.memory < 128) fail("--memory must be at least 128");
  const payload = buildInput(args.maxResults, args.drugName);
  const computedCap = estimateCap(payload, args.memory);
  const cap = args.maxCharge !== null ? args.maxCharge : computedCap;
  if (!(cap > 0)) fail("--max-charge must be greater than 0");
  const url = buildRunUrl(cap, args.timeout, args.memory);
  if (args.dryRun) {
    console.log(
      JSON.stringify(
        {
          url,
          input: payload,
          max_total_charge_usd: cap,
          estimated_max_charge_usd: computedCap,
        },
        null,
        2,
      ),
    );
    return;
  }
  const token = args.token || process.env.APIFY_TOKEN || "";
  if (!token) {
    console.error(
      `Missing APIFY_TOKEN. Get a free token at ${TOKEN_URL} and export APIFY_TOKEN.`,
    );
    process.exit(2);
  }
  let rows;
  try {
    rows = await fetchRows(payload, token, cap, args.timeout, args.memory);
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
  const normalized = normalizeRows(rows);
  if (args.output) {
    writeFileSync(args.output, `${JSON.stringify(normalized, null, 2)}\n`, "utf8");
  }
  if (args.csvPath) {
    writeCsv(normalized, args.csvPath);
  }
  if (args.output || args.csvPath) {
    console.error(summarize(normalized));
    if (args.output) console.error(`JSON: ${args.output}`);
    if (args.csvPath) console.error(`CSV: ${args.csvPath}`);
  } else {
    console.log(JSON.stringify(normalized, null, 2));
  }
}

await main();
