"""
Customer file retention and cleanup utilities.

Initial implementation:
- Read-only identification of expired jobs.
- No file deletion.
- No database modifications.
"""

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4
from filelock import FileLock, Timeout


def find_expired_jobs(db_path: str = "glynn_cleaner.db") -> list[dict]:
    """
    Return expired jobs that are not currently processing.

    This function is read-only.
    """

    now = datetime.now(timezone.utc)

    database = Path(db_path)

    if not database.exists():
        return []

    expired_jobs = []

    with sqlite3.connect(database) as conn:
        cursor = conn.execute("""
            SELECT job_id, status, input_file, output_file, expires_at
            FROM jobs
            WHERE expires_at IS NOT NULL
                AND status IN (
                    'awaiting_payment',
                    'completed',
                    'failed'
                )
                """)

        for job_id, status, input_file, output_file, expires_at in cursor:
            try:
                expiry = datetime.fromisoformat(expires_at)
            except (ValueError, TypeError):
                continue

            if expiry.tzinfo is None:
                continue

            if expiry <= now:
                expired_jobs.append({
                    "job_id": job_id,
                    "status": status,
                    "input_file": input_file,
                    "output_file": output_file,
                    "expires_at": expires_at,
                })

    return expired_jobs


def find_stale_cleanup_jobs(
    db_path: str = "glynn_cleaner.db",
    stale_minutes: int = 15,
) -> list[dict]:
    """
    Identify cleanup jobs that may have been interrupted.

    This function is read-only.
    It does not delete files or modify database records.
    """

    database = Path(db_path)

    if not database.exists():
        return []

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=stale_minutes)

    stale_jobs = []

    with sqlite3.connect(database) as conn:
        cursor = conn.execute("""
            SELECT job_id, status, cleanup_started_at
            FROM jobs
            WHERE status = 'cleaning_up'
              AND cleanup_started_at IS NOT NULL
        """)

        for job_id, status, started_at in cursor:
            try:
                started = datetime.fromisoformat(started_at)
            except (ValueError, TypeError):
                continue

            if started.tzinfo is None:
                continue

            if started <= cutoff:
                stale_jobs.append({
                    "job_id": job_id,
                    "status": status,
                    "cleanup_started_at": started_at,
                })

    return stale_jobs


def get_job_files(job_id: str, project_root: str = ".") -> list[Path]:
    """
    Return existing files belonging to a specific job.

    Only UUID-named files inside the approved input and output
    directories are considered.

    This function never deletes files.
    """

    # Validate the job identifier.
    try:
        parsed_id = UUID(job_id)
    except (ValueError, TypeError, AttributeError):
        return []

    # Require the canonical UUID representation.
    if str(parsed_id) != job_id:
        return []

    root = Path(project_root).resolve()

    filenames = {
        "input": [
            f"{job_id}.csv",
        ],
        "output": [
            f"{job_id}.csv",
            f"{job_id}_quarantined.csv",
            f"{job_id}_summary.csv",
            f"{job_id}_report.txt",
            f"{job_id}_workbook.xlsx",
        ],
    }

    matched_files = []

    for directory, names in filenames.items():

        directory_path = root / directory

        # Reject symbolic links at the directory level.
        if directory_path.is_symlink():
            continue

        approved_dir = directory_path.resolve()

        # Ensure the directory remains inside the project root.
        try:
            approved_dir.relative_to(root)
        except ValueError:
            continue

        for filename in names:
            candidate = approved_dir / filename

            # Never allow paths outside the approved directory.
            try:
                candidate.resolve().relative_to(approved_dir)
            except ValueError:
                continue

            # Reject symbolic links.
            if candidate.is_symlink():
                continue

            if candidate.is_file():
                matched_files.append(candidate)

    return matched_files


def reserve_job_for_cleanup(
    conn,
    job_id: str,
    now_iso: str,
) -> str | None:
    """
    Atomically reserve an expired job for cleanup.

    Returns a unique reservation token on success,
    or None when the job is not eligible.
    """

    token = str(uuid4())

    cursor = conn.execute("""
        UPDATE jobs
        SET status = 'cleaning_up',
            cleanup_started_at = ?,
            cleanup_token = ?
        WHERE job_id = ?
          AND status IN (
              'awaiting_payment',
              'completed',
              'failed'
          )
          AND expires_at IS NOT NULL
          AND expires_at <= ?
    """, (
        now_iso,
        token,
        job_id,
        now_iso
    ))

    if cursor.rowcount == 1:
        return token

    return None


def reclaim_stale_cleanup_job(
    conn,
    job_id: str,
    now_iso: str,
    stale_minutes: int = 15,
) -> str | None:
    """
    Replace the reservation token for a stale cleanup job.

    Returns a new token on success, otherwise None.

    This function does not delete files.
    """

    now = datetime.fromisoformat(now_iso)

    if now.tzinfo is None:
        return None

    cutoff = now - timedelta(minutes=stale_minutes)
    new_token = str(uuid4())

    cursor = conn.execute("""
        UPDATE jobs
        SET cleanup_started_at = ?,
            cleanup_token = ?
        WHERE job_id = ?
          AND status = 'cleaning_up'
          AND cleanup_started_at IS NOT NULL
          AND cleanup_started_at <= ?
    """, (
        now_iso,
        new_token,
        job_id,
        cutoff.isoformat(),
    ))

    if cursor.rowcount == 1:
        return new_token

    return None


def complete_job_cleanup(
    conn,
    job_id: str,
    cleanup_token: str,
) -> bool:
    """
    Mark a job as expired only if the cleanup token matches.

    Returns True when the job was updated successfully.
    """

    cursor = conn.execute("""
        UPDATE jobs
        SET status = 'expired',
            cleanup_started_at = NULL,
            cleanup_token = NULL
        WHERE job_id = ?
          AND status = 'cleaning_up'
          AND cleanup_token = ?
    """, (
        job_id,
        cleanup_token
    ))

    return cursor.rowcount == 1


def verify_cleanup_token(
    conn,
    job_id: str,
    cleanup_token: str,
) -> bool:
    """
    Confirm that a job is currently reserved
    by the supplied cleanup token.
    """

    row = conn.execute("""
        SELECT 1
        FROM jobs
        WHERE job_id = ?
          AND status = 'cleaning_up'
          AND cleanup_token = ?
    """, (
        job_id,
        cleanup_token
    )).fetchone()

    return row is not None


def _delete_job_files(files: list[Path]) -> tuple[int, list[str]]:
    """
    Delete previously validated job files.

    Returns:
        - Number of files successfully deleted.
        - List of deletion errors.

    This helper must only receive paths from get_job_files().
    """

    deleted_count = 0
    errors = []

    for path in files:
        try:
            # Reject parent directories replaced by symbolic links.
            if path.parent.is_symlink():
                errors.append(
                    f"{path.name}: symbolic link detected in parent directory"
                )
                continue

            # Reject symbolic links introduced after file selection.
            if path.is_symlink():
                errors.append(
                    f"{path.name}: symbolic link detected during deletion"
                )
                continue

            if path.exists():
                path.unlink()
                deleted_count += 1

        except OSError as exc:
            errors.append(f"{path.name}: {exc}")

    return deleted_count, errors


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


def _execute_expired_job_cleanup_unlocked(
    job_id: str,
    db_path: str,
    project_root: str,
) -> dict:
    """
    Execute cleanup for one expired job.

    Intended for controlled testing before scheduling.
    """

    now_iso = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(db_path) as conn:
        token = reserve_job_for_cleanup(
            conn,
            job_id,
            now_iso,
        )

        if token is None:
            return {
                "job_id": job_id,
                "status": "not_eligible",
            }

        conn.commit()

        if not verify_cleanup_token(conn, job_id, token):
            return {
                "job_id": job_id,
                "status": "reservation_lost",
            }

        files = get_job_files(
            job_id=job_id,
            project_root=project_root,
        )

        deleted_count, errors = _delete_job_files(files)

        if errors:
            return {
                "job_id": job_id,
                "status": "cleanup_failed",
                "deleted_count": deleted_count,
                "errors": errors,
            }

        if not complete_job_cleanup(conn, job_id, token):
            return {
                "job_id": job_id,
                "status": "completion_failed",
            }

        conn.commit()

        return {
            "job_id": job_id,
            "status": "expired",
            "deleted_count": deleted_count,
        }


from contextlib import contextmanager


@contextmanager
def cleanup_worker_lock(project_root: str):
    """
    Prevent overlapping cleanup workers using a file lock.

    Raises Timeout if another worker holds the lock.
    """

    lock_path = (
        Path(project_root) / ".glynn-cleaner-cleanup.lock"
    )

    lock = FileLock(str(lock_path), timeout=0)

    with lock:
        yield


def execute_locked_expired_job_cleanup(
    job_id: str,
    db_path: str,
    project_root: str,
) -> dict:
    """
    Execute cleanup while holding the process-level lock.

    Prevent overlapping cleanup operations.
    """

    try:
        with cleanup_worker_lock(project_root):
            return _execute_expired_job_cleanup_unlocked(
                job_id=job_id,
                db_path=db_path,
                project_root=project_root,
            )

    except Timeout:
        return {
            "job_id": job_id,
            "status": "worker_busy",
        }

def recover_stale_cleanup_job(
    job_id: str,
    db_path: str,
    project_root: str,
    stale_minutes: int = 15,
) -> dict:
    """
    Manually recover a stale cleanup reservation.

    Must only be used when the previous worker
    has been confirmed stopped.
    """

    try:
        with cleanup_worker_lock(project_root):

            now_iso = datetime.now(timezone.utc).isoformat()

            with sqlite3.connect(db_path) as conn:

                token = reclaim_stale_cleanup_job(
                    conn,
                    job_id,
                    now_iso,
                    stale_minutes=stale_minutes,
                )

                if token is None:
                    return {
                        "job_id": job_id,
                        "status": "not_stale",
                    }

                conn.commit()

                if not verify_cleanup_token(
                    conn,
                    job_id,
                    token,
                ):
                    return {
                        "job_id": job_id,
                        "status": "reservation_lost",
                    }

                files = get_job_files(
                    job_id=job_id,
                    project_root=project_root,
                )

                deleted_count, errors = _delete_job_files(files)

                if errors:
                    return {
                        "job_id": job_id,
                        "status": "recovery_failed",
                        "deleted_count": deleted_count,
                        "errors": errors,
                    }

                if not complete_job_cleanup(conn, job_id, token):
                    return {
                        "job_id": job_id,
                        "status": "completion_failed",
                    }

                conn.commit()

                return {
                    "job_id": job_id,
                    "status": "expired",
                    "deleted_count": deleted_count,
                    "recovered": True,
                }

    except Timeout:
        return {
            "job_id": job_id,
            "status": "worker_busy",
        }
