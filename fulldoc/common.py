"""Diagnostics shared by all parsers for the lifetime of the process."""

from .utils import ErrorData

errors: list[ErrorData] = []
