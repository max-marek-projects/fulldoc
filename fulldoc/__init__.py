"""Public API and command-line entry point for checking Python docstrings."""

from .project import ProjectParser
from .script import fulldoc

__all__ = ("ProjectParser", "fulldoc")
