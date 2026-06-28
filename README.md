# Chicago Marketing Agencies Dataset Pipeline

A re-runnable pipeline that collects, cleans, de-duplicates, scores, and ships a
contact dataset of **marketing agencies in Chicago, Illinois, USA** that an
operations team can use without re-cleaning it.

- **Category:** Marketing agencies
- **Location:** Chicago, Illinois, United States
- **Result of the bundled run:** see [`reports/summary.md`](reports/summary.md).
  Two public sources (OpenStreetMap + Expertise.com) feed the pipeline.

---

## Problem overview

Operations needs a reliable, de-duplicated list of Chicago marketing agencies with
a usable contact method per row. Public sources are inconsistent: different
formats, missing fields, duplicates across sources, and mixed suburbs. This
pipeline turns that into one sorted, scored, ops-ready CSV — without fabricating
any value.

## Data sources

Full assessment of 7 candidate sources: [`reports/source_assessment.md`](reports/source_assessment.md).

**Selected (both scripted):**
1. **OpenStreetMap — Overpass API** (open API). Structured `office=advertising_agency` /
   `office=marketing` records: name, website, email, phone, address.
2. **Expertise.com** (`expertise.com`) (`robots.txt` permits listing paths). Phone-rich
   directory listings parsed from embedded `<script type="application/ld+json">` blocks
   (structured `LocalBusiness` JSON-LD) — more reliable than CSS-selector scraping. Covers
   various digital marketing, PR, SEO, and web design categories.

**Why these:** complementary fields (OSM → website+email, Expertise → phone+website+address), two
independent sources, both unambiguously permitting automated access.
**Clutch and Yellow Pages were rejected** because they return HTTP 403 to scripts — a technical
access control we respect rather than bypass.

## Technology stack

- Python 3.12
- `requests` + `beautifulsoup4` + `lxml` — collection
- `phonenumbers` (Google libphonenumber) — per-country phone validation
- stdlib `difflib`, `csv`, `json`, `urllib`, union-find — everything else
  (no heavyweight data-frame or fuzzy-match dependency needed at this scale)

## Setup

```bash
py -m pip install -r requirements.txt
```

## Run the pipeline

```bash
py main.py                  
py main.py -v               
py main.py --city "Los Angeles" --category "Marketing agencies" --country-code US --bbox "33.7,-118.7,34.3,-118.1"
```

Outputs:
| Path | Contents |
|------|----------|
| `data/raw/*.json` | unmodified per-source responses |
| `data/processed/cleaned.json`, `all_records.json` | intermediate stages |
| `data/final/dataset.csv` | **valid records, sorted by quality score** |
| `data/rejected/rejected.csv` | records lacking a reliable contact channel |
| `reports/summary.md` / `.json` | Task 7 summary analysis |
| `reports/source_health.json` | initiative: per-source health & reliability |

## Required dependencies

See [`requirements.txt`](requirements.txt). All are pure-Python wheels.

## Pipeline stages

`collect → source-health check → clean → de-duplicate → score → split valid/rejected → report`
Each source is collected in isolation (one failing source never aborts the run),
and every stage writes its own artifact so intermediate results survive a crash.

## Data-cleaning rules (Task 3)

Implemented in [`src/cleaning/normalize.py`](src/cleaning/normalize.py) (field-level)
and [`src/cleaning/record.py`](src/cleaning/record.py) (record-level).

- **Names:** collapse whitespace; Title-Case only if the name is ALL-CAPS
  (preserves brands like `iMediaAgency`); strip UI noise (`More Info`). Known
  acronyms (`IT`, `LLC`, `SEO`, `PR`, `B2B`…) kept upper-cased.
- **Websites:** add `https://` when scheme missing; lowercase host; strip
  tracking params (`utm_*`, `fbclid`, `gclid`, …); trim trailing path slash;
  reject hosts without a dot. A `domain` key (www-stripped) is derived for
  matching.
- **Phones:** parsed/validated with libphonenumber for the configured region
  (`US`), output as E.164. Invalid numbers are dropped (not guessed) and noted.
- **Emails:** lowercase, strip whitespace, validate format; flag generic
  mailboxes (`info@`, `support@`, `sales@`, …) for lower scoring weight.
- **Locations:** non-ASCII or empty city → standardized to `Chicago`;
  legitimate Latin city names preserved. Records in distant suburbs
  (Gary, Hammond, Kenosha, …) are filtered out as off-target.
- **No fabrication:** unavailable fields are left as empty strings.

## Duplicate-detection approach (Task 4)

Implemented in [`src/matching/dedupe.py`](src/matching/dedupe.py) using union-find.
Two records merge if they share **any strong key** (website domain, E.164 phone,
or email) **or a weak key** (fuzzy name similarity ≥ 0.88 *and* same city,
blocked by name prefix to avoid an O(n²) global compare).

For each group, the most complete record is kept and its blank fields are filled
from duplicates; the merge records `merged_record_count`, the combined
`source_name`/`source_url`, and `confirmed_by_multiple_sources`. Nothing is
deleted silently.

## Quality-scoring rules (Task 5)

Implemented in [`src/scoring/score.py`](src/scoring/score.py). Score 0–100:

| Criterion | Points |
|-----------|--------|
| Valid business name | 10 |
| Valid website | 20 |
| Valid public phone | 20 |
| Public email (non-generic) | 20 (generic email → 10) |
| Complete location (city + country) | 10 |
| Confirmed by >1 source | 10 |
| Website / company profile reachable | 10 |

The score sorts the final CSV so ops works the most usable records first.

## Recommended-contact-method logic (Task 6)

`recommended_contact_method` is derived from which cleaned channels exist:
- ≥2 of {phone, email, website} → **Multiple methods**
- phone only → **Phone**; non-generic email → **Email**; generic email →
  **Email (generic)**; website only → **Website contact form**; social only →
  **Company social profile**; none → **No reliable contact method**.

`contactable` (boolean) and the 0–100 score together let ops triage. Records with
no channel and a sub-30 score are routed to `data/rejected/`.

## Problem-solving scenario — a source changes its structure

*If Yellow Pages changes its HTML and the scraper stops finding phone numbers:*

1. **Identify the cause:** the initiative module
   ([`src/health.py`](src/health.py)) reports per-source field coverage every
   run. A phone coverage that drops to ~0 while record count stays normal points
   straight at a selector/structure change for that source.
2. **Prevent total failure:** each collector is wrapped in try/except in the
   pipeline; one source returning nothing degrades coverage but never aborts the
   run, and the other source still ships.
3. **Detect the quality drop:** `source_health.json` flags the source
   `DEGRADED`/`BROKEN` (rows present but no contact fields), logged as a warning —
   visible before the data reaches ops.
4. **Update safely:** fix the selector against a saved `data/raw/` snapshot,
   re-run, and confirm the health flag returns to `OK` and unit tests pass before
   shipping.
5. **Prevent bad empty data reaching ops:** the validity gate drops records with
   no contact channel into `rejected/`; the health flag and the summary's
   "main data-quality problems" surface the regression instead of silently
   delivering emptied rows.

## Initiative feature — source-health & reliability scoring

**What:** [`src/health.py`](src/health.py) computes, per source, record count and
fill-rate of each key field, a 0–100 reliability score, and an
`OK`/`DEGRADED`/`BROKEN` health flag, written to `reports/source_health.json`.

**Problem it solves:** the exact failure in the scenario above — a source that
silently stops yielding a field and ships emptied records. **Why chosen:** it is
the one operational safeguard that protects every other stage. **How it works:**
thresholds on volume and field coverage; a source with rows but no phone *and* no
website is flagged `BROKEN`. **Limitations:** thresholds are static, with no
historical baseline. **Next:** persist per-run coverage history and alert on a
relative drop, not just an absolute floor.

## Known limitations

- Cross-source overlap may be low, so few records are multi-source confirmed.
- Yellow Pages listings carry no website/email; OSM completeness is uneven.
- Yellow Pages selectors depend on the current markup (the risk the initiative
  guards against).
- City standardization assumes the Chicago market; retargeting needs a new bbox
  and suburb exclusion list.

## Ethical & compliance considerations

Only public data; `robots.txt` respected (Clutch's 403 honored, not bypassed);
no logins/CAPTCHAs/paywalls/rate-limits bypassed; identifying User-Agent + 1.5 s
delays; raw data kept unmodified; no fabricated values.

## What I would build next

Per-source coverage history for trend-based alerting; optional contact-page
extraction to lift website/email coverage; a domain-MX email check; and an
incremental update mode that only re-fetches changed listings.

## Tests

```bash
py tests/test_pipeline.py     
```

Seven tests cover email/phone/website/name normalization, missing-value handling
(no fabrication), duplicate detection + field merge, and quality scoring +
validity. Each module also has a `__main__` self-check.

## Time log

| Phase | Time |
|-------|------|
| Source research & probing | 1h 00m |
| Collection scripts | 2h 00m |
| Cleaning & normalization | 1h 30m |
| Duplicate detection | 1h 00m |
| Quality scoring & reporting | 1h 00m |
| Testing & documentation | 1h 00m |
| **Total** | **7h 30m** |

## AI / external-reference disclosure

Source structure was identified by direct HTTP probing (documented in
`reports/source_assessment.md`). No starter templates or copied code were used;
the Overpass query and libphonenumber usage follow each tool's public docs.
