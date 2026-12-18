import pandas as pd
from openpyxl import load_workbook

from glynn_cleaner.cleaner import clean_data


def test_complete_cleaning_workflow(tmp_path):
    """
    Test the complete Simple + Strict workflow.

    Verify:
    - Valid records are cleaned
    - Duplicate identities are merged
    - Invalid records are quarantined
    - Summary statistics are accurate
    - Text report is generated
    - Excel workbook contains all three worksheets
    """

    # Create a small test dataset
    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "First note",
            },
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Second note",
            },
            {
                "name": "Bad Email",
                "email": "invalidemail",
                "date_of_birth": "02/01/1990",
                "notes": "Invalid email",
            },
            {
                "name": "Bad Date",
                "email": "bad@example.com",
                "date_of_birth": "99/99/9999",
                "notes": "Invalid date",
            },
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "cleaned.csv"

    df.to_csv(input_file, index=False)

    # Run the complete cleaning pipeline
    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="strict",
    )

    # Identify expected output files
    quarantine_file = tmp_path / "cleaned_quarantined.csv"
    summary_file = tmp_path / "cleaned_summary.csv"
    report_file = tmp_path / "cleaned_report.txt"
    workbook_file = tmp_path / "cleaned_workbook.xlsx"

    # Check all output files exist
    assert output_file.exists()
    assert quarantine_file.exists()
    assert summary_file.exists()
    assert report_file.exists()
    assert workbook_file.exists()

    # Read CSV outputs
    cleaned = pd.read_csv(output_file)
    quarantined = pd.read_csv(quarantine_file)
    summary = pd.read_csv(summary_file).iloc[0]

    # Verify cleaned records
    assert len(cleaned) == 1
    assert cleaned.loc[0, "email"] == "amy@example.com"
    assert cleaned.loc[0, "date_of_birth"] == "1990-01-01"

    # Verify duplicate note merging
    assert cleaned.loc[0, "notes"] == (
        "First note; Second note"
    )

    # Verify quarantined records
    assert len(quarantined) == 2

    assert set(quarantined["quarantine_reason"]) == {
        "Invalid email",
        "Invalid date",
    }

    # Verify summary statistics
    assert summary["rows_loaded"] == 4
    assert summary["invalid_emails_removed"] == 1
    assert summary["invalid_dates_removed"] == 1
    assert summary["duplicates_removed"] == 1
    assert summary["rows_quarantined"] == 2
    assert summary["final_row_count"] == 1

    # Verify text report
    report = report_file.read_text(encoding="utf-8")

    assert "Rows loaded: 4" in report
    assert "Rows quarantined: 2" in report
    assert "Duplicates removed: 1" in report
    assert "Final row count: 1" in report

    # Verify Excel workbook
    workbook = load_workbook(workbook_file)

    try:
        assert workbook.sheetnames == [
            "Cleaned Data",
            "Quarantined Rows",
            "Summary",
        ]

        cleaned_sheet = workbook["Cleaned Data"]
        quarantine_sheet = workbook["Quarantined Rows"]
        summary_sheet = workbook["Summary"]

        # Headers plus cleaned records
        assert cleaned_sheet.max_row == 2

        # Headers plus quarantined records
        assert quarantine_sheet.max_row == 3

        # Verify workbook data
        assert cleaned_sheet["B2"].value == "amy@example.com"

        # Verify workbook formatting
        for sheet in workbook.worksheets:
            assert sheet.freeze_panes == "A2"

            for cell in sheet[1]:
                assert cell.font.bold is True

        # Verify Summary worksheet contains data
        assert summary_sheet.max_row > 1

    finally:
        workbook.close()