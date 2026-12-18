import pandas as pd

from glynn_cleaner.cleaner import clean_data


def test_summary_row_counts_are_consistent(tmp_path):
    """
    Verify that summary statistics accurately
    reflect cleaned and quarantined records.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid record",
            },
            {
                "name": "Beth",
                "email": "beth@example.com",
                "date_of_birth": "02/01/1990",
                "notes": "Valid record",
            },
            {
                "name": "Bad Email",
                "email": "invalidemail",
                "date_of_birth": "03/01/1990",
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

    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="strict",
    )

    summary_file = tmp_path / "cleaned_summary.csv"

    summary = pd.read_csv(summary_file).iloc[0]

    assert summary["rows_loaded"] == 4

    assert summary["invalid_emails_removed"] == 1

    assert summary["invalid_dates_removed"] == 1

    assert summary["rows_quarantined"] == 2

    assert summary["final_row_count"] == 2

    # Check overall reconciliation
    assert summary["rows_loaded"] == (
        summary["junk_rows_removed"]
        + summary["invalid_emails_removed"]
        + summary["invalid_dates_removed"]
        + summary["duplicates_removed"]
        + summary["final_row_count"]
    )

def test_summary_matches_output_file_row_counts(tmp_path):
    """
    Verify that summary row counts match the actual
    cleaned and quarantined CSV files.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid record",
            },
            {
                "name": "Beth",
                "email": "beth@example.com",
                "date_of_birth": "02/01/1990",
                "notes": "Valid record",
            },
            {
                "name": "Bad Email",
                "email": "invalidemail",
                "date_of_birth": "03/01/1990",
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

    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="strict",
    )

    summary_file = tmp_path / "cleaned_summary.csv"
    quarantine_file = tmp_path / "cleaned_quarantined.csv"

    summary = pd.read_csv(summary_file).iloc[0]
    cleaned = pd.read_csv(output_file)
    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == summary["final_row_count"]

    assert len(quarantined) == summary["rows_quarantined"]

    assert len(df) == summary["rows_loaded"]

def test_text_report_matches_summary(tmp_path):
    """
    Verify that the text report contains the same
    cleaning statistics as the summary CSV.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid record",
            },
            {
                "name": "Beth",
                "email": "beth@example.com",
                "date_of_birth": "02/01/1990",
                "notes": "Valid record",
            },
            {
                "name": "Bad Email",
                "email": "invalidemail",
                "date_of_birth": "03/01/1990",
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

    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="strict",
    )

    summary_file = tmp_path / "cleaned_summary.csv"
    report_file = tmp_path / "cleaned_report.txt"

    assert summary_file.exists()
    assert report_file.exists()

    summary = pd.read_csv(summary_file).iloc[0]
    report = report_file.read_text(encoding="utf-8")

    assert f"Rows loaded: {summary['rows_loaded']}" in report

    assert (
        f"Invalid emails removed: "
        f"{summary['invalid_emails_removed']}"
    ) in report

    assert (
        f"Invalid dates removed: "
        f"{summary['invalid_dates_removed']}"
    ) in report

    assert (
        f"Duplicates removed: "
        f"{summary['duplicates_removed']}"
    ) in report

    assert (
        f"Rows quarantined: "
        f"{summary['rows_quarantined']}"
    ) in report

    assert (
        f"Final row count: "
        f"{summary['final_row_count']}"
    ) in report

def test_quarantine_breakdown_matches_actual_records(tmp_path):
    """
    Verify that quarantine reason counts match
    the actual quarantined records.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid record",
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

    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="strict",
    )

    summary_file = tmp_path / "cleaned_summary.csv"
    quarantine_file = tmp_path / "cleaned_quarantined.csv"

    assert summary_file.exists()
    assert quarantine_file.exists()

    summary = pd.read_csv(summary_file).iloc[0]
    quarantined = pd.read_csv(quarantine_file)

    reason_counts = quarantined[
        "quarantine_reason"
    ].value_counts()

    invalid_emails = reason_counts.get("Invalid email", 0)
    invalid_dates = reason_counts.get("Invalid date", 0)

    assert invalid_emails == 1
    assert invalid_dates == 1

    assert summary["quarantine_invalid_email"] == invalid_emails
    assert summary["quarantine_invalid_date"] == invalid_dates

    assert summary["rows_quarantined"] == len(quarantined)

    assert (
        summary["quarantine_invalid_email"]
        + summary["quarantine_invalid_date"]
        == summary["rows_quarantined"]
    )

def test_duplicate_removal_summary_is_accurate(tmp_path):
    """
    Verify that duplicate removal statistics
    match the actual cleaned output.
    """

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
                "name": "Beth",
                "email": "beth@example.com",
                "date_of_birth": "02/02/1991",
                "notes": "Separate person",
            },
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "cleaned.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="lenient",
    )

    summary_file = tmp_path / "cleaned_summary.csv"

    summary = pd.read_csv(summary_file).iloc[0]
    cleaned = pd.read_csv(output_file)

    # Three records were originally supplied
    assert summary["rows_loaded"] == 3

    # One duplicate identity should be merged
    assert summary["duplicates_removed"] == 1

    # Two distinct identities should remain
    assert summary["final_row_count"] == 2
    assert len(cleaned) == 2

    # No invalid records should be removed
    assert summary["invalid_emails_removed"] == 0
    assert summary["invalid_dates_removed"] == 0

    # Verify the merged record retains both notes
    amy = cleaned.loc[
        cleaned["email"] == "amy@example.com"
    ].iloc[0]

    assert amy["notes"] == "First note; Second note"

    # Verify overall row reconciliation
    assert (
        summary["rows_loaded"]
        == summary["duplicates_removed"]
        + summary["final_row_count"]
    )