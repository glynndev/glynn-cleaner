import sqlite3
import os
import pytest
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from filelock import Timeout

from glynn_cleaner.helpers.file_cleanup import find_expired_jobs
from glynn_cleaner.helpers.file_cleanup import get_job_files
from glynn_cleaner.helpers.file_cleanup import cleanup_expired_jobs
from glynn_cleaner.helpers.file_cleanup import _delete_job_files
from glynn_cleaner.helpers.file_cleanup import reserve_job_for_cleanup
from glynn_cleaner.helpers.file_cleanup import find_stale_cleanup_jobs
from glynn_cleaner.helpers.file_cleanup import complete_job_cleanup
from glynn_cleaner.helpers.file_cleanup import verify_cleanup_token
from glynn_cleaner.helpers.file_cleanup import execute_locked_expired_job_cleanup
from glynn_cleaner.helpers.file_cleanup import reclaim_stale_cleanup_job
from glynn_cleaner.helpers.file_cleanup import cleanup_worker_lock
from glynn_cleaner.cleanup_worker import cleanup_worker_cli
from glynn_cleaner.cleanup_worker import log_cleanup_dry_run
from glynn_cleaner.helpers.file_cleanup import recover_stale_cleanup_job
from pathlib import Path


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
                cleanup_started_at TEXT,
                cleanup_token TEXT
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

        token_unpaid = reserve_job_for_cleanup(
            conn, "expired_unpaid", now.isoformat()
        )

        token_completed = reserve_job_for_cleanup(
            conn, "expired_completed", now.isoformat()
        )

        token_failed = reserve_job_for_cleanup(
            conn, "expired_failed", now.isoformat()
        )

        assert isinstance(token_unpaid, str)
        assert isinstance(token_completed, str)
        assert isinstance(token_failed, str)

        assert len({
            token_unpaid,
            token_completed,
            token_failed,
        }) == 3

        assert reserve_job_for_cleanup(
            conn, "active_unpaid", now.isoformat()
        ) is None

        assert reserve_job_for_cleanup(
            conn, "paid_job", now.isoformat()
        ) is None

        assert reserve_job_for_cleanup(
            conn, "processing_job", now.isoformat()
        ) is None

        assert reserve_job_for_cleanup(
            conn, "expired_unpaid", now.isoformat()
        ) is None

        stored_tokens = dict(
            conn.execute(
                "SELECT job_id, cleanup_token FROM jobs"
            )
        )

        assert stored_tokens["expired_unpaid"] == token_unpaid
        assert stored_tokens["expired_completed"] == token_completed
        assert stored_tokens["expired_failed"] == token_failed

        assert stored_tokens["active_unpaid"] is None
        assert stored_tokens["paid_job"] is None
        assert stored_tokens["processing_job"] is None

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


def test_complete_job_cleanup_requires_matching_token(tmp_path):
    """
    Only the current reservation token can finalise cleanup.
    """

    db_path = tmp_path / "completion_test.db"

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (
                job_id,
                status,
                cleanup_started_at,
                cleanup_token
            )
            VALUES (?, ?, ?, ?)
        """, (
            "test_job",
            "cleaning_up",
            datetime.now(timezone.utc).isoformat(),
            "current_token",
        ))

        conn.commit()

        # Incorrect token must not complete cleanup.
        assert not complete_job_cleanup(
            conn,
            "test_job",
            "incorrect_token",
        )

        status = conn.execute(
            "SELECT status FROM jobs WHERE job_id = ?",
            ("test_job",),
        ).fetchone()[0]

        assert status == "cleaning_up"

        # Correct token should complete cleanup.
        assert complete_job_cleanup(
            conn,
            "test_job",
            "current_token",
        )

        conn.commit()

        row = conn.execute("""
            SELECT status, cleanup_started_at, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, ("test_job",)).fetchone()

        assert row == ("expired", None, None)

        # Repeated completion must be rejected.
        assert not complete_job_cleanup(
            conn,
            "test_job",
            "current_token",
        )


def test_verify_cleanup_token(tmp_path):
    """
    Only the current cleanup reservation token
    should be recognised as valid.
    """

    db_path = tmp_path / "token_verification_test.db"

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (
                job_id,
                status,
                cleanup_token
            )
            VALUES (?, ?, ?)
        """, (
            "test_job",
            "cleaning_up",
            "current_token",
        ))

        conn.commit()

        assert verify_cleanup_token(
            conn,
            "test_job",
            "current_token",
        )

        assert not verify_cleanup_token(
            conn,
            "test_job",
            "incorrect_token",
        )

        assert not verify_cleanup_token(
            conn,
            "missing_job",
            "current_token",
        )

        # Simulate a completed cleanup.
        conn.execute("""
            UPDATE jobs
            SET status = 'expired',
                cleanup_token = NULL
            WHERE job_id = ?
        """, ("test_job",))

        conn.commit()

        assert not verify_cleanup_token(
            conn,
            "test_job",
            "current_token",
        )


def test_execute_expired_job_cleanup(tmp_path):
    """
    Verify that an expired job's files are deleted
    and its database status becomes expired.
    """

    db_path = tmp_path / "integrated_cleanup_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    input_file = input_dir / f"{job_id}.csv"
    output_file = output_dir / f"{job_id}.csv"
    unrelated_file = output_dir / "important_data.csv"

    input_file.write_text("test input", encoding="utf-8")
    output_file.write_text("test output", encoding="utf-8")
    unrelated_file.write_text("preserve me", encoding="utf-8")

    expired_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (job_id, status, expires_at)
            VALUES (?, ?, ?)
        """, (
            job_id,
            "completed",
            expired_at,
        ))

        conn.commit()

    result = execute_locked_expired_job_cleanup(
        job_id=job_id,
        db_path=str(db_path),
        project_root=str(tmp_path),
    )

    assert result["status"] == "expired"
    assert result["deleted_count"] == 2

    assert not input_file.exists()
    assert not output_file.exists()
    assert unrelated_file.exists()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("""
            SELECT status, cleanup_started_at, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    assert row == ("expired", None, None)


def test_execute_cleanup_rejects_ineligible_jobs(tmp_path):
    """
    Unexpired, paid and processing jobs must not
    have their files deleted.
    """

    db_path = tmp_path / "ineligible_cleanup_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    now = datetime.now(timezone.utc)
    expired = (now - timedelta(hours=1)).isoformat()
    future = (now + timedelta(hours=1)).isoformat()

    jobs = [
        (
            "123e4567-e89b-42d3-a456-426614174001",
            "awaiting_payment",
            future,
        ),
        (
            "123e4567-e89b-42d3-a456-426614174002",
            "paid",
            expired,
        ),
        (
            "123e4567-e89b-42d3-a456-426614174003",
            "processing",
            expired,
        ),
    ]

    test_files = []

    for job_id, status, expiry in jobs:
        input_file = input_dir / f"{job_id}.csv"
        output_file = output_dir / f"{job_id}.csv"

        input_file.write_text("test input", encoding="utf-8")
        output_file.write_text("test output", encoding="utf-8")

        test_files.extend([input_file, output_file])

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (job_id, status, expires_at)
            VALUES (?, ?, ?)
        """, jobs)

        conn.commit()

    for job_id, status, expiry in jobs:
        result = execute_locked_expired_job_cleanup(
            job_id=job_id,
            db_path=str(db_path),
            project_root=str(tmp_path),
        )

        assert result["status"] == "not_eligible"

    with sqlite3.connect(db_path) as conn:
        statuses = dict(
            conn.execute("SELECT job_id, status FROM jobs")
        )

    assert statuses == {
        jobs[0][0]: "awaiting_payment",
        jobs[1][0]: "paid",
        jobs[2][0]: "processing",
    }

    # All ineligible job files must remain untouched.
    for path in test_files:
        assert path.exists()


def test_execute_cleanup_handles_partial_deletion_failure(
    tmp_path,
    monkeypatch,
):
    """
    A deletion failure must prevent the job
    from being marked as expired.
    """

    db_path = tmp_path / "partial_failure_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    input_file = input_dir / f"{job_id}.csv"
    output_file = output_dir / f"{job_id}.csv"

    input_file.write_text("test input", encoding="utf-8")
    output_file.write_text("test output", encoding="utf-8")

    expired_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (job_id, status, expires_at)
            VALUES (?, ?, ?)
        """, (
            job_id,
            "completed",
            expired_at,
        ))

        conn.commit()

    original_unlink = Path.unlink

    def failing_unlink(self, *args, **kwargs):
        if self == output_file:
            raise PermissionError("Simulated deletion failure")

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    result = execute_locked_expired_job_cleanup(
        job_id=job_id,
        db_path=str(db_path),
        project_root=str(tmp_path),
    )

    assert result["status"] == "cleanup_failed"
    assert result["deleted_count"] == 1
    assert len(result["errors"]) == 1

    assert not input_file.exists()
    assert output_file.exists()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("""
            SELECT status, cleanup_started_at, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    assert row[0] == "cleaning_up"
    assert row[1] is not None
    assert row[2] is not None


def test_reclaim_stale_cleanup_job(tmp_path):
    """
    Only stale cleanup reservations may be reclaimed.
    """

    db_path = tmp_path / "stale_reclaim_test.db"

    now = datetime.now(timezone.utc)
    stale_time = (now - timedelta(minutes=30)).isoformat()
    recent_time = (now - timedelta(minutes=5)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.executemany("""
            INSERT INTO jobs (
                job_id,
                status,
                cleanup_started_at,
                cleanup_token
            )
            VALUES (?, ?, ?, ?)
        """, [
            ("stale_job", "cleaning_up", stale_time, "old_token"),
            ("recent_job", "cleaning_up", recent_time, "recent_token"),
            ("completed_job", "completed", stale_time, None),
        ])

        conn.commit()

        new_token = reclaim_stale_cleanup_job(
            conn,
            "stale_job",
            now.isoformat(),
        )

        assert isinstance(new_token, str)
        assert new_token != "old_token"

        assert reclaim_stale_cleanup_job(
            conn,
            "recent_job",
            now.isoformat(),
        ) is None

        assert reclaim_stale_cleanup_job(
            conn,
            "completed_job",
            now.isoformat(),
        ) is None

        conn.commit()

        rows = {
            row[0]: (row[1], row[2], row[3])
            for row in conn.execute("""
                SELECT job_id, status, cleanup_started_at, cleanup_token
                FROM jobs
            """)
        }

    assert rows["stale_job"] == (
        "cleaning_up",
        now.isoformat(),
        new_token,
    )

    assert rows["recent_job"] == (
        "cleaning_up",
        recent_time,
        "recent_token",
    )

    assert rows["completed_job"] == (
        "completed",
        stale_time,
        None,
    )


def test_cleanup_worker_lock_prevents_overlap(tmp_path):
    """
    Only one cleanup worker may hold the lock at a time.
    """

    project_root = str(tmp_path)

    # First worker acquires the lock.
    with cleanup_worker_lock(project_root):

        # Second worker must be rejected.
        try:
            with cleanup_worker_lock(project_root):
                assert False, "Overlapping cleanup was allowed"

        except Timeout:
            pass

    # After release, another worker can acquire the lock.
    with cleanup_worker_lock(project_root):
        pass


def test_cleanup_worker_lock_across_processes(tmp_path):
    """
    A second Python process must not acquire
    a cleanup lock already held by this process.
    """

    project_root = str(tmp_path)

    child_code = """
import sys
from filelock import Timeout
from glynn_cleaner.helpers.file_cleanup import cleanup_worker_lock

try:
    with cleanup_worker_lock(sys.argv[1]):
        print("LOCK_ACQUIRED")
except Timeout:
    print("LOCK_BLOCKED")
"""

    # Parent process acquires the lock first.
    with cleanup_worker_lock(project_root):

        # Independent Python process attempts the same lock.
        result = subprocess.run(
            [sys.executable, "-c", child_code, project_root],
            capture_output=True,
            text=True,
            timeout=10,
        )

        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "LOCK_BLOCKED"

    # Once released, a new process should acquire the lock.
    result = subprocess.run(
        [sys.executable, "-c", child_code, project_root],
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "LOCK_ACQUIRED"


def test_locked_cleanup_rejects_overlapping_worker(tmp_path):
    """
    A locked cleanup must refuse to run when
    another worker already holds the lock.
    """

    project_root = str(tmp_path)
    db_path = str(tmp_path / "unused_test.db")

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    # Simulate an existing cleanup worker.
    with cleanup_worker_lock(project_root):

        result = execute_locked_expired_job_cleanup(
            job_id=job_id,
            db_path=db_path,
            project_root=project_root,
        )

        assert result == {
            "job_id": job_id,
            "status": "worker_busy",
        }

    # No database should have been created.
    assert not Path(db_path).exists()


def test_cleanup_worker_cli_dry_run(
    tmp_path,
    monkeypatch,
    capsys,
):
    """
    The cleanup worker CLI must remain read-only.
    """

    db_path = tmp_path / "worker_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    input_file = input_dir / f"{job_id}.csv"
    output_file = output_dir / f"{job_id}.csv"

    input_file.write_text("test input", encoding="utf-8")
    output_file.write_text("test output", encoding="utf-8")

    expired_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()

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

        conn.execute("""
            INSERT INTO jobs (job_id, status, expires_at)
            VALUES (?, ?, ?)
        """, (
            job_id,
            "completed",
            expired_at,
        ))

        conn.commit()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "glynn-cleaner-cleanup",
            "--db-path",
            str(db_path),
            "--project-root",
            str(tmp_path),
        ],
    )

    cleanup_worker_cli()

    output = capsys.readouterr().out

    assert "Dry run: 1 expired jobs found." in output
    assert job_id in output
    assert "Files: 2" in output

    # Dry-run must not delete files.
    assert input_file.exists()
    assert output_file.exists()

    # Dry-run must not modify database status.
    with sqlite3.connect(db_path) as conn:
        status = conn.execute(
            "SELECT status FROM jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()[0]

    assert status == "completed"

        # Verify that the CLI created a dry-run log.
    log_path = tmp_path / "cleanup_dry_run.log"

    assert log_path.exists()

    log_content = log_path.read_text(encoding="utf-8")

    assert "dry_run=True" in log_content
    assert "expired_jobs=1" in log_content
    assert "files=2" in log_content


def test_log_cleanup_dry_run(tmp_path):
    """
    Verify that dry-run summaries are appended
    without recording customer job identifiers.
    """

    log_path = tmp_path / "cleanup_dry_run.log"

    log_cleanup_dry_run(
        project_root=str(tmp_path),
        job_count=3,
        file_count=6,
    )

    assert log_path.exists()

    content = log_path.read_text(encoding="utf-8")

    assert "dry_run=True" in content
    assert "expired_jobs=3" in content
    assert "files=6" in content

    # A second run must append rather than overwrite.
    log_cleanup_dry_run(
        project_root=str(tmp_path),
        job_count=1,
        file_count=2,
    )

    lines = log_path.read_text(
        encoding="utf-8"
    ).splitlines()

    assert len(lines) == 2
    assert "expired_jobs=3" in lines[0]
    assert "expired_jobs=1" in lines[1]


def test_cleanup_interruption_preserves_reservation(
    tmp_path,
    monkeypatch,
):
    """
    An interrupted cleanup must not mark a job expired.
    """

    db_path = tmp_path / "interrupted_cleanup_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    input_file = input_dir / f"{job_id}.csv"
    output_file = output_dir / f"{job_id}.csv"

    input_file.write_text("test input", encoding="utf-8")
    output_file.write_text("test output", encoding="utf-8")

    expired_at = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (job_id, status, expires_at)
            VALUES (?, ?, ?)
        """, (
            job_id,
            "completed",
            expired_at,
        ))

        conn.commit()

    original_unlink = Path.unlink

    def interrupted_unlink(self, *args, **kwargs):
        if self == output_file:
            raise KeyboardInterrupt(
                "Simulated worker interruption"
            )

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        interrupted_unlink,
    )

    with pytest.raises(KeyboardInterrupt):
        execute_locked_expired_job_cleanup(
            job_id=job_id,
            db_path=str(db_path),
            project_root=str(tmp_path),
        )

    # First file was deleted before interruption.
    assert not input_file.exists()

    # Second file remains.
    assert output_file.exists()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("""
            SELECT status, cleanup_started_at, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    assert row[0] == "cleaning_up"
    assert row[1] is not None
    assert row[2] is not None


def test_recover_stale_cleanup_job(tmp_path):
    """
    Recover an interrupted cleanup by deleting
    remaining files and completing the job.
    """

    db_path = tmp_path / "recovery_test.db"

    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"

    input_dir.mkdir()
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    # Simulate an input file already deleted.
    output_file = output_dir / f"{job_id}.csv"
    output_file.write_text("remaining output", encoding="utf-8")

    now = datetime.now(timezone.utc)
    expired_at = (now - timedelta(hours=2)).isoformat()
    stale_started = (now - timedelta(minutes=30)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (
                job_id,
                status,
                expires_at,
                cleanup_started_at,
                cleanup_token
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            job_id,
            "cleaning_up",
            expired_at,
            stale_started,
            "old_token",
        ))

        conn.commit()

    result = recover_stale_cleanup_job(
        job_id=job_id,
        db_path=str(db_path),
        project_root=str(tmp_path),
    )

    assert result["status"] == "expired"
    assert result["deleted_count"] == 1
    assert result["recovered"] is True

    assert not output_file.exists()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("""
            SELECT status, cleanup_started_at, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    assert row == ("expired", None, None)


def test_recover_cleanup_rejects_recent_reservation(tmp_path):
    """
    Recent cleanup reservations must not be reclaimed.
    """

    db_path = tmp_path / "recent_recovery_test.db"

    output_dir = tmp_path / "output"
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    output_file = output_dir / f"{job_id}.csv"
    output_file.write_text("preserve me", encoding="utf-8")

    now = datetime.now(timezone.utc)

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (
                job_id,
                status,
                expires_at,
                cleanup_started_at,
                cleanup_token
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            job_id,
            "cleaning_up",
            (now - timedelta(hours=2)).isoformat(),
            (now - timedelta(minutes=5)).isoformat(),
            "current_token",
        ))

        conn.commit()

    result = recover_stale_cleanup_job(
        job_id=job_id,
        db_path=str(db_path),
        project_root=str(tmp_path),
    )

    assert result["status"] == "not_stale"

    # The file must remain untouched.
    assert output_file.exists()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("""
            SELECT status, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    assert row == ("cleaning_up", "current_token")


def test_recover_cleanup_rejects_busy_worker(tmp_path):
    """
    Recovery must not run while another worker
    holds the cleanup lock.
    """

    project_root = str(tmp_path)
    db_path = tmp_path / "busy_recovery_test.db"

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    # Simulate another active cleanup worker.
    with cleanup_worker_lock(project_root):

        result = recover_stale_cleanup_job(
            job_id=job_id,
            db_path=str(db_path),
            project_root=project_root,
        )

        assert result == {
            "job_id": job_id,
            "status": "worker_busy",
        }

    # Recovery must not create or modify a database.
    assert not db_path.exists()

def test_recover_cleanup_handles_deletion_failure(
    tmp_path,
    monkeypatch,
):
    """
    A deletion failure during recovery must leave
    the job reserved and must not mark it expired.
    """

    db_path = tmp_path / "recovery_failure_test.db"

    output_dir = tmp_path / "output"
    output_dir.mkdir()

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    output_file = output_dir / f"{job_id}.csv"
    output_file.write_text("preserve me", encoding="utf-8")

    now = datetime.now(timezone.utc)
    expired_at = (now - timedelta(hours=2)).isoformat()
    stale_started = (now - timedelta(minutes=30)).isoformat()

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT,
                expires_at TEXT,
                cleanup_started_at TEXT,
                cleanup_token TEXT
            )
        """)

        conn.execute("""
            INSERT INTO jobs (
                job_id,
                status,
                expires_at,
                cleanup_started_at,
                cleanup_token
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            job_id,
            "cleaning_up",
            expired_at,
            stale_started,
            "old_token",
        ))

        conn.commit()

    original_unlink = Path.unlink

    def failing_unlink(self, *args, **kwargs):
        if self == output_file:
            raise PermissionError("Simulated recovery deletion failure")

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", failing_unlink)

    result = recover_stale_cleanup_job(
        job_id=job_id,
        db_path=str(db_path),
        project_root=str(tmp_path),
    )

    assert result["status"] == "recovery_failed"
    assert result["deleted_count"] == 0
    assert len(result["errors"]) == 1

    # The failed file must remain.
    assert output_file.exists()

    with sqlite3.connect(db_path) as conn:
        row = conn.execute("""
            SELECT status, cleanup_started_at, cleanup_token
            FROM jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    assert row[0] == "cleaning_up"
    assert row[1] is not None
    assert row[2] is not None
    assert row[2] != "old_token"


def test_get_job_files_rejects_symlinked_directories(tmp_path):
    """
    Symlinked input/output directories must not be searched.
    """

    job_id = "123e4567-e89b-42d3-a456-426614174000"

    external_dir = tmp_path / "external"
    external_dir.mkdir()

    external_file = external_dir / f"{job_id}.csv"
    external_file.write_text(
        "must not be selected",
        encoding="utf-8",
    )

    input_dir = tmp_path / "input"

    try:
        input_dir.symlink_to(
            external_dir,
            target_is_directory=True,
        )
    except (OSError, NotImplementedError):
        pytest.skip(
            "Directory symlinks unavailable on this system"
        )

    files = get_job_files(
        job_id=job_id,
        project_root=str(tmp_path),
    )

    assert files == []
    assert external_file.exists()


def test_delete_job_files_rejects_symlink_after_selection(tmp_path):
    """
    A file replaced by a symlink after selection must not
    be deleted by the cleanup helper.
    """

    from uuid import uuid4

    job_id = str(uuid4())

    input_dir = tmp_path / "input"
    input_dir.mkdir()

    target_file = input_dir / f"{job_id}.csv"
    target_file.write_text("original upload", encoding="utf-8")

    external_file = tmp_path / "important_data.csv"
    external_file.write_text("must survive", encoding="utf-8")

    selected = get_job_files(
        job_id=job_id,
        project_root=str(tmp_path),
    )

    assert selected == [target_file]

    target_file.unlink()

    try:
        os.symlink(external_file, target_file)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks unavailable on this system")

    deleted_count, errors = _delete_job_files(selected)

    assert deleted_count == 0
    assert errors
    assert target_file.is_symlink()
    assert external_file.read_text(encoding="utf-8") == "must survive"


def test_delete_job_files_rejects_symlinked_parent_after_selection(tmp_path):
    """
    A parent directory replaced by a symlink after file
    selection must not allow deletion outside the approved directory.
    """
    from uuid import uuid4

    job_id = str(uuid4())

    input_dir = tmp_path / "input"
    input_dir.mkdir()

    original_file = input_dir / f"{job_id}.csv"
    original_file.write_text("original upload", encoding="utf-8")

    selected = get_job_files(
        job_id=job_id,
        project_root=str(tmp_path),
    )

    assert selected == [original_file]

    external_dir = tmp_path / "external"
    external_dir.mkdir()

    external_file = external_dir / f"{job_id}.csv"
    external_file.write_text("must survive", encoding="utf-8")

    # Preserve the original directory and its file.
    preserved_dir = tmp_path / "input_preserved"
    input_dir.rename(preserved_dir)

    try:
        input_dir.symlink_to(
            external_dir,
            target_is_directory=True,
        )
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks unavailable on this system")

    deleted_count, errors = _delete_job_files(selected)

    assert deleted_count == 0
    assert errors
    assert external_file.exists()
    assert external_file.read_text(encoding="utf-8") == "must survive"
    assert (preserved_dir / f"{job_id}.csv").exists()