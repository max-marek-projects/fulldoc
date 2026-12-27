"""Utilities for parser caching, diagnostics, naming checks and terminal output."""

from __future__ import annotations

import importlib.metadata
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Self

from .config import EMPTY_CODE, ArgumentTypes, ErrorCodes, ErrorLevels, TerminalColors, TerminalFonts

if TYPE_CHECKING:
    import ast


class Singleton:
    """Cache instances by concrete class and first positional argument."""

    _instances: ClassVar[dict[tuple[type, object], Singleton]] = {}

    def __new__(cls, *args: object, **kwargs: object) -> Self:
        """Reuse a cached instance or allocate one before initialization.

        Args:
            args: Positional arguments. The first must be a hashable cache key. Omitting it raises IndexError.
            kwargs: Keyword arguments ignored when selecting an instance.

        Returns:
            The instance associated with this class and key.

        Raises:
            TypeError: If the key is unhashable or the cached object has an unexpected type.
        """
        key = (cls, args[0])
        instance = cls._instances.get(key)
        if instance is None:
            instance = super().__new__(cls)
            cls._instances[key] = instance
        if not isinstance(instance, cls):
            raise TypeError("Invalid singleton instance")
        return instance


PACKAGES = importlib.metadata.packages_distributions()


@dataclass
class ErrorData:
    """Project validation error data.

    Attributes:
        path: path to file with captured error.
        line_number: line number in file with captured error.
        level: error level.
        code: object containing linting error code and message.
        params: Values for named placeholders in the diagnostic message.
    """

    path: Path
    line_number: int
    level: ErrorLevels
    code: ErrorCodes
    params: dict[str, object] = field(default_factory=lambda: {})

    def show(self) -> None:
        """Print current error information to console."""
        print(self)  # ruff: ignore[print]

    def __repr__(self) -> str:
        """Get error data string representation.

        Returns:
            Error data representation with terminal formatting.

        Raises:
            ValueError: if wrong error level is stored in object.
        """
        match self.level:
            case ErrorLevels.WARNING:
                error_color = TerminalColors.YELLOW
            case ErrorLevels.ERROR:
                error_color = TerminalColors.RED
            case _:
                raise ValueError(f"Wrong error level: {self.level}")
        return (
            f"{FormatTerminal.color(self.level.value, error_color):<16s}"
            f" - {FormatTerminal.color(self.code.code or EMPTY_CODE, TerminalColors.BLUE):<15s}"
            f" - {FormatTerminal.font(self.path.relative_to(Path.cwd()), TerminalFonts.BOLD)}:{self.line_number}"
            f" - {self.code.message.format(**self.params)}"
        )


@dataclass
class AttributeData:
    """Parsed attribute data.

    Attributes:
        name: Assignment target or parameter name.
        annotation: Annotation expression, type comment or None.
        value: Source of the assigned value or parameter default, or an empty string.
    """

    name: str
    annotation: ast.expr | str | None
    value: str


@dataclass
class ArgumentData(AttributeData):
    """Parsed argument data.

    Attributes:
        kind: Parameter category for ordinary, variadic positional or variadic keyword arguments.
    """

    kind: ArgumentTypes = ArgumentTypes.GENERAL


class Validation:
    """All validation functions."""

    @staticmethod
    def check_pascal_camel_case(value: str) -> bool:
        """Check if value is written in PascalCase (class name).

        Args:
            value: value to check case.

        Returns:
            True for ASCII letters starting with an uppercase letter and containing a lowercase letter.
        """
        return bool(re.search(r"^([A-Z][a-z]*)+$", value)) and not value.isupper()

    @staticmethod
    def check_upper_snake_case(value: str) -> bool:
        """Check whether the value is written in upper snake case (SOME_CONSTANT).

        Args:
            value: value to check case.

        Returns:
            True for groups of uppercase ASCII letters separated by single underscores.
        """
        return bool(re.search(r"^[A-Z]+(_[A-Z]+)*$", value))


class FormatTerminal:
    """Handler for command line text formatting."""

    END = "\033[0m"

    @classmethod
    def font(cls, value: object, style: TerminalFonts) -> str:
        """Apply selected font style in terminal.

        Args:
            value: object to print with selected font style in terminal.
            style: desired style.

        Returns:
            Object representation with selected font style in terminal.
        """
        return f"{style}{value}{cls.END}"

    @classmethod
    def color(cls, value: object, color: TerminalColors) -> str:
        """Wrap the value in an ANSI color sequence and a reset sequence.

        Args:
            value: object to print with desired color in terminal.
            color: desired color.

        Returns:
            Object representation with desired color in terminal.
        """
        return f"{color}{value}{cls.END}"
