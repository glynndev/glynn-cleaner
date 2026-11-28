# 🧼 glynn-cleaner
A fast, reliable, analyst‑friendly CSV cleaning tool with audit mode, strict/lenient validation, and Excel‑safe output formatting.

<p align="left">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" alt="Python Version">
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License">
  <img src="https://img.shields.io/badge/Build-Passing-brightgreen.svg" alt="Build Status">
  <img src="https://img.shields.io/badge/Status-Active-success.svg" alt="Project Status">
  <img src="https://img.shields.io/github/repo-size/glynndev/glynn-cleaner.svg" alt="Repo Size">
  <img src="https://img.shields.io/github/last-commit/glynndev/glynn-cleaner.svg" alt="Last Commit">
</p>

---

## 📚 Contents
- [Overview](#overview)
- [Quick Start](#quick-start)
- [How It Works](#how-it-works)
- [Supported Fields and Cleaning Logic](#supported-fields-and-cleaning-logic)
- [How Identity and Deduplication Work](#-how-identity-and-deduplication-work)
- [Audit Mode Explained](#-audit-mode-explained)
- [CLI Preview](#cli-preview)
- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [Output Files](#output-files)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Roadmap](#️-roadmap)
- [Changelog](#changelog)
- [Versioning Strategy](#versioning-strategy)
- [Frequently Asked Questions](#-frequently-asked-questions)
- [Why This Tool Exists](#-why-this-tool-exists)
- [Contributing](#contributing)
- [License](#license)


---

## ✨ Overview
`glynn-cleaner` is a command‑line data cleaning tool designed for analysts, small businesses, and anyone who needs clean, consistent CSV files without wrestling with spreadsheets. It handles common data‑quality issues automatically — blank rows, junk values, inconsistent dates, malformed emails, and more — while producing a clear summary of what was fixed.

The tool supports two operating modes:

- Simple Mode — produces a clean operational dataset with automatic cleaning and optional strict validation.
- Audit Mode — preserves investigation detail, suggested corrections, validation results, and audit-friendly outputs.

Each mode can be combined with either lenient or strict validation, allowing you to balance data retention against data quality requirements.  

Strict and lenient validation options allow you to control how aggressively the tool enforces data quality.

---

## ⚡ Quick Start

Follow these steps to clean your first CSV file using **glynn-cleaner**.

---

### 1. Prepare your input file
Place your CSV file somewhere easy to reference, for example:

    input/sample.csv

You can use any folder structure you prefer. The cleaner will preserve all columns and apply logic only to recognised fields.

---

### 2. Run the cleaner in Simple Mode
Simple Mode performs fast, automatic cleaning with minimal reporting.

    glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode simple

This generates:
- `cleaned.csv` — your cleaned dataset

---

### 3. Run the cleaner in Audit Mode
Audit mode provides detailed reporting, validation flags, suggested corrections, and audit-friendly outputs designed for investigation and review.

Audit mode preserves all non-junk records and does not perform identity deduplication.

    glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode audit

This generates:
- `cleaned.csv` — cleaned dataset  
- `cleaned_summary.csv` — summary of issues, changes, and validation results  
- `cleaned_report.txt` — human‑readable audit report

---

### 4. Enable strict validation (optional)
Strict mode enforces tighter validation rules. Records that fail validation are excluded from the cleaned dataset and placed in quarantine outputs for review.

This approach preserves visibility of problematic records while ensuring the final cleaned dataset contains only high-confidence records.

    glynn-cleaner --input input/sample.csv --output output/cleaned.csv --strictness strict

You can combine strict mode with audit mode:

    glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode audit --strictness strict

> **Recommended default:**
> For most use cases, `--mode simple --strictness strict` provides the cleanest,
> HR‑ready output. Audit modes are intended for investigation and validation.

---

### 5. View your results
Open the generated files in Excel, VS Code, or your preferred tool:

- `cleaned.csv` — final cleaned data  
- `cleaned_summary.csv` — audit log (audit mode only)  
- `cleaned_report.txt` — detailed text report (audit mode only)

You now have a fully cleaned, analysis‑ready dataset.

---

## How It Works

The cleaner processes your CSV through a structured, multi‑stage pipeline designed to improve data quality while preserving the integrity of fields it does not explicitly modify. Each stage is logged when using `--verbose` and contributes to a final audit summary.

### Processing Pipeline

1. **Load the CSV** — Reads the file into memory, counts rows, and checks for basic structural issues.  
2. **Normalise column names** — Converts column headers to a consistent format (lowercase, underscores).  
3. **Trim whitespace** — Removes leading/trailing spaces from all string fields.  
4. **Apply name formatting** — Capitalises names and removes junk entries such as placeholder text.  
5. **Remove junk rows** — Filters out rows that contain no meaningful data.  
6. Validate emails — Checks email format, identifies potential issues, and applies mode-specific validation rules.  
7. **Parse dates of birth** — Converts valid dates into a consistent format and flags invalid ones.  
8. Apply strict filtering rules — Excludes records that fail critical validation checks from the cleaned dataset and places them in quarantine outputs for review.  
9. **Resolve duplicate identities** — In Simple Mode, records are merged only when the email address and date of birth are both valid and match exactly. Matching records are merged into a single row and notes are combined deterministically. Audit Mode does not perform identity deduplication.  
10. **Save outputs** — Writes the cleaned CSV, a summary CSV, and a text report to the output directory.

---

## Supported Fields and Cleaning Logic

The cleaner applies targeted transformations only to the fields it recognises. All other fields are preserved exactly as provided, ensuring compatibility with HR, CRM, finance, and operational datasets.

| Column name       | Cleaning applied                                                                 |
|-------------------|----------------------------------------------------------------------------------|
| `name`            | Whitespace trimming, normalisation, capitalisation, junk‑row detection           |
| `email`           | Format validation, strict filtering, junk‑row detection                          |
| `date_of_birth`   | Date parsing, invalid‑date detection, strict filtering                           |
| Other columns     | Preserved as‑is; no cleaning or validation applied                               |

---

## 🧠 How Identity and Deduplication Work

`glynn-cleaner` is designed primarily for HR‑style datasets, where identity cannot safely be inferred
from a single field.

### Identity Resolution Rules

For deduplication purposes, a *person* is defined using the following identity key:

- **Email address**
- **Date of birth**

Records are merged only when:

- the email address is valid,
- the date of birth is valid,
- the email addresses match exactly,
- the dates of birth match exactly.

If either identity field is invalid, the records are retained separately.

This conservative approach reduces the risk of accidental data loss while still removing high-confidence duplicates.

### Why not email‑only deduplication?

In real‑world HR data:
- email addresses may be shared, reused, or reassigned,
- historical records may contain corrected or conflicting personal details.

To avoid silent data loss, the cleaner **does not assume that one email equals one person**.
If identity cannot be proven, records are kept separate to minimise the risk of accidental data loss.

### Notes and Information Preservation

When multiple records are merged:
- all non‑blank notes are combined,
- duplicate note content is removed,
- the final notes field remains human‑readable.

No contextual information is discarded.

---

## 🔎 Audit Mode Explained

## Validation Modes Explained

glynn-cleaner supports two validation strategies:

### Lenient Validation

Lenient validation prioritises data retention.

Records are preserved wherever possible, even if issues are detected. Validation flags and suggested corrections may be generated, but records are generally retained for review.

Recommended when:
- investigating source data quality,
- performing exploratory analysis,
- maximising record retention.

### Strict Validation

Strict validation prioritises data quality.

Records that fail critical validation checks are excluded from the cleaned dataset and redirected to quarantine outputs for review.

Examples include:
- invalid email addresses,
- disposable email domains,
- invalid or unparseable dates,
- records missing required identity information.

Recommended when:
- preparing HR datasets,
- preparing CRM imports,
- producing production-ready datasets,
- minimising downstream data quality issues.

### Mode Summary

| Mode | Purpose |
|--------|--------|
| Simple + Lenient | Maximum retention with automatic cleaning |
| Simple + Strict | Clean operational dataset with quarantine review |
| Audit + Lenient | Investigation and validation with maximum transparency |
| Audit + Strict | Detailed review of records that fail strict validation |

Audit mode prioritises **transparency over minimal output**.

As a result, audit outputs may still contain:
- multiple records sharing the same email address,
- multiple names associated with one email,
- records that look similar but cannot be confidently merged.

This is intentional.

Audit mode is designed to:
- surface ambiguity,
- explain why rows were kept or removed,
- provide evidence for every decision.

If two records cannot be proven to represent the same individual, both are retained.
Audit Mode never performs identity deduplication and is intended for investigation, troubleshooting, and compliance-oriented review.

### Validation Behaviour Matrix

The following table summarises how glynn-cleaner handles common validation scenarios across the available operating modes.

| Scenario | Simple + Lenient | Simple + Strict | Audit + Lenient | Audit + Strict |
|-----------|-----------|-----------|-----------|-----------|
| Valid email | Keep | Keep | Keep | Keep |
| Invalid email | Retain and flag | Quarantine | Retain and flag | Quarantine |
| Disposable email | Retain and flag | Quarantine | Retain and flag | Quarantine |
| Invalid date of birth | Retain and flag | Quarantine | Retain and flag | Quarantine |
| Missing email | Retain and flag | Quarantine | Retain and flag | Quarantine |
| Missing date of birth | Retain and flag | Quarantine | Retain and flag | Quarantine |
| Known provider typo (e.g. `yaho.com`) | Automatically corrected where a safe fix exists | Quarantine for review | Retain original value and provide suggested fix | Quarantine and provide suggested fix |
| Duplicate identity (valid email + valid date of birth match) | Merge records | Merge records | Retain both records | Retain both records |

### Notes

- **Lenient validation** prioritises maximum retention and minimises data loss.
- **Strict validation** prioritises maximum correctness and routes problematic records to quarantine outputs.
- **Simple Mode** focuses on producing a clean operational dataset.
- **Audit Mode** focuses on transparency, traceability, and investigation.
- Quarantined records are never silently discarded and remain available for review, correction, and possible reinstatement.
- Automatic corrections are only applied when the cleaner can make a high-confidence determination.

---

### 🔎 Audit Fields

Audit Mode adds additional review fields, including:

| Field | Description |
|---------|---------|
| email_original | Original email value from source data |
| email_valid | Email validation result |
| email_suggested_fix | Suggested correction where available |
| date_of_birth_raw | Original date value |
| date_of_birth_valid | Date validation result |


---

### 📅 Date Parsing and UK Date Formats

glynn-cleaner assumes UK-style date formats (DD/MM/YYYY) when parsing slash-separated dates.

Examples:

- `03/11/1985` → `1985-11-03`
- `12/05/1990` → `1990-05-12`

Recognised dates are normalised to ISO format (`YYYY-MM-DD`) wherever possible.

Examples of accepted formats:

- `03/11/1985`
- `12/05/1990`
- `1992.07.14`
- `14 08 1993`
- `1990-05-12`

Dates that cannot be parsed reliably are marked as invalid.

In lenient mode, records with invalid dates are retained and flagged.

In strict mode, records with invalid dates are excluded from the cleaned dataset and placed in quarantine outputs for review.

---

## Behaviour With Unknown or Alternative Column Names

The cleaner does not attempt to guess or infer the meaning of columns. This prevents accidental mis‑cleaning of fields that share similar names but contain unrelated data.

Examples:
- Columns such as `dob`, `D.O.B`, `birthdate`, or `dateOfBirth` will **not** be treated as `date_of_birth` unless they use the exact name.  
- A column named `email_address` will not receive email validation unless it is named `email`.  
- Additional fields such as `address`, `postcode`, `department`, or `employee_id` will be included in the output unchanged.

This ensures predictable behaviour and avoids corrupting data.

### Advisory for Best Results
To ensure the cleaner applies all available logic, use the exact column names listed in the table above.

If your dataset uses alternative names, you may:
- rename the columns before running the cleaner, or  
- allow them to pass through unchanged.

All unrecognised fields are preserved. If a record fails strict validation, it is excluded from the cleaned dataset and placed in quarantine outputs so that no information is silently lost.

---

## 🖥️ CLI Preview

<p align="center">
  <img src="https://via.placeholder.com/800x300.png?text=CLI+Preview+Goes+Here" alt="glynn-cleaner CLI preview" width="80%">
</p>

---

## 🚀 Features
- Removes blank rows and junk rows  
- Normalises column names  
- Cleans, validates, and suggests corrections for common email issues  
- Detects and standardises date formats  
- Provides Excel‑safe date suggestions  
- Capitalises names for professional polish  
- Generates a summary CSV of all changes  
- Supports simple and audit modes  
- Supports strict and lenient validation  
- Fully CLI‑driven for repeatable workflows  

---

## 📦 Installation

Once published to PyPI/TestPyPI:

    pip install glynn-cleaner

For local development:

    python -m glynn_cleaner --help

---

## 🧩 Requirements
- Python 3.10+  
- pip  
- pandas  
- python-dateutil  
- UTF‑8 CSV files  

Install dependencies locally:

    pip install -r requirements.txt

---

## 🛠 Usage

Simple Mode:

    python -m glynn_cleaner input.csv output.csv --mode simple

Audit Mode:

    python -m glynn_cleaner input.csv output.csv --mode audit

Strict Validation:

    python -m glynn_cleaner input.csv output.csv --strict

Combined:

    python -m glynn_cleaner input.csv output.csv --mode audit --strict

---

## Output Files

Depending on the selected mode and validation options, glynn-cleaner may generate:

- Cleaned CSV
- Quarantined CSV
- Summary CSV
- Audit report (audit mode)
- Formatted Excel workbook containing:
  - Cleaned Data
  - Quarantined Rows
  - Summary

---

## 📁 Project Structure

    glynn-cleaner/
    │
    ├── glynn_cleaner/
    │   ├── cleaner.py
    │   ├── helpers/
    │   ├── __init__.py
    │   └── ...
    │
    ├── tests/
    ├── README.md
    ├── pyproject.toml
    └── setup.cfg

---

## 🧪 Testing

    pytest

---

## 🗺️ Roadmap
- Additional date formats  
- Improved email validation  
- Config file support  
- Excel input support  
- Plugin system  
- GUI prototype  
- Web-based version  

---

## 💡 Why This Tool Exists
Most analysts and small businesses spend too much time fixing messy CSV files. This tool provides a fast, predictable, repeatable way to clean data without writing code or manually fixing the same issues repeatedly.

---

## 📝 Changelog

### Unreleased
- Initial public release preparation  
- README improvements  
- Added Quick Start, CLI Preview, Roadmap  
- Repository structure standardised  
- Audit Mode now preserves all non-junk records and skips identity deduplication
- Added validation-aware identity deduplication
- Email suggestion handling improved for common provider typos
- Added additional automated tests for deduplication behaviour
- Added generated edge-case test data for regression testing

### v1.3.0
- First stable public release
- Full support for simple and audit modes
- Strict and lenient validation
- Identity‑based deduplication (email + date of birth)
- Notes preservation and merging
- Email validation
- Date parsing with ambiguity handling
- Name capitalisation
- Summary CSV generation
- Junk row removal
- Column normalisation
- CLI interface
- Logging and reporting 

---

## 🧩 Versioning Strategy
Semantic Versioning (SemVer):

    MAJOR.MINOR.PATCH

- MAJOR for breaking changes  
- MINOR for new features  
- PATCH for fixes 

---

## ❓ Frequently Asked Questions

### Why do I see the same email address multiple times in the output?

This is expected behaviour.

`glynn-cleaner` does **not** assume that one email address uniquely identifies a person.
In real‑world HR and operational datasets, email addresses can be:

- shared between people,
- reused historically,
- reassigned,
- incorrectly entered,
- or associated with corrected personal details over time.

For this reason, records are only merged when **both email and date of birth match and are valid**.
If identity cannot be proven, records remain separate to avoid silent data loss.

---

### Why doesn’t the cleaner deduplicate on email alone?

Email‑only deduplication looks attractive, but it is unsafe for HR‑style data.

Using email alone can incorrectly merge:
- different people sharing an inbox,
- historical records with corrected dates of birth,
- reused or reassigned email addresses.

To remain **auditable and predictable**, `glynn-cleaner` uses a conservative identity key:
**email + date of birth**.

This ensures records are only merged when there is strong evidence they represent the same individual.

---

### Audit mode output looks repetitive or messy. Is something wrong?

No — this is intentional.

Audit mode prioritises **transparency over minimal output**. It is designed to:
- surface ambiguity,
- show why records were kept or removed,
- explain why some records could not be merged.

If two records cannot be confidently proven to represent the same person, both are retained and fully visible.
Simple mode exists for users who prefer a cleaner operational view.

---

### Which mode should I use most of the time?

For most users, the recommended default is:

`--mode simple --strictness strict`

This produces the cleanest, HR‑ready dataset.

Use **audit mode** when you need to:
- understand why rows were removed,
- investigate data quality issues,
- validate upstream data sources,
- provide compliance or troubleshooting evidence.

---

### Why were some rows excluded from the cleaned dataset in strict mode?

Lenient mode prioritises maximum data retention.

Records are preserved wherever possible, even when validation issues are detected. Where applicable, validation flags and suggested corrections are provided to help users review potential problems.

Strict mode prioritises maximum data quality.

Records that fail critical validation checks are excluded from the cleaned dataset and placed in quarantine outputs for review. This ensures the final cleaned dataset contains only high-confidence records while still allowing users to inspect and recover records if required.

Examples of records that may be quarantined in strict mode include:

- invalid email addresses,
- disposable email domains,
- invalid or unparseable dates of birth,
- records with missing or insufficient identity information,
- records that fail other strict validation rules.

This allows you to choose between:

- **Maximum retention** (lenient validation)
- **Maximum correctness** (strict validation)

Importantly, quarantined records are not silently discarded. They remain available for investigation, correction, and possible reinstatement.

---

### Why are some dates treated as invalid even though they look reasonable?

glynn-cleaner uses UK date conventions (DD/MM/YYYY) when parsing slash-separated dates.

For example:

- `03/11/1985` → 3 November 1985
- `12/05/1990` → 12 May 1990

Recognised dates are normalised into ISO format (`YYYY-MM-DD`) for consistency.

Dates that cannot be parsed reliably are treated as invalid.

In lenient mode, records with invalid dates are retained and flagged.

In strict mode, records with invalid dates are removed.

---

### Does the cleaner modify columns it doesn’t recognise?

No.

Only recognised fields (`name`, `email`, `date_of_birth`) are validated or transformed.
All other columns are preserved **exactly as provided**.

This ensures compatibility with HR, finance, CRM, and operational datasets.

---

### Can deduplication rules be made more aggressive?

Not by default.

The current behaviour is deliberately conservative to avoid data loss.
More aggressive strategies (such as email‑only deduplication) may be considered in the future,
but would always be explicit, documented, and opt‑in.

---

## 🤝 Contributing
Contributions welcome. See `CONTRIBUTING.md`.

---

## 📜 License
MIT License — see `LICENSE`.

---

## 🙌 Acknowledgements
Built with a focus on clarity, reliability, and real‑world analyst workflows.






