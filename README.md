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

- [Overview](#-overview)
- [Quick Start](#-quick-start)
- [How It Works](#how-it-works)
- [Supported Fields and Cleaning Logic](#supported-fields-and-cleaning-logic)
- [How Identity and Deduplication Work](#-how-identity-and-deduplication-work)
- [Operating Modes and Validation](#operating-modes-and-validation)
- [CLI Preview](#cli-preview)
- [Features](#-features)
- [Installation](#-installation)
- [Usage](#-usage)
- [Output Files](#-output-files)
- [Project Structure](#-project-structure)
- [Testing](#-testing)
- [Roadmap](#-roadmap)
- [Changelog](#-changelog)
- [Versioning Strategy](#-versioning-strategy)
- [Frequently Asked Questions](#-frequently-asked-questions)
- [Why This Tool Exists](#-why-this-tool-exists)
- [Contributing](#-contributing)
- [License](#-license)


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

Simple Mode performs automatic cleaning and produces
an operational dataset with minimal intervention.

```bash
glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode simple
```

Depending on the validation settings, the cleaner generates:

- `cleaned.csv` — cleaned dataset
- `cleaned_summary.csv` — processing statistics
- `cleaned_report.txt` — human-readable cleaning report
- `cleaned_workbook.xlsx` — formatted Excel workbook

When strict validation identifies invalid records, an additional
`cleaned_quarantined.csv` file is generated for review.

The Excel workbook contains:

- **Cleaned Data** — records retained after cleaning
- **Quarantined Rows** — records excluded by strict validation
- **Summary** — processing statistics and quarantine counts

For the recommended strict configuration, use:

```bash
glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode simple --strictness strict
```

---

### 3. Run the cleaner in Audit Mode

Audit Mode provides detailed reporting, validation flags,
suggested corrections, and audit-friendly outputs designed
for investigation and review.

Unlike Simple Mode, Audit Mode preserves all non-junk records
in lenient validation and does not perform identity deduplication.

```bash
glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode audit
```

This generates:

- `cleaned.csv` — cleaned dataset containing audit fields
- `cleaned_summary.csv` — processing and validation statistics
- `cleaned_report.txt` — human-readable cleaning report
- `cleaned_workbook.xlsx` — formatted Excel workbook

Audit Mode includes additional review fields such as:

- `email_original` — original email value
- `email_valid` — email validation result
- `email_suggested_fix` — suggested correction where available
- `date_of_birth_raw` — original date value
- `date_of_birth_valid` — date validation result

### Audit Mode with Strict Validation

Strict validation excludes records that fail critical validation
checks from the cleaned dataset and places them in quarantine
outputs for review.

```bash
glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode audit --strictness strict
```

When records are quarantined, the cleaner also generates:

- `cleaned_quarantined.csv` — records requiring review

The Excel workbook contains:

- **Cleaned Data** — records retained after validation
- **Quarantined Rows** — records excluded by strict validation
- **Summary** — processing statistics and quarantine counts

Audit Mode preserves investigation detail and never performs
identity deduplication.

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

Once cleaning is complete, open the generated files in Excel,
VS Code, or your preferred data analysis tool.

The following outputs are available:

| File | Description |
|------|-------------|
| `cleaned.csv` | Final cleaned dataset containing retained records |
| `cleaned_quarantined.csv` | Records excluded by strict validation, generated when quarantine records exist |
| `cleaned_summary.csv` | Processing statistics, validation results, and quarantine counts |
| `cleaned_report.txt` | Human-readable report summarising the cleaning process |
| `cleaned_workbook.xlsx` | Formatted Excel workbook containing cleaned data, quarantined records, and summary statistics |

### Excel Workbook

The Excel workbook contains three worksheets:

**Cleaned Data**
- Records retained after cleaning and validation
- Normalised dates and cleaned values
- Ready for further analysis or processing

**Quarantined Rows**
- Records excluded from the cleaned dataset
- Original invalid values preserved where applicable
- Validation flags and quarantine reasons for review

**Summary**
- Total records processed
- Invalid email and date counts
- Duplicate removal statistics
- Quarantine breakdown
- Final cleaned record count

### Workbook Formatting

All three worksheets include:

- Bold column headers
- Frozen header rows
- Automatically sized columns

### Reviewing Quarantined Records

Quarantined records are not silently discarded.

Users can inspect the original values, identify validation issues,
correct records where appropriate, and decide whether to
reintroduce them into their source dataset.

For most operational datasets, the recommended configuration is:

```bash
glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode simple --strictness strict
```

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

## Operating Modes and Validation

glynn-cleaner combines two operating modes (Simple and Audit)
with two validation strategies (Lenient and Strict).

This provides four operating combinations, allowing users
to choose between automatic cleaning, maximum data retention,
strict validation, and detailed investigation.

### Validation Modes Explained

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

## CLI Preview

<p align="center">
  <img src="https://via.placeholder.com/800x300.png?text=CLI+Preview+Goes+Here" alt="glynn-cleaner CLI preview" width="80%">
</p>

---

## 🚀 Features

### Data Cleaning
- Removes blank and junk rows
- Normalises column names and trims whitespace
- Capitalises names consistently
- Parses and standardises dates of birth
- Supports UK date formats
- Validates email addresses
- Detects common email provider typos
- Detects disposable email domains
- Provides suggested email corrections

### Validation and Identity
- Simple and Audit operating modes
- Strict and Lenient validation
- Four documented operating combinations
- Validation-aware identity deduplication
- Conservative identity matching using email and date of birth
- Deterministic note merging and duplicate note removal
- Quarantine workflow for invalid records

### Reporting and Excel Output
- Cleaned CSV output
- Quarantined records CSV
- Summary CSV with processing statistics
- Human-readable cleaning report
- Excel workbook containing:
  - Cleaned Data
  - Quarantined Rows
  - Summary
- Bold worksheet headers
- Frozen header rows
- Automatically sized columns
- Original values preserved for quarantine review

### Reliability and Automation
- Command-line interface
- Automated pytest regression suite
- Validation behaviour matrix tests
- End-to-end workflow tests
- GitHub Actions continuous integration
- Isolated disposable-domain testing  

---

## 📦 Installation

Once published to PyPI/TestPyPI:

```bash
pip install glynn-cleaner
```

For local development, install the project in editable mode:

```bash
python -m pip install -e .
```

Verify the installation:

```bash
glynn-cleaner --help
```

Alternatively, run the cleaner directly as a Python module:

```bash
python -m glynn_cleaner.cleaner --help
```

---

## 🧩 Requirements

- Python 3.10+
- pip
- UTF-8 encoded CSV input files

Project dependencies are declared in `pyproject.toml` and
installed automatically when installing the package.

Key dependencies include:

- `pandas` — CSV processing and data manipulation
- `openpyxl` — Excel workbook generation and formatting
- `colorama` — terminal colour support
- `requests` — HTTP requests

### Install for Local Development

Install the project and its development dependencies:

```bash
python -m pip install -e ".[dev]"
```

This installs the package in editable mode together with
the dependencies needed to run its automated tests.

---

## 🛠 Usage

glynn-cleaner provides a command-line interface supporting
Simple and Audit modes with Lenient or Strict validation.

### Simple Mode

```bash
python -m glynn_cleaner.cleaner --input input.csv --output output.csv --mode simple
```

### Audit Mode

```bash
python -m glynn_cleaner.cleaner --input input.csv --output output.csv --mode audit
```

### Strict Validation

```bash
python -m glynn_cleaner.cleaner --input input.csv --output output.csv --mode simple --strictness strict
```

### Audit Mode with Strict Validation

```bash
python -m glynn_cleaner.cleaner --input input.csv --output output.csv --mode audit --strictness strict
```

### Additional Options

| Option | Description |
|--------|-------------|
| `--input`, `-i` | Input CSV file |
| `--output`, `-o` | Output CSV file |
| `--mode`, `-m` | Select `simple` or `audit` |
| `--strictness`, `-s` | Select `lenient` or `strict` |
| `--dry-run` | Run without writing normal output files |
| `--summary-only` | Generate reporting outputs without cleaned data |
| `--verbose` | Enable detailed logging |
| `--quiet` | Reduce console output |
| `--version` | Display the installed version |

### Help

Display all available options:

```bash
python -m glynn_cleaner.cleaner --help
```

---

## 📄 Output Files

glynn-cleaner generates several output files to support
data cleaning, validation, reporting, and review.

### Generated Files

| File | Description |
|------|-------------|
| `cleaned.csv` | Final dataset containing records retained after cleaning |
| `cleaned_quarantined.csv` | Records excluded by strict validation, generated when quarantined records exist |
| `cleaned_summary.csv` | Processing statistics, validation counts, and quarantine breakdown |
| `cleaned_report.txt` | Human-readable report describing the cleaning results |
| `cleaned_workbook.xlsx` | Formatted Excel workbook containing cleaned data, quarantined records, and summary statistics |

Output filenames are derived from the specified output CSV filename.

For example:

```bash
glynn-cleaner --input input/sample.csv --output output/cleaned.csv --mode simple --strictness strict
```

### Excel Workbook Structure

The generated Excel workbook contains three worksheets:

1. **Cleaned Data**
   - Records retained after cleaning and validation
   - Normalised values and dates

2. **Quarantined Rows**
   - Records excluded by strict validation
   - Original invalid values preserved where applicable
   - Validation flags and quarantine reasons

3. **Summary**
   - Input and output information
   - Operating mode and strictness
   - Rows loaded and removed
   - Duplicate removal statistics
   - Quarantine breakdown
   - Final cleaned row count

### Workbook Formatting

All worksheets include:

- Bold column headers
- Frozen header rows
- Automatically sized columns

### Output Behaviour

- **Simple Mode** produces operational cleaned data.
- **Audit Mode** retains additional validation and investigation fields.
- **Lenient validation** prioritises record retention.
- **Strict validation** excludes invalid records from cleaned data and places them in quarantine outputs.
- **Summary-only mode** produces reporting outputs without generating the cleaned dataset or Excel workbook.
- **Dry-run mode** allows the cleaning process to be evaluated without writing normal output files.

Quarantined records remain available for investigation,
correction, and possible reinstatement.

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

glynn-cleaner includes an automated pytest suite covering
validation, data cleaning, reporting, and end-to-end workflows.

### Test Coverage

The test suite includes:

- Validation behaviour across all four operating combinations
- Email validation and disposable-domain detection
- Date parsing and validation
- Identity-based deduplication
- Duplicate note merging and preservation
- Audit Mode behaviour
- Strict and Lenient filtering
- Quarantine generation and reporting
- Excel workbook creation and formatting
- Summary and report consistency
- End-to-end cleaning workflows

### Running Tests

Run the complete test suite:

```bash
python -m pytest
```

Run an individual test file:

```bash
python -m pytest tests/test_validation_behaviour_matrix.py -v
```

Identify slow tests:

```bash
python -m pytest --durations=10
```

### Continuous Integration

The project uses GitHub Actions to run automated tests
when changes are pushed to the repository.

### Current Test Status

- 68 automated tests passing
- GitHub Actions passing
- Validation behaviour matrix fully covered
- End-to-end workflow testing implemented

Test counts may increase as new functionality is introduced.

---

## 🗺️ Roadmap

The roadmap outlines completed functionality, upcoming development
priorities, and longer-term plans for glynn-cleaner.

### ✅ Completed

- [x] Simple and Audit operating modes
- [x] Strict and Lenient validation
- [x] Validation behaviour matrix
- [x] Email validation and provider typo detection
- [x] Disposable email domain detection
- [x] UK date parsing and normalisation
- [x] Validation-aware identity deduplication
- [x] Duplicate note preservation and merging
- [x] Quarantine workflow for invalid records
- [x] Summary CSV and human-readable reporting
- [x] Formatted Excel workbook output
- [x] Automated validation and integration tests
- [x] End-to-end workflow testing
- [x] GitHub Actions test automation
- [x] Disposable-domain test isolation
- [x] Workbook generation optimisation

### 🔧 Next Priorities

- [ ] Release-readiness review
- [ ] CLI usability and help-text improvements
- [ ] Improved error handling and diagnostics
- [ ] Documentation and example verification
- [ ] Clean-environment installation testing
- [ ] Performance benchmarking

### 📋 Planned Features

- [ ] Configuration file support
- [ ] Custom validation rules
- [ ] Custom disposable-domain lists
- [ ] Additional date formats
- [ ] Excel input support
- [ ] Worksheet selection for Excel input

### 🔮 Future Development

- [ ] GUI prototype
- [ ] Plugin architecture
- [ ] Web-based interface
- [ ] Additional input and output formats  

---

## 💡 Why This Tool Exists
Most analysts and small businesses spend too much time fixing messy CSV files. This tool provides a fast, predictable, repeatable way to clean data without writing code or manually fixing the same issues repeatedly.

---

## 📝 Changelog

### Unreleased

#### Features and Improvements

- Added formatted Excel workbook output with three worksheets:
  - Cleaned Data
  - Quarantined Rows
  - Summary
- Added quarantine reporting for records failing strict validation
- Improved preservation of original invalid values
- Added bold headers, frozen rows, and automatic column sizing
- Improved common email provider typo detection
- Added validation-aware identity deduplication
- Improved deterministic note merging and duplicate note removal
- Clarified Simple, Audit, Strict, and Lenient operating behaviours

#### Testing and Reliability

- Expanded automated regression coverage to 68 tests
- Added 28 validation behaviour matrix tests
- Added duplicate identity and note-merging tests
- Added workbook output validation tests
- Added summary and report consistency tests
- Added end-to-end workflow testing
- Isolated disposable-domain caches during testing
- Added controlled disposable-domain data for cleaning tests
- Verified automated testing through GitHub Actions

#### Performance and Maintenance

- Removed redundant Excel workbook generation
- Improved test isolation and reliability
- Investigated test execution performance
- Removed tracked Python cache files from the repository

#### Documentation

- Updated README to reflect quarantine and workbook functionality
- Added the validation behaviour matrix
- Expanded testing documentation
- Updated feature descriptions and roadmap
- Improved Quick Start and output-file documentation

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

In strict mode, records with invalid dates are excluded from the
cleaned dataset and placed in quarantine outputs for review.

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






