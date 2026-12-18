import pandas as pd
from openpyxl import load_workbook

from glynn_cleaner.cleaner import clean_data

def test_workbook_contains_expected_sheets(tmp_path):
    """
    Verify that the cleaner generates an Excel workbook
    containing all three expected worksheets.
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
                "notes": "Invalid email test",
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

    workbook_file = tmp_path / "cleaned_workbook.xlsx"

    assert workbook_file.exists()

    workbook = load_workbook(workbook_file)

    try:
        assert workbook.sheetnames == [
            "Cleaned Data",
            "Quarantined Rows",
            "Summary",
        ]
    finally:
        workbook.close()

def test_workbook_cleaned_data_contents(tmp_path):
    """
    Verify that the Cleaned Data worksheet contains
    valid records and excludes quarantined records.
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
                "notes": "Invalid email test",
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

    workbook_file = tmp_path / "cleaned_workbook.xlsx"

    workbook = load_workbook(workbook_file)

    try:
        sheet = workbook["Cleaned Data"]

        assert sheet.max_row == 2

        assert [cell.value for cell in sheet[1]] == [
            "name",
            "email",
            "date_of_birth",
            "notes",
        ]

        assert sheet["A2"].value == "Amy"
        assert sheet["B2"].value == "amy@example.com"
        assert sheet["C2"].value == "1990-01-01"
        assert sheet["D2"].value == "Valid record"

    finally:
        workbook.close()

def test_workbook_quarantined_rows_contents(tmp_path):
    """
    Verify that invalid records appear in the
    Quarantined Rows worksheet with their
    original values and quarantine reasons.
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
                "notes": "Invalid email test",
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

    workbook_file = tmp_path / "cleaned_workbook.xlsx"

    assert workbook_file.exists()

    workbook = load_workbook(workbook_file)

    try:
        sheet = workbook["Quarantined Rows"]

        assert sheet.max_row == 2

        assert [cell.value for cell in sheet[1]] == [
            "name",
            "email",
            "date_of_birth",
            "notes",
            "email_valid",
            "date_of_birth_valid",
            "quarantine_reason",
        ]

        assert sheet["A2"].value == "Bad Email"
        assert sheet["B2"].value == "invalidemail"
        assert sheet["C2"].value == "02/01/1990"
        assert sheet["D2"].value == "Invalid email test"

        assert sheet["E2"].value is False
        assert sheet["F2"].value is True
        assert sheet["G2"].value == "Invalid email"

    finally:
        workbook.close()

def test_workbook_summary_counts(tmp_path):
    """
    Verify that the Summary worksheet contains
    accurate cleaning and quarantine statistics.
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
                "notes": "Invalid email test",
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

    workbook_file = tmp_path / "cleaned_workbook.xlsx"
    workbook = load_workbook(workbook_file)

    try:
        sheet = workbook["Summary"]

        summary = {
            row[0]: row[1]
            for row in sheet.iter_rows(
                min_row=2,
                values_only=True
            )
        }

        assert summary["rows_loaded"] == 2
        assert summary["rows_quarantined"] == 1
        assert summary["quarantine_invalid_email"] == 1
        assert summary["quarantine_invalid_date"] == 0
        assert summary["final_row_count"] == 1

    finally:
        workbook.close()

def test_workbook_formatting(tmp_path):
    """
    Verify that all workbook sheets have
    bold headers, frozen rows and readable columns.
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
                "notes": "Invalid email test",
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

    workbook_file = tmp_path / "cleaned_workbook.xlsx"

    assert workbook_file.exists()

    workbook = load_workbook(workbook_file)

    try:
        for sheet in workbook.worksheets:

            # Check frozen header row
            assert sheet.freeze_panes == "A2"

            # Check bold headers
            for cell in sheet[1]:
                assert cell.font.bold is True

            # Check column widths
            for column_cells in sheet.columns:
                column_letter = column_cells[0].column_letter

                max_length = max(
                    len(str(cell.value))
                    for cell in column_cells
                    if cell.value is not None
                )

                expected_width = max_length + 2

                actual_width = sheet.column_dimensions[column_letter].width

                assert actual_width == expected_width

    finally:
        workbook.close()