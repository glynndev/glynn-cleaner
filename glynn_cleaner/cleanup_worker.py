"""
Command-line worker for expired job cleanup.

Initial implementation supports dry-run only.
"""

import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

from glynn_cleaner.helpers.file_cleanup import cleanup_expired_jobs


def log_cleanup_dry_run(
    project_root: str,
    job_count: int,
    file_count: int,
) -> None:
    """
    Append a summary of a dry-run cleanup check.

    No customer file contents or job identifiers are logged.
    """

    log_path = Path(project_root) / "cleanup_dry_run.log"

    timestamp = datetime.now(timezone.utc).isoformat()

    logger = logging.getLogger("glynn_cleaner.cleanup")

    logger.setLevel(logging.INFO)
    logger.propagate = False

    handler = logging.FileHandler(
        log_path,
        encoding="utf-8",
    )

    handler.setFormatter(
        logging.Formatter("%(message)s")
    )

    logger.addHandler(handler)

    try:
        logger.info(
            "%s | dry_run=True | expired_jobs=%d | files=%d",
            timestamp,
            job_count,
            file_count,
        )
    finally:
        logger.removeHandler(handler)
        handler.close()



def cleanup_worker_cli():
    """
    Run the cleanup worker in safe dry-run mode.
    """

    parser = argparse.ArgumentParser(
        description="Glynn Cleaner expired-job cleanup worker."
    )

    parser.add_argument(
        "--db-path",
        default="glynn_cleaner.db",
        help="Path to the SQLite database.",
    )

    parser.add_argument(
        "--project-root",
        default=".",
        help="Project directory containing input/output files.",
    )

    args = parser.parse_args()

    results = cleanup_expired_jobs(
        db_path=args.db_path,
        project_root=args.project_root,
        dry_run=True,
    )

    total_files = sum(
        result["file_count"]
        for result in results
    )

    log_cleanup_dry_run(
        project_root=args.project_root,
        job_count=len(results),
        file_count=total_files,
    )

    print(f"Dry run: {len(results)} expired jobs found.")

    for result in results:
        print(
            f"Job: {result['job_id']} | "
            f"Files: {result['file_count']}"
        )


if __name__ == "__main__":
    cleanup_worker_cli()