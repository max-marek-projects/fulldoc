"""Exceptions used in current project."""


class FullDocError(Exception):
    """Base exception for fulldoc errors."""

    pass


class DocstringNotFoundError(FullDocError):
    """Exception raised when docstring is not found."""

    pass


class LogicError(FullDocError):
    """A parser invariant was violated."""

    pass


class ModuleNotFoundError(FullDocError):
    """Exception raised when module is not found."""

    pass


class WrongValueError(FullDocError):
    """A parser received an unexpected value or node type."""

    pass


class MutuallyExclusiveArgumentsError(FullDocError):
    """Exception raised when mutually exclusive arguments received."""

    pass
