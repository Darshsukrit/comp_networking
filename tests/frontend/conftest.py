"""Pytest configuration for headless PyQt6 frontend tests."""

from __future__ import annotations

import os
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from frontend.app import create_app


@pytest.fixture(scope="session")
def qapp():
    app = create_app([])
    yield app
