"""Check docstrings for current project."""

import argparse
import importlib
import sys
from pathlib import Path
from typing import get_args

from .config import DocstringTypes as Style
from .logger import get_logger
from .parsers.docstrings import DocstringTypes
from .project import ProjectParser


def fulldoc() -> None:
    """Run the checker from the Git repository root.

    Check the full Git project by default. With --entry, check only the
    selected file and its local dependencies. Google is the default style.
    Help, invalid arguments and validation errors exit with status 0, 2 and 1 respectively.
    """
    if "fulldoc" in sys.modules:
        del sys.modules["fulldoc"]
    sys.path.insert(0, str(Path.cwd()))
    importlib.import_module("fulldoc")

    logger = get_logger()
    logger.debug("Read command")
    arguments_parser = argparse.ArgumentParser(prog="fulldoc")
    arguments_parser.add_argument(
        "-e",
        "--entry",
        type=Path,
        help="Check only this file and its local imports (default: entire Git project)",
    )
    arguments_parser.add_argument(
        "-d",
        "--docstring",
        help="Docstring type",
        choices=get_args(DocstringTypes),
        default="google",
    )
    args = arguments_parser.parse_args()
    styles = {"google": Style.GOOGLE, "rest": Style.RE_STRUCTURED_TEXT, "numpy": Style.NUMPY}
    entry = args.entry
    if entry is not None and not entry.is_file():
        arguments_parser.error(f"Entry file {entry} not found.")
    parser = ProjectParser(docstrings_type=styles[args.docstring], entry_file=entry)
    parser.check()
