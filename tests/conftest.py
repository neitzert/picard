"""Shared pytest configuration."""

# pytest-asyncio: auto mode so @pytest.mark.asyncio is applied to all
# async test functions without decorating each one individually.
# (The decorator in the test files is harmless but explicit.)
import os

import pytest

# Accept PICARD TOS for all test runs so CLI tests don't hit the TOS gate.
os.environ.setdefault("PICARD_ACCEPT_TERMS", "1")


def pytest_collection_modifyitems(config, items):
    """Ensure async tests run with asyncio."""
    for item in items:
        if item.get_closest_marker("asyncio") is None and "async" in str(
            item.obj.__class__.__dict__.get(item.originalname, "")
        ):
            item.add_marker(pytest.mark.asyncio)


@pytest.fixture(autouse=True)
def _isolated_system_keyring():
    """Never touch the developer's real system keyring from a test.

    Every test sees an empty in-memory backend. Tests that need to store something get this same
    object through the fixture's value.
    """
    try:
        import keyring
        import keyring.backend
        import keyring.errors
    except ImportError:
        yield None
        return

    class MemoryKeyring(keyring.backend.KeyringBackend):
        priority = 1

        def __init__(self):
            super().__init__()
            self.items: dict[tuple[str, str], str] = {}

        def get_password(self, service, username):
            return self.items.get((service, username))

        def set_password(self, service, username, password):
            self.items[(service, username)] = password

        def delete_password(self, service, username):
            if (service, username) not in self.items:
                raise keyring.errors.PasswordDeleteError("not found")
            del self.items[(service, username)]

    previous = keyring.get_keyring()
    backend = MemoryKeyring()
    keyring.set_keyring(backend)
    try:
        yield backend
    finally:
        keyring.set_keyring(previous)
