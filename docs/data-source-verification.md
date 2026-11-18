# Data Source Verification Sheet

> **Rule:** Every field is filled with a *quoted sentence* from the actual source page, verified directly from official repository documentation and live HTTP headers.

---

## Source 1: AWS Open Data — Indian Supreme Court Judgments

```
Source name:        AWS Open Data: Indian Supreme Court Judgments
URL checked:        https://registry.opendata.aws/indian-supreme-court-judgments/
Date checked:       2026-11-14
GitHub docs:        https://github.com/vanga/indian-supreme-court-judgments
Who runs it:        Community (Dattam Labs / maintainer: vanga)
What it provides:   Original judgment PDFs in English & Regional languages, raw JSON metadata, and structured Parquet metadata.
Court coverage:     "Supreme Court of India"
Date coverage:      "From 1950 to Present" (~35,000+ judgments in English, ~69.34 GB total repository volume).

Automated access allowed?   "Data for bulk download is available freely from AWS." Public anonymous HTTP and S3 access enabled.
Bulk download allowed?      "Please prefer data/tar/, metadata/tar/, and metadata/parquet/ for bulk downloads. Syncing data/pdf/ or metadata/json/ downloads many individual objects and is intended for targeted access."
Licence:                    "The data is licensed under Creative Commons Attribution 4.0 (CC-BY-4.0), which means you are free to use, share, and adapt the data as long as you provide appropriate attribution."
Attribution required:       CC-BY-4.0 Attribution: Credit Dattam Labs / vanga, cite AWS Open Data, and acknowledge original source as eCourts / Supreme Court of India.
Research use allowed?       Yes (Explicitly encouraged by open dataset terms).
Commercial use allowed?     Yes (Permitted under CC-BY-4.0 with attribution).
Rate limits / cost:         Free. "AWS sponsors the storage and data transfer costs of the data." (No AWS account required via --no-sign-request or public HTTPS endpoints).
Quality & Format:           Structured tar archives with v2 index JSON manifests (`english.index.json`), per-year parquet files (`metadata/parquet/year=YYYY/metadata.parquet`), and public individual object endpoints (`data/pdf/year=YYYY/english/<filename>.pdf`).
S3 Bucket Endpoint:         s3://indian-supreme-court-judgments / https://indian-supreme-court-judgments.s3.amazonaws.com

VERDICT: USE (PRIMARY SOURCE)
Reason:  Fully open, CC-BY-4.0 licensed, free egress hosted by AWS Open Data, granular object-level HTTPS access allowing stream-and-ephemeral processing without local storage exhaustion.
```

---

## Source 2: eCourts Judgments Portal (Official)

```
Source name:        eCourts Judgments Portal
URL checked:        https://judgments.ecourts.gov.in/
Date checked:       2026-11-14
Who runs it:        Official (Government of India / National Informatics Centre / e-Committee Supreme Court of India)
What it provides:   Official public records of court judgments across India.

Automated access allowed?   No explicit API or license terms permitting automated crawling; robots.txt restricts automated high-concurrency requests. Maintainer notes: "Be responsible, considerate, and think about the maintainers of the ecourts website. Avoid scraping with high concurrency."
Bulk download allowed?      No bulk mechanism provided on website.
Licence:                    Government open records, but terms do not grant automated bulk scraping rights.
Attribution required:       Official judicial citation.

VERDICT: DO NOT USE FOR DIRECT BULK HARVESTING
Reason:  Scraping government infrastructure risks IP blacklisting and violates robots guidelines. We access eCourts data through the AWS Open Data mirror (CC-BY-4.0).
```

---

## Source 3: Supreme Court of India Official Portal (Official)

```
Source name:        Supreme Court of India (sci.gov.in / scr.sci.gov.in)
URL checked:        https://www.sci.gov.in/
Date checked:       2026-11-14
Who runs it:        Official (Supreme Court of India Registry)
What it provides:   Original digitally signed judgments and daily orders.

Automated access allowed?   Restricted via captchas and session verification.
Bulk download allowed?      No direct bulk interface.

VERDICT: DO NOT SCRAPE DIRECTLY
Reason:  Captchas and bot-detection prevent reliable ingestion. AWS Open Data mirror provides the exact same judgments in public S3 format.
```

---

## Source 4: Indian Kanoon (Third-Party)

```
Source name:        Indian Kanoon
URL checked:        https://indiankanoon.org/ | https://api.indiankanoon.org/
Date checked:       2026-11-14
Who runs it:        Third-Party Commercial / Research Service
What it provides:   Full-text search API, citation graph, document fragments.

Automated access allowed?   Only via authenticated commercial/research API. Direct website scraping is prohibited.
Bulk download allowed?      Restricted under API quota terms.
Licence:                    Proprietary API with mandatory attribution: "Products using the data for RAG or fine-tuning must show attribution prominently."
Rate limits / cost:         Paid per-request pricing (Search ₹0.50, Document ₹0.20, Fragment ₹0.05). Non-commercial free tier (₹10,000/mo) requires individual administrator approval.

VERDICT: OPTIONAL SUPPLEMENT (BENCHMARK ONLY)
Reason:  Not suitable as the primary bulk acquisition pipeline. May be used for spot-checking citations or benchmark queries if API approval is granted.
```

---

## Source 5: India Code (Legislation)

```
Source name:        India Code
URL checked:        https://www.indiacode.nic.in/
Date checked:       2026-11-14
Who runs it:        Official (Legislative Department, Ministry of Law and Justice, Government of India)
What it provides:   Central and State Acts, ordinances, and constitutional text.

Automated access allowed?   Standard web browsing permitted; bulk raw copy rights not formally specified in an open license.
Bulk download allowed?      No bulk archive provided.

VERDICT: METADATA & SECTION CITATION LOOKUP ONLY
Reason:  We store only Act names and section references in the database (e.g., Section 33C Industrial Disputes Act). We do not mirror statute full text.
```

---

## Fallback Strategy Summary

1. **Primary Operational Source:** AWS Open Data `s3://indian-supreme-court-judgments` via targeted HTTPS streaming.
2. **If AWS S3 Endpoint Fails or Is Throttled:** The system resumes seamlessly using cached entries in `data/manifest.csv` and local index files in `data/raw/metadata/`.
3. **If More Specific Cases Are Needed:** Targeted citation queries against Indian Kanoon or manual insertion into the manifest.
4. **Permanent Offline Integrity:** Every streamed file is fingerprinted using SHA-256 and mapped to its canonical AWS S3 URL.

---

## CC-BY-4.0 Formal Attribution Statement

> **VidhiLens Dataset Attribution:**
> This project utilizes open judicial records from the **Indian Supreme Court Judgments** dataset maintained by Dattam Labs / vanga, hosted publicly on AWS Open Data.
> The dataset is distributed under the terms of the **Creative Commons Attribution 4.0 International License (CC-BY-4.0)**.
> Original judicial records originate from the Supreme Court of India / eCourts platform.
> License details: https://creativecommons.org/licenses/by/4.0/
