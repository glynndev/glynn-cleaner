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

def test_invalid_email_simple_lenient_is_retained(tmp_path):
    """
    Simple + Lenient

    Invalid emails should be retained in lenient mode.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "invalidemail",
                "date_of_birth": "01/01/1990",
                "notes": "Invalid email test",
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

def test_invalid_email_simple_strict_is_quarantined(tmp_path):
    """
    Simple + Strict

    Invalid emails should be excluded from the
    cleaned dataset and moved to quarantine.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "invalidemail",
                "date_of_birth": "01/01/1990",
                "notes": "Invalid email test",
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
        "for invalid email in Simple + Strict mode"
    )

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "email"] == "invalidemail"

    assert quarantined.loc[0, "quarantine_reason"] == "Invalid email"

def test_invalid_dob_simple_lenient_is_retained(tmp_path):
    """
    Simple + Lenient

    Invalid dates of birth should be retained in lenient mode.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "99/99/9999",
                "notes": "Invalid DOB test",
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

def test_invalid_dob_simple_strict_is_quarantined(tmp_path):
    """
    Simple + Strict

    Invalid dates of birth should be excluded from the
    cleaned dataset and moved to quarantine.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "99/99/9999",
                "notes": "Invalid DOB test",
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
        "for invalid date of birth in Simple + Strict mode"
    )

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "date_of_birth"] == "99/99/9999"

    assert quarantined.loc[0, "quarantine_reason"] == "Invalid date"

def test_missing_email_simple_lenient_is_retained(tmp_path):
    """
    Simple + Lenient

    Records with missing email addresses should be retained.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "",
                "date_of_birth": "01/01/1990",
                "notes": "Missing email test",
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

def test_missing_email_simple_strict_is_quarantined(tmp_path):
    """
    Simple + Strict

    Records with missing email addresses should be
    quarantined.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "",
                "date_of_birth": "01/01/1990",
                "notes": "Missing email test",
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

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0
    assert len(quarantined) == 1

def test_missing_dob_simple_lenient_is_retained(tmp_path):
    """
    Simple + Lenient

    Records with missing DOB should be retained.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "",
                "notes": "Missing DOB test",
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

def test_missing_dob_simple_strict_is_quarantined(tmp_path):
    """
    Simple + Strict

    Records with missing DOB should be quarantined.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "",
                "notes": "Missing DOB test",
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

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0
    assert len(quarantined) == 1

def test_valid_record_simple_lenient_is_retained(tmp_path):
    """
    Simple + Lenient

    Valid records should be retained.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid record test",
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

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv"
    )

    assert not Path(quarantine_file).exists()

def test_valid_record_simple_strict_is_retained(tmp_path):
    """
    Simple + Strict

    Valid records should not be quarantined.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid record test",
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

    assert len(cleaned) == 1

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv"
    )

    assert not Path(quarantine_file).exists()

def test_typo_email_audit_lenient_preserves_original_and_suggestion(tmp_path):
    """
    Audit + Lenient

    Original typo email should be retained and a suggested
    fix should be provided.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@yaho.com",
                "date_of_birth": "01/01/1990",
                "notes": "Audit typo test",
            }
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

    assert len(result) == 1

    assert result.loc[0, "email_original"] == "amy@yaho.com"

    assert not result.loc[0, "email_valid"]

    assert result.loc[0, "email_suggested_fix"] == "amy@yahoo.com"

def test_typo_email_audit_strict_preserves_suggestion_and_quarantines(tmp_path):
    """
    Audit + Strict

    Original typo email should be preserved,
    suggested fix should be provided,
    and the record should be quarantined.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@yaho.com",
                "date_of_birth": "01/01/1990",
                "notes": "Audit strict typo test",
            }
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

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv"
    )

    assert Path(quarantine_file).exists(), (
        "Expected quarantine file to be created "
        "for typo email in Audit + Strict mode"
    )

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "email_original"] == "amy@yaho.com"

    assert not quarantined.loc[0, "email_valid"]

    assert (
        quarantined.loc[0, "email_suggested_fix"]
        == "amy@yahoo.com"
    )

    assert (
        quarantined.loc[0, "quarantine_reason"]
        == "Invalid email"
    )

def test_disposable_email_audit_lenient_preserves_evidence(tmp_path):
    """
    Audit + Lenient

    Disposable email should be retained and flagged.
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
        mode="audit",
        strictness="lenient",
    )

    result = pd.read_csv(output_file)

    assert len(result) == 1

    assert result.loc[0, "email_original"] == "test@mailinator.com"

    assert not result.loc[0, "email_valid"]

def test_disposable_email_audit_strict_preserves_evidence_and_quarantines(
    tmp_path,
):
    """
    Audit + Strict

    Disposable email should be quarantined while
    preserving audit information.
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
        mode="audit",
        strictness="strict",
    )

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "email_original"] == "test@mailinator.com"

    assert not quarantined.loc[0, "email_valid"]

    assert quarantined.loc[0, "quarantine_reason"] == "Invalid email"

def test_invalid_dob_audit_lenient_preserves_evidence(tmp_path):
    """
    Audit + Lenient

    Invalid DOB should be retained and flagged.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "99/99/9999",
                "notes": "Invalid DOB test",
            }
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

    assert len(result) == 1

    assert result.loc[0, "date_of_birth_raw"] == "99/99/9999"

    assert not result.loc[0, "date_of_birth_valid"]

def test_invalid_dob_audit_strict_preserves_evidence_and_quarantines(
    tmp_path,
):
    """
    Audit + Strict

    Invalid DOB should be quarantined while
    preserving audit information.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "99/99/9999",
                "notes": "Invalid DOB test",
            }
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

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "date_of_birth_raw"] == "99/99/9999"

    assert not quarantined.loc[0, "date_of_birth_valid"]

    assert quarantined.loc[0, "quarantine_reason"] == "Invalid date"

def test_invalid_email_audit_lenient_preserves_evidence(tmp_path):
    """
    Audit + Lenient

    Invalid emails should be retained and flagged.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "invalidemail",
                "date_of_birth": "01/01/1990",
                "notes": "Invalid email audit test",
            }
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

    assert len(result) == 1

    assert result.loc[0, "email_original"] == "invalidemail"

    assert not result.loc[0, "email_valid"]

    assert pd.isna(
        result.loc[0, "email_suggested_fix"]
    )

def test_invalid_email_audit_strict_preserves_evidence_and_quarantines(
    tmp_path,
):
    """
    Audit + Strict

    Invalid emails should be quarantined while
    preserving audit evidence.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "invalidemail",
                "date_of_birth": "01/01/1990",
                "notes": "Invalid email audit test",
            }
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

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert quarantined.loc[0, "email_original"] == "invalidemail"

    assert not quarantined.loc[0, "email_valid"]

    assert pd.isna(
        quarantined.loc[0, "email_suggested_fix"]
    )

    assert (
        quarantined.loc[0, "quarantine_reason"]
        == "Invalid email"
    )

def test_missing_email_audit_lenient_preserves_evidence(tmp_path):
    """
    Audit + Lenient

    Missing email should be retained and flagged.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "",
                "date_of_birth": "01/01/1990",
                "notes": "Missing email audit test",
            }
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

    assert len(result) == 1

    assert not result.loc[0, "email_valid"]

    assert pd.isna(
        result.loc[0, "email_suggested_fix"]
    )

def test_missing_email_audit_strict_preserves_evidence_and_quarantines(
    tmp_path,
):
    """
    Audit + Strict

    Missing email should be quarantined while
    preserving audit evidence.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "",
                "date_of_birth": "01/01/1990",
                "notes": "Missing email audit test",
            }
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

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert not quarantined.loc[0, "email_valid"]

    assert pd.isna(
        quarantined.loc[0, "email_suggested_fix"]
    )

    assert (
        quarantined.loc[0, "quarantine_reason"]
        == "Invalid email"
    )

def test_missing_dob_audit_lenient_preserves_evidence(tmp_path):
    """
    Audit + Lenient

    Missing DOB should be retained and flagged.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "",
                "notes": "Missing DOB audit test",
            }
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

    assert len(result) == 1

    assert not result.loc[0, "date_of_birth_valid"]

    assert pd.isna(
        result.loc[0, "date_of_birth_raw"]
    )

def test_missing_dob_audit_strict_preserves_evidence_and_quarantines(
    tmp_path,
):
    """
    Audit + Strict

    Missing DOB should be quarantined while
    preserving audit evidence.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "",
                "notes": "Missing DOB audit test",
            }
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

    cleaned = pd.read_csv(output_file)

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert Path(quarantine_file).exists()

    quarantined = pd.read_csv(quarantine_file)

    assert len(cleaned) == 0

    assert len(quarantined) == 1

    assert not quarantined.loc[0, "date_of_birth_valid"]

    assert pd.isna(
        quarantined.loc[0, "date_of_birth_raw"]
    )

    assert (
        quarantined.loc[0, "quarantine_reason"]
        == "Invalid date"
    )

def test_valid_record_audit_lenient_preserves_audit_columns(
    tmp_path,
):
    """
    Audit + Lenient

    Valid records should be retained and
    audit fields should be populated.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid audit test",
            }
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

    assert len(result) == 1

    assert result.loc[0, "email_valid"]

    assert result.loc[0, "date_of_birth_valid"]

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert not Path(quarantine_file).exists()

def test_valid_record_audit_strict_preserves_audit_columns(
    tmp_path,
):
    """
    Audit + Strict

    Valid records should not be quarantined and
    audit fields should remain available.
    """

    df = pd.DataFrame(
        [
            {
                "name": "Amy",
                "email": "amy@example.com",
                "date_of_birth": "01/01/1990",
                "notes": "Valid audit test",
            }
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

    assert len(result) == 1

    assert result.loc[0, "email_valid"]

    assert result.loc[0, "date_of_birth_valid"]

    quarantine_file = str(output_file).replace(
        ".csv",
        "_quarantined.csv",
    )

    assert not Path(quarantine_file).exists()