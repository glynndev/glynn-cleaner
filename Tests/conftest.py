import pytest

import glynn_cleaner.helpers.email_utils as email_utils


@pytest.fixture(autouse=True)
def mock_disposable_domains(monkeypatch, request):
    """
    Prevent ordinary cleaning tests from downloading
    the disposable-email blacklist.

    Dedicated loader and integration tests retain
    their own mocking behaviour.
    """

    excluded_files = {
        "test_email_disposable_loader.py",
        "test_email_utils_integration.py",
    }

    if request.node.path.name in excluded_files:
        yield
        return

    test_domains = {
        "mailinator.com",
        "10minutemail.com",
        "temp-mail.org",
    }

    monkeypatch.setattr(
        email_utils,
        "load_disposable_domains",
        lambda: test_domains,
    )

    yield