"""Isolate parser state and source files between tests."""

from pathlib import Path

import pytest

from fulldoc import common
from fulldoc.utils import Singleton


@pytest.fixture(autouse=True)
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each test a clean working directory and fresh parser state.

    Args:
        tmp_path: Temporary source directory.
        monkeypatch: Restore global state after the test.
    """
    monkeypatch.chdir(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(common, "errors", [])
    monkeypatch.setattr(Singleton, "_instances", {})
