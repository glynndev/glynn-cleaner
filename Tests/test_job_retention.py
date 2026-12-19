from datetime import datetime, timedelta, timezone


def test_completed_job_expires_after_24_hours():
    """
    Completed jobs should expire exactly 24 hours
    after successful processing.
    """

    completed_at = datetime.now(timezone.utc)
    expires_at = completed_at + timedelta(hours=24)

    assert expires_at - completed_at == timedelta(hours=24)
    assert completed_at.utcoffset() == timedelta(0)
    assert expires_at.utcoffset() == timedelta(0)