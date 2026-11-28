from pathlib import Path

import pandas as pd

from glynn_cleaner.cleaner import clean_data

def test_typo_email_simple_lenient_is_corrected(tmp_path):
    """
    Simple + Lenient

    Known provider typos should be automatically corrected
    when a safe correction is available.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@yaho.com",
                "date_of_birth": "01/01/1990",
                "notes": "Typo test",
            }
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
    assert result.loc[0, "email"] == "amy@yahoo.com"

def test_typo_email_simple_strict_is_quarantined(tmp_path):
    """
    Simple + Strict

    Known provider typos should be excluded from the
    cleaned dataset and moved to quarantine.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@yaho.com",
                "date_of_birth": "01/01/1990",
                "notes": "Typo test",
            }
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="simple",
        strictness="strict",
    )

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv"
    )


    assert Path(quarantine_file).exists(), (
        "Expected quarantine file to be created "
        "for typo email in Simple + Strict mode"
    )

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "email"] == "amy@yaho.com"

    assert quarantined.loc[0, "quarantine_reason"] == "Invalid email"

def test_disposable_email_simple_lenient_is_retained(tmp_path):
    """
    Simple + Lenient

    Disposable emails should be retained in lenient mode.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "test@mailinator.com",
                "date_of_birth": "01/01/1990",
                "notes": "Disposable email test",
            }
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

    cleaned = pd.read_csv(output_file)

    assert len(cleaned) == 1

def test_disposable_email_simple_strict_is_quarantined(tmp_path):
    """
    Simple + Strict

    Disposable emails should be excluded from the
    cleaned dataset and moved to quarantine.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "test@mailinator.com",
                "date_of_birth": "01/01/1990",
                "notes": "Disposable email test",
            }
        ]
    )

    input_file = tmp_path / "input.csv"
    output_file = tmp_path / "output.csv"

    df.to_csv(input_file, index=False)

    clean_data(
        str(input_file),
        str(output_file),
        mode="simple",
        strictness="strict",
    )

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv"
    )

    assert Path(quarantine_file).exists(), (
        "Expected quarantine file to be created "
        "for disposable email in Simple + Strict mode"
    )

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "email"] == "test@mailinator.com"

    assert quarantined.loc[0, "quarantine_reason"] == "Invalid email"