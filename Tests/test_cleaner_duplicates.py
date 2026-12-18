import pandas as pd
from pathlib import Path
from glynn_cleaner.cleaner import clean_data


def test_duplicate_row_removal(tmp_path):
    # Create a temporary CSV with duplicates
    input_file = tmp_path / "dupe_test.csv"
    input_file.write_text(
        "name,email,date_of_birth,notes\n"
        "John,john@example.com,1990-01-01,ok\n"
        "John , john@example.com ,1990-01-01 ,ok\n"  # duplicate with whitespace
        "JOHN,JOHN@EXAMPLE.COM,1990-01-01,ok\n"      # duplicate with case differences
        "Lucy,lucy@example.com,1993-08-14,valid\n"   # unique row
    )

    output_file = tmp_path / "cleaned.csv"

    clean_data(
        input_path=str(input_file),
        output_path=str(output_file),
        mode="simple",
        strictness="lenient",
        dry_run=False,
        summary_only=False,
    )

    df = pd.read_csv(output_file)

    # Only 2 unique rows should remain
    assert len(df) == 2

    # Check the remaining rows are the correct ones
    names = sorted(df["name"].tolist())
    assert names == ["John", "Lucy"]

    # Check the email for John is normalised and correct
    john_row = df[df["name"] == "John"].iloc[0]
    assert john_row["email"] == "john@example.com"
    assert john_row["date_of_birth"] == "1990-01-01"

def test_duplicate_identity_records_merge_notes(tmp_path):
    """
    Records with identical email and DOB should
    merge into a single record with combined notes.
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
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="simple",
        strictness="lenient",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 1

    assert result.loc[0, "notes"] == "First note; Second note"

    assert result.loc[0, "email"] == "amy@example.com"

def test_same_email_different_dob_not_merged(tmp_path):
    """
    Records sharing an email but having different
    dates of birth must remain separate.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "First person",
            },
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "02/02/1991",
                "notes": "Second person",
            },
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="simple",
        strictness="lenient",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 2

    assert set(result["date_of_birth"]) == {
        "1990-01-01",
        "1991-02-02",
    }

def test_different_email_same_dob_not_merged(tmp_path):
    """
    Records with different emails but identical
    dates of birth must remain separate.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "First person",
            },
            {
                "name": "Beth",
                "email": "beth@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Second person",
            },
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="simple",
        strictness="lenient",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 2

    assert set(result["email"]) == {
        "amy@example.com",
        "beth@example.com",
    }

def test_duplicate_notes_are_merged_without_repetition(tmp_path):
    """
    Duplicate identities should merge their notes,
    removing repeated note content.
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
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "First note",
            },
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Third note",
            },
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="simple",
        strictness="lenient",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 1

    assert result.loc[0, "notes"] == (
        "First note; Second note; Third note"
    )

def test_audit_mode_preserves_duplicate_records(tmp_path):
    """
    Audit Mode should retain duplicate identities
    without merging their notes.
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
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="audit",
        strictness="lenient",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 2

    assert set(result["notes"]) == {
        "First note",
        "Second note",
    }

def test_audit_strict_preserves_duplicate_records(tmp_path):
    """
    Audit + Strict should preserve duplicate records
    when both email and DOB are valid.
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
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="audit",
        strictness="strict",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 2

    assert set(result["notes"]) == {
        "First note",
        "Second note",
    }
