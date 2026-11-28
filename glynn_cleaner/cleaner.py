"""
Data Cleaning Tool
Author: Glynn Holland

Version:
    The current version is defined in glynn_cleaner.__version__.

Description:
    A command-line CSV cleaning utility supporting simple and audit modes,
    with lenient or strict validation. Generates cleaned output, a machine-
    readable summary CSV, and a human-readable text report.

Features:
    - Email validation (lenient or strict)
    - Date parsing and normalisation
    - Junk row removal
    - Duplicate removal
    - Name capitalisation
    - Dry-run mode (no files written)
    - Summary-only mode
    - Structured progress messages
    - Startup and success banners
"""

import pandas as pd
from pandas import ExcelWriter
from openpyxl.styles import Font
from datetime import datetime
import re
from glynn_cleaner import __version__

from glynn_cleaner.utils.file_helpers import (
    load_csv,
    save_csv,
    save_summary,
    save_text_report
)

from glynn_cleaner.utils.logger import (
    log_info,
    log_debug,
    log_warning,
    log_error
)

# ------------------------------------------------------------
# NEW EMAIL LOGIC (imports from your helper module)
# ------------------------------------------------------------
from glynn_cleaner.helpers.email_utils import (
    is_valid_email,
    suggest_email_fix
)

# ------------------------------------------------------------
# 24-HOUR BACKGROUND REFRESH LOOP FOR DISPOSABLE DOMAIN LIST
# ------------------------------------------------------------
from glynn_cleaner.helpers.email_disposable_loader import start_background_refresh


def clean_email_simple(email: str) -> str:
    """
    Simple mode email cleaning:
    - Keep valid emails unchanged.
    - Apply safe fixes when available.
    - Blank unfixable invalid emails.
    """
    if not isinstance(email, str):
        return ""

    email = email.strip()

    if is_valid_email(email):
        return email

    fix = suggest_email_fix(email)
    if fix:
        return fix

    return ""


def clean_email_audit(email: str) -> dict:
    """
    Audit mode email cleaning:
    Returns a dict with:
    - original
    - cleaned
    - valid
    - suggested_fix
    """
    if not isinstance(email, str):
        return {
            "original": email,
            "cleaned": "",
            "valid": False,
            "suggested_fix": ""
        }

    original = email.strip()
    valid = is_valid_email(original)

    suggested = ""

    if not valid:
        suggested = suggest_email_fix(original)

    return {
        "original": original,
        "valid": valid,
        "suggested_fix": suggested or ""
    }


# ------------------------------------------------------------
# Date parsing helpers (unchanged)
# ------------------------------------------------------------
def parse_date(date_str: str, strict: bool = False):
    if not isinstance(date_str, str) or not date_str.strip():
        return "", date_str, False

    original = date_str.strip()

    normalised = (
        original.replace(".", "-")
                .replace("/", "-")
                .replace(" ", "-")
    )

    if strict and not re.search(r"\b\d{4}\b", normalised):
        return "", original, False

    formats = [
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%m-%d-%Y",
        "%d-%m-%y",
        "%m-%d-%y",
    ]

    for fmt in formats:
        try:
            dt = datetime.strptime(normalised, fmt)

            if strict and "%y" in fmt:
                return "", original, False

            return dt.strftime("%Y-%m-%d"), original, True
        except ValueError:
            continue

    return "", original, False


def format_date_column(df, column="date_of_birth_cleaned", output_format="%Y-%m-%d"):
    if column in df.columns:
        df[column] = df[column].apply(
            lambda x: datetime.strptime(x, "%Y-%m-%d").strftime(output_format)
            if isinstance(x, str) and x.strip()
            else x
        )
    return df


# ------------------------------------------------------------
# Main cleaning function
# ------------------------------------------------------------
def clean_data(input_path: str, output_path: str, mode: str = "simple",
               strictness: str = "lenient", dry_run: bool = False,
               summary_only: bool = False):

    log_info("==============================================")
    log_info("        Glynn Cleaner — Data Cleaning Tool")
    log_info(f"                    Version {__version__}")
    log_info("==============================================")
    log_info(f"Mode: {mode} | Strictness: {strictness}")
    log_info("----------------------------------------------")

    step = 1
    total_steps = 10

    # Step 1 — Load CSV
    log_info(f"[{step}/{total_steps}] Loading CSV: {input_path}")
    step += 1

    df = load_csv(input_path)
    original_count = len(df)
    log_info(f"Rows loaded: {original_count}")

    # Step 2 — Column normalisation
    log_info(f"[{step}/{total_steps}] Normalising column names")
    step += 1

    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )
    log_debug(f"Normalised columns: {df.columns.tolist()}")

    column_map = {
        "email_address": "email",
        "dob": "date_of_birth",
        "dateofbirth": "date_of_birth",
    }
    df = df.rename(columns={k: v for k, v in column_map.items() if k in df.columns})

    # Step 3 — Trim whitespace
    log_info(f"[{step}/{total_steps}] Trimming whitespace")
    step += 1

    df = df.map(lambda x: x.strip() if isinstance(x, str) else x)

    df["email_original"] = df["email"]

    df["date_of_birth_original"] = df["date_of_birth"]

    # Step 4 — Capitalise names
    log_info(f"[{step}/{total_steps}] Applying name capitalisation")
    step += 1

    if "name" in df.columns:
        df["name"] = df["name"].str.title()

    # Step 5 — Remove junk rows
    log_info(f"[{step}/{total_steps}] Removing junk rows")
    step += 1

    def is_junk_row(row):
        vals = row.astype(str).str.strip()
        return all(v == "" or v == "'''" for v in vals)

    df = df.dropna(how="all")
    df = df[~df.apply(is_junk_row, axis=1)]
    removed_junk = original_count - len(df)
    log_info(f"Junk rows removed: {removed_junk}")

    # Step 6 — Email validation
    strict_flag = (strictness == "strict")
    log_info(f"[{step}/{total_steps}] Validating emails (strict={strict_flag})")
    step += 1

    if mode == "simple":

        if strict_flag:

            df["email_valid"] = df["email"].apply(
                lambda e: is_valid_email(e, strict=True)
            )

        else:

            df["email"] = df["email"].apply(clean_email_simple)

            df["email_valid"] = df["email"].apply(
                lambda e: is_valid_email(e)
            )

        df["email_suggested_fix"] = ""
    else:
        audit_results = df["email"].apply(clean_email_audit)
        df["email_original"] = audit_results.apply(lambda x: x["original"])
        df["email_valid"] = audit_results.apply(lambda x: x["valid"])
        df["email_suggested_fix"] = audit_results.apply(lambda x: x["suggested_fix"])

    invalid_email_count = (~df["email_valid"]).sum()
    log_info(f"Invalid emails detected: {invalid_email_count}")

    # Step 7 — Date parsing
    log_info(f"[{step}/{total_steps}] Parsing dates of birth")
    step += 1

    parsed = df["date_of_birth"].apply(lambda d: parse_date(d, strict=strict_flag))
    df["date_of_birth_cleaned"] = parsed.apply(lambda x: x[0])
    df["date_of_birth_raw"] = parsed.apply(lambda x: x[1])
    df["date_of_birth_valid"] = parsed.apply(lambda x: x[2])

    df["date_of_birth"] = df["date_of_birth_cleaned"]

    invalid_date_count = (~df["date_of_birth_valid"]).sum()
    log_info(f"Invalid dates detected: {invalid_date_count}")
    df = format_date_column(df)


    # Step 8 — Strict mode filtering
    removed_invalid_emails = 0
    removed_invalid_dates = 0

    quarantine_df = pd.DataFrame()

    if strict_flag:
        log_info(f"[{step}/{total_steps}] Applying strict filtering rules")
        step += 1

        invalid_email_rows = df[~df["email_valid"]].copy()

        if len(invalid_email_rows) > 0:
            invalid_email_rows["quarantine_reason"] = (
                "Invalid email"
            )

        before = len(df)
        df = df[df["email_valid"]]
        removed_invalid_emails = before - len(df)
        log_info(f"Rows removed due to invalid emails: {removed_invalid_emails}")

        invalid_date_rows = df[
            ~df["date_of_birth_valid"]
        ].copy()

        if len(invalid_date_rows) > 0:
            invalid_date_rows["quarantine_reason"] = (
                "Invalid date"
            )

        before = len(df)
        df = df[df["date_of_birth_valid"]]
        removed_invalid_dates = before - len(df)

        log_info(
            f"Rows removed due to invalid dates: "
            f"{removed_invalid_dates}"
        )

        quarantine_df = pd.concat(
            [invalid_email_rows, invalid_date_rows],
            ignore_index=True
        )

    else:
        log_info(f"[{step}/{total_steps}] Skipping strict filtering (lenient mode)")
        step += 1

    # Step 9 — Duplicate removal
    log_info(f"[{step}/{total_steps}] Removing duplicate rows")
    step += 1

    before = len(df)

    if "name" in df.columns:
        df["name"] = df["name"].astype(str).str.strip().str.title()

    if "email" in df.columns:
        df["email"] = df["email"].astype(str).str.strip().str.lower()

    if "date_of_birth" in df.columns:
        df["date_of_birth"] = df["date_of_birth"].astype(str).str.strip()

    # HR identity deduplication with note merging
    # One row per (email + date_of_birth), preserve all notes

    dedupe_keys = [col for col in ["email", "date_of_birth"] if col in df.columns]

    def merge_notes(series):
        values = (
            series.dropna()
            .astype(str)
            .str.strip()
        )
        values = [v for v in values if v]
        return "; ".join(sorted(set(values)))

    before = len(df)

    if mode == "simple":

        mergeable = df[
            df["email_valid"] &
            df["date_of_birth_valid"]
        ].copy()

        non_mergeable = df[
            ~(df["email_valid"] &
              df["date_of_birth_valid"])
        ].copy()

        mergeable = (
            mergeable
            .groupby(dedupe_keys, dropna=False, as_index=False)
            .agg({
                "name": "first",
                "notes": merge_notes
            })
        )

        df = pd.concat(
            [mergeable, non_mergeable],
            ignore_index=True
        )

    else:
        log_info("Audit mode selected — skipping identity merge")

    removed_dupes = before - len(df)
    log_info(f"Duplicates removed (identity merge): {removed_dupes}")


    final_count = len(df)

    # Final output columns
    log_info("Preparing final output columns")

    if mode == "simple":
        log_info("Simple mode selected — dropping helper columns")

        df = df[["name", "email", "date_of_birth", "notes"]]

    else:
        log_info("Audit mode selected — keeping helper columns")

        if "date_of_birth" in df.columns:
            df = df.drop(columns=["date_of_birth"])

        df = df.rename(columns={"date_of_birth_cleaned": "date_of_birth"})

    # Dry-run mode
    if dry_run:
        log_warning("Dry-run mode enabled — no output files will be written.")
        log_info("Cleaning process completed (dry-run).")

        log_info("Summary (dry-run):")
        log_info(f"  Rows loaded: {original_count}")
        log_info(f"  Junk rows removed: {removed_junk}")
        log_info(f"  Invalid emails removed: {removed_invalid_emails}")
        log_info(f"  Invalid dates removed: {removed_invalid_dates}")
        log_info(f"  Duplicates removed: {removed_dupes}")
        log_info(f"  Final row count: {final_count}")

        return

    # Step 10 — Save cleaned CSV
    log_info(f"[{step}/{total_steps}] Saving cleaned CSV")
    step += 1

    if not summary_only:
        save_csv(df, output_path)

        if len(quarantine_df) > 0:

            if mode == "simple":
                quarantine_df = quarantine_df.drop(
                    columns=["email_suggested_fix"],
                    errors="ignore"
                )

            quarantine_path = output_path.replace(
                ".csv",
                "_quarantined.csv"
            )

            if mode == "simple":

                # Restore original source values
                quarantine_df["email"] = (
                    quarantine_df["email_original"]
                )

                quarantine_df["date_of_birth"] = (
                    quarantine_df["date_of_birth_original"]
                )

                # Remove duplicate technical columns
                quarantine_df = quarantine_df.drop(
                    columns=[
                        "email_original",
                        "date_of_birth_original",
                        "date_of_birth_raw",
                        "date_of_birth_cleaned",
                    ],
                    errors="ignore"
                )

            save_csv(
                quarantine_df,
                quarantine_path
            )

            log_info(
                f"Quarantine file written: "
                f"{quarantine_path}"
            )

        workbook_path = output_path.replace(
            ".csv",
            "_workbook.xlsx"
        )

        with ExcelWriter(
            workbook_path,
            engine="openpyxl"
        ) as writer:

            df.to_excel(
                writer,
                sheet_name="Cleaned Data",
                index=False
            )

            quarantine_df.to_excel(
                writer,
                sheet_name="Quarantined Rows",
                index=False
            )

        log_info(
            f"Workbook written: {workbook_path}"
        )


    else:
        log_info("Skipping cleaned CSV (summary-only mode).")

    quarantine_breakdown = {}

    if len(quarantine_df) > 0:
        quarantine_breakdown = (
            quarantine_df["quarantine_reason"]
            .value_counts()
            .to_dict()
        )

    # Build summary
    summary = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "input_file": input_path,
        "output_file": output_path,
        "mode": mode,
        "strictness": strictness,
        "rows_loaded": original_count,
        "junk_rows_removed": removed_junk,
        "invalid_emails_removed": removed_invalid_emails,
        "invalid_dates_removed": removed_invalid_dates,
        "duplicates_removed": removed_dupes,
        "rows_quarantined": len(quarantine_df),

        "quarantine_invalid_email": quarantine_breakdown.get(
            "Invalid email", 0
        ),

        "quarantine_invalid_date": quarantine_breakdown.get(
            "Invalid date", 0
        ),

        "final_row_count": final_count,
    }

    summary_path = output_path.replace(".csv", "_summary.csv")
    save_summary(summary, summary_path)

    # Human-readable report
    report_text = f"""
CLEANING REPORT — {summary['timestamp']}
----------------------------------------
Input file: {input_path}
Output file: {output_path}

Mode: {mode}
Strictness: {strictness}

Rows loaded: {original_count}
Junk rows removed: {removed_junk}
Invalid emails removed: {removed_invalid_emails}
Invalid dates removed: {removed_invalid_dates}
Duplicates removed: {removed_dupes}
Rows quarantined: {len(quarantine_df)}

Quarantine Breakdown:
- Invalid email: {quarantine_breakdown.get('Invalid email', 0)}
- Invalid date: {quarantine_breakdown.get('Invalid date', 0)}

Final row count: {final_count}
"""
    report_path = output_path.replace(".csv", "_report.txt")
    save_text_report(report_text.strip(), report_path)

    if not summary_only:

        summary_df = pd.DataFrame(
            list(summary.items()),
            columns=["Metric", "Value"]
        )

        with ExcelWriter(
            workbook_path,
            engine="openpyxl"
        ) as writer:

            df.to_excel(
                writer,
                sheet_name="Cleaned Data",
                index=False
            )

            quarantine_df.to_excel(
                writer,
                sheet_name="Quarantined Rows",
                index=False
            )

            summary_df.to_excel(
                writer,
                sheet_name="Summary",
                index=False
            )

            workbook = writer.book

            header_font = Font(bold=True)

            for worksheet in workbook.worksheets:

                worksheet.freeze_panes = "A2"

                for cell in worksheet[1]:
                    cell.font = header_font

                for column_cells in worksheet.columns:

                    column_letter = column_cells[0].column_letter

                    max_length = 0

                    for cell in column_cells:

                        if cell.value is not None:

                            max_length = max(
                                max_length,
                                len(str(cell.value))
                        )

                    worksheet.column_dimensions[
                        column_letter
                    ].width = max_length + 2

        log_info(
            f"Workbook updated with Summary sheet: "
            f"{workbook_path}"
        )   

    # Success banner
    log_info("==============================================")
    log_info(f"        Cleaning Completed Successfully (v{__version__})")
    log_info("==============================================")


# ------------------------------------------------------------
# CLI entry point (UPDATED WITH VERSION FLAG)
# ------------------------------------------------------------
def clean_data_cli():
    import argparse
    import logging

    parser = argparse.ArgumentParser(
        description="Clean CSV data with optional audit and strictness modes.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )

    parser.add_argument("--input", "-i", default="input/sample_dirty_data.csv")
    parser.add_argument("--output", "-o", default="output/cleaned_output.csv")
    parser.add_argument("--mode", "-m", choices=["simple", "audit"], default="simple")
    parser.add_argument("--strictness", "-s", choices=["lenient", "strict"], default="lenient")

    # ⭐ Proper version flag
    parser.add_argument(
        "--version",
        action="version",
        version=f"Data Cleaning Tool v{__version__}"
    )

    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--summary-only", action="store_true")

    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--quiet", action="store_true")

    args = parser.parse_args()

    logger = logging.getLogger("cleaner_logger")
    if args.verbose:
        logger.setLevel(logging.DEBUG)
    elif args.quiet:
        logger.setLevel(logging.WARNING)
    else:
        logger.setLevel(logging.INFO)

    # Start background refresh loop
    start_background_refresh()

    clean_data(
        input_path=args.input,
        output_path=args.output,
        mode=args.mode,
        strictness=args.strictness,
        dry_run=args.dry_run,
        summary_only=args.summary_only
    )


if __name__ == "__main__":
    clean_data_cli()













