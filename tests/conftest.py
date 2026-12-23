"""Shared test setup."""

import pytest


@pytest.fixture(scope="session")
def mock_bluetooth_adapters():
    """Bluetooth is not used; the stock mock breaks with newer habluetooth."""
