import sqlite3
import os
import pytest
from datetime import datetime, timedelta, timezone

from glynn_cleaner.helpers.file_cleanup import find_expired_jobs
from glynn_cleaner.helpers.file_cleanup import get_job_files
from glynn_cleaner.helpers.file_cleanup import cleanup_expired_jobs
from glynn_cleaner.helpers.file_cleanup import _delete_job_files
from glynn_cleaner.helpers.file_cleanup import reserve_job_for_cleanup
from glynn_cleaner.helpers.file_cleanup import find_stale_cleanup_jobs


def test_find_expired_jobs(tmp_path):
    """
    Verify that expired jobs are identified correctly,
    while active and unexpired jobs are excluded.
    """

    db_path = tmp_path / "test_cleanup.db"

    now = datetime.now(timezone.utc)

    expired = (now - timedelta(hours=3)).isoformat()
    future = (now + timedelta(hours=3)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                input_file TEXT,
                output_file TEXT,
                expires_at TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (
                job_id,
                status,
                input_file,
                output_file,
                expires_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, [
            (
                "expired_unpaid",
                "awaiting_payment",
                "input/expired.csv",
                None,
                expired
            ),
            (
                "active_unpaid",
                "awaiting_payment",
                "input/active.csv",
                None,
                future
            ),
            (
                "active_processing",
                "processing",
                "input/processing.csv",
                None,
                expired
            ),
            (
                "expired_completed",
                "completed",
                "input/completed.csv",
                "output/completed.csv",
                expired
            )
        ])

        conn.commit()

    results = find_expired_jobs(str(db_path))

    job_ids = {job["job_id"] for job in results}

    assert job_ids == {
        "expired_unpaid",
        "expired_completed"
    }

    # Verify the function has not modified database records.
    with sqlite3.connect(db_path) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM jobs"
        ).fetchone()[0]

    assert count == 4

def test_find_expired_jobs_ignores_invalid_timestamps(tmp_path):
    """
    Jobs with missing, malformed, or timezone-naive
    expiry timestamps must not be selected for cleanup.
    """

    db_path = tmp_path / "test_invalid_expiry.db"

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                input_file TEXT,
                output_file TEXT,
                expires_at TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (
                job_id,
                status,
                input_file,
                output_file,
                expires_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, [
            ("missing", "completed", None, None, None),
            ("malformed", "completed", None, None, "not-a-date"),
            ("naive", "completed", None, None, "2026-01-01T12:00:00")
        ])

        conn.commit()

    results = find_expired_jobs(str(db_path))

    assert results == []

def test_get_job_files_selects_only_matching_files(tmp_path):
    """
    Verify that only files belonging to the specified
    UUID job are selected.
    """

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    expected_files = [
        input_dir / f"{job_id}.csv",
        output_dir / f"{job_id}.csv",
        output_dir / f"{job_id}_quarantined.csv",
        output_dir / f"{job_id}_summary.csv",
        output_dir / f"{job_id}_report.txt",
        output_dir / f"{job_id}_workbook.xlsx",
    ]

    for path in expected_files:
        path.write_text("test data", encoding="utf-8")

    # Unrelated development files must not be selected.
    unrelated_files = [
        input_dir / "test_dataset.csv",
        output_dir / "audit_test.csv",
        output_dir / "workbook_styled.csv",
    ]

    for path in unrelated_files:
        path.write_text("do not delete", encoding="utf-8")

    selected = get_job_files(job_id, str(tmp_path))

    assert set(selected) == set(expected_files)

    # Confirm all files remain untouched.
    for path in expected_files + unrelated_files:
        assert path.exists()

def test_get_job_files_rejects_invalid_ids(tmp_path):
    """
    Invalid or non-canonical job IDs must not
    produce any file selections.
    """

    invalid_ids = [
        "",
        "not-a-uuid",
        "../test_dataset",
        "123e4567-e89b-42d3-a456-426614174000.csv",
        "123E4567-E89B-42D3-A456-426614174000",
    ]

    for job_id in invalid_ids:
        assert get_job_files(job_id, str(tmp_path)) == []

def test_get_job_files_rejects_symlinks(tmp_path):
    """
    Symbolic links must never be selected for cleanup.
    """

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    external_file = tmp_path / "important_data.csv"
    external_file.write_text("must not delete", encoding="utf-8")

    symlink_path = input_dir / f"{job_id}.csv"

    try:
        os.symlink(external_file, symlink_path)
    except (OSError, NotImplementedError):
        pytest.skip("Symbolic links unavailable on this system")

    selected = get_job_files(job_id, str(tmp_path))

    assert symlink_path not in selected
    assert selected == []
    assert external_file.exists()

def cleanup_expired_jobs(
    db_path: str = "glynn_cleaner.db",
    project_root: str = ".",
    dry_run: bool = True,
) -> list[dict]:
    """
    Identify expired jobs and their associated files.

    Initial implementation supports dry-run only.
    No files or database records are modified.
    """

    if not dry_run:
        raise NotImplementedError(
            "Actual file deletion has not been implemented yet."
        )

    expired_jobs = find_expired_jobs(db_path)

    cleanup_results = []

    for job in expired_jobs:
        job_id = job["job_id"]

        files = get_job_files(
            job_id=job_id,
            project_root=project_root,
        )

        cleanup_results.append({
            "job_id": job_id,
            "status": job["status"],
            "files": [str(path) for path in files],
            "file_count": len(files),
            "dry_run": True,
        })

    return cleanup_results

def test_cleanup_expired_jobs_dry_run(tmp_path):
    """
    Dry-run should identify expired job files
    without deleting files or modifying SQLite.
    """

    db_path = tmp_path / "cleanup_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    expired_id = "123e4567-e89b-42d3-a456-426614174000"
    active_id = "123e4567-e89b-42d3-a456-426614174001"

    expired_input = input_dir / f"{expired_id}.csv"
    expired_output = output_dir / f"{expired_id}.csv"
    active_input = input_dir / f"{active_id}.csv"

    expired_input.write_text("expired input", encoding="utf-8")
    expired_output.write_text("expired output", encoding="utf-8")
    active_input.write_text("active input", encoding="utf-8")

    now = datetime.now(timezone.utc)

    expired_at = (now - timedelta(hours=1)).isoformat()
    active_until = (now + timedelta(hours=1)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                input_file TEXT,
                output_file TEXT,
                expires_at TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (
                job_id, status, input_file, output_file, expires_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, [
            (
                expired_id,
                "completed",
                str(expired_input),
                str(expired_output),
                expired_at,
            ),
            (
                active_id,
                "awaiting_payment",
                str(active_input),
                None,
                active_until,
            ),
        ])

        conn.commit()

    results = cleanup_expired_jobs(
        db_path=str(db_path),
        project_root=str(tmp_path),
        dry_run=True,
    )

    assert len(results) == 1
    assert results[0]["job_id"] == expired_id
    assert results[0]["file_count"] == 2
    assert results[0]["dry_run"] is True

    # Verify that no files were deleted.
    assert expired_input.exists()
    assert expired_output.exists()
    assert active_input.exists()

    # Verify that database records were not modified.
    with sqlite3.connect(db_path) as conn:
        statuses = dict(
            conn.execute("SELECT job_id, status FROM jobs").fetchall()
        )

    assert statuses[expired_id] == "completed"
    assert statuses[active_id] == "awaiting_payment"


def test_delete_job_files_removes_temporary_files(tmp_path):
    """
    Verify that the deletion helper removes only
    the temporary files explicitly supplied.
    """

    file_one = tmp_path / "test_one.csv"
    file_two = tmp_path / "test_two.csv"
    unrelated = tmp_path / "important_data.csv"

    file_one.write_text("delete me", encoding="utf-8")
    file_two.write_text("delete me too", encoding="utf-8")
    unrelated.write_text("keep me", encoding="utf-8")

    deleted_count, errors = _delete_job_files([
        file_one,
        file_two,
    ])

    assert deleted_count == 2
    assert errors == []

    assert not file_one.exists()
    assert not file_two.exists()
    assert unrelated.exists()


def test_delete_job_files_handles_missing_files(tmp_path):
    """
    Missing files should be treated as already removed.
    """

    existing_file = tmp_path / "existing.csv"
    missing_file = tmp_path / "missing.csv"

    existing_file.write_text("temporary data", encoding="utf-8")

    deleted_count, errors = _delete_job_files([
        existing_file,
        missing_file,
    ])

    assert deleted_count == 1
    assert errors == []

    assert not existing_file.exists()
    assert not missing_file.exists()


def test_reserve_job_for_cleanup(tmp_path):
    """
    Only expired, eligible jobs should be reserved.
    """

    db_path = tmp_path / "reservation_test.db"

    now = datetime.now(timezone.utc)
    expired = (now - timedelta(hours=1)).isoformat()
    future = (now + timedelta(hours=1)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (job_id, status, expires_at)
            VALUES (?, ?, ?)
        """, [
            ("expired_unpaid", "awaiting_payment", expired),
            ("expired_completed", "completed", expired),
            ("expired_failed", "failed", expired),
            ("active_unpaid", "awaiting_payment", future),
            ("paid_job", "paid", expired),
            ("processing_job", "processing", expired),
        ])

        conn.commit()

        assert reserve_job_for_cleanup(
            conn, "expired_unpaid", now.isoformat()
        )

        assert reserve_job_for_cleanup(
            conn, "expired_completed", now.isoformat()
        )

        assert reserve_job_for_cleanup(
            conn, "expired_failed", now.isoformat()
        )

        assert not reserve_job_for_cleanup(
            conn, "active_unpaid", now.isoformat()
        )

        assert not reserve_job_for_cleanup(
            conn, "paid_job", now.isoformat()
        )

        assert not reserve_job_for_cleanup(
            conn, "processing_job", now.isoformat()
        )

        # A job must not be reserved twice.
        assert not reserve_job_for_cleanup(
            conn, "expired_unpaid", now.isoformat()
        )

        conn.commit()

        statuses = dict(
            conn.execute("SELECT job_id, status FROM jobs")
        )

    assert statuses["expired_unpaid"] == "cleaning_up"
    assert statuses["expired_completed"] == "cleaning_up"
    assert statuses["expired_failed"] == "cleaning_up"

    assert statuses["active_unpaid"] == "awaiting_payment"
    assert statuses["paid_job"] == "paid"
    assert statuses["processing_job"] == "processing"

    # Verify cleanup reservation timestamps.
    with sqlite3.connect(db_path) as conn:
        timestamps = dict(
            conn.execute(
                "SELECT job_id, cleanup_started_at FROM jobs"
            )
        )

    assert timestamps["expired_unpaid"] == now.isoformat()
    assert timestamps["expired_completed"] == now.isoformat()
    assert timestamps["expired_failed"] == now.isoformat()

    assert timestamps["active_unpaid"] is None
    assert timestamps["paid_job"] is None
    assert timestamps["processing_job"] is None


def test_find_stale_cleanup_jobs(tmp_path):
    """
    Identify cleanup jobs older than the recovery threshold.
    """

    db_path = tmp_path / "stale_cleanup_test.db"

    now = datetime.now(timezone.utc)

    stale_time = (now - timedelta(minutes=30)).isoformat()
    recent_time = (now - timedelta(minutes=5)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                cleanup_started_at TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (
                job_id,
                status,
                cleanup_started_at
            )
            VALUES (?, ?, ?)
        """, [
            ("stale_job", "cleaning_up", stale_time),
            ("recent_job", "cleaning_up", recent_time),
            ("completed_job", "completed", stale_time),
            ("missing_timestamp", "cleaning_up", None),
            ("invalid_timestamp", "cleaning_up", "not-a-date"),
        ])

        conn.commit()

    results = find_stale_cleanup_jobs(
        db_path=str(db_path),
        stale_minutes=15,
    )

    job_ids = {job["job_id"] for job in results}

    assert job_ids == {"stale_job"}

    # Verify that no database records were modified.
    with sqlite3.connect(db_path) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM jobs"
        ).fetchone()[0]

    assert count == 5