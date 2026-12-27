"""Check diagnostics produced from complete Python source files."""

from pathlib import Path
from textwrap import dedent

import pytest

from fulldoc import common
from fulldoc.config import ErrorCodes
from fulldoc.parsers.modules import ModuleParser


def check(source: str) -> list[ErrorCodes]:
    """Parse and validate a source snippet.

    Args:
        source: Module body following a valid module docstring.

    Returns:
        Diagnostic definitions in reporting order.
    """
    path = Path("example.py")
    path.write_text('"""Example."""\n' + dedent(source))
    module = ModuleParser(path)
    module.parse()
    module.check()
    return [error.code for error in common.errors]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("def work(): pass", "D103"),
        ("def work(): 'text'", "D300"),
        ('def work(): """  """', "D419"),
        ('def work(x): """Work."""', "D417"),
        ('def work(): """Work.\n\nArgs:\n    x: Extra.\n"""', "DOC102"),
        ('def work(): """Work."""; return False', "DOC201"),
        ('def work(): """Work.\n\nReturns:\n    Result.\n"""; return None', "DOC202"),
        ('def work(): """Work."""; yield from ()', "DOC402"),
        ('def work(): """Work.\n\nYields:\n    Result.\n"""', "DOC403"),
        ('def work(): """Work."""; raise ValueError()', "DOC501"),
        ('def work(): """Work."""; raise errors.CustomError', "DOC501"),
        ('def work(): """Work.\n\nRaises:\n    ValueError: Invalid.\n"""', "DOC502"),
        ('def Bad(): """Work."""', "N802"),
        ('def __unknown__(): """Work."""', "N807"),
        ('class bad: """Example."""', "N801"),
    ],
)
def test_rule(source: str, expected: str) -> None:
    """Check that each isolated violation produces exactly one code.

    Args:
        source: Definition with one violation.
        expected: Public diagnostic identifier.
    """
    assert [code.code for code in check(source)] == [expected]


def test_parameter_kinds() -> None:
    """Check positional, keyword-only and optional variadic parameters."""
    assert (
        check('''
        async def work(first, /, second=1, *args, last, **kwargs):
            """Compute a value.

            Args:
                first: First value.
                second: Second value.
                last: Last value.

            Returns:
                Computed value.
            """
            return first + second + last
    ''')
        == []
    )


def test_nested_scopes() -> None:
    """Keep inner returns and outer yields in their respective scopes."""
    assert check('''
        def _stream():
            """Produce items.

            Yields:
                One item.
            """
            def item():
                """Create an item."""
                return 1
            yield item()
    ''') == [ErrorCodes.DOCSTRING_MISSING_RETURNS]


def test_exception_forms() -> None:
    """Skip bare raises and exception variables when inferring class names."""
    assert (
        check('''
        def run():
            """Run."""
            if failed:
                raise
            raise error
    ''')
        == []
    )


def test_class_fields() -> None:
    """Report only missing public fields and stale documented names."""
    assert check('''
        class Record:
            """Record.

            Attributes:
                value: Current value.
                stale: Former field.
            """
            value: int
            extra = 1
            DEFAULT_VALUE = 2
            _hidden = 3
            transient: InitVar[int]
            def __init__(self):
                """Initialize."""
                self.instance = 4

        class Mapping(typing.TypedDict):
            """Mapping."""
            x: int

        class More(TypedDict):
            """Another mapping."""
            y: int
    ''') == [ErrorCodes.UNDOCUMENTED_ATTRIBUTE, ErrorCodes.DOCSTRING_EXTRANEOUS_ATTRIBUTE]
    assert [e.params for e in common.errors] == [{"definition": "Record", "name": "extra"}, {"id": "stale"}]


def test_visibility() -> None:
    """Select diagnostic definitions by scope and leading underscores."""
    assert check("""
        class _Container:
            class Public: pass
            class _Internal: pass
            class __Private: pass
            def method(self): pass
            def _internal(self): pass
            def __private(self): pass
        def _helper(): pass
    """) == [
        ErrorCodes.UNDOCUMENTED_PROTECTED_CLASS,
        ErrorCodes.UNDOCUMENTED_PUBLIC_NESTED_CLASS,
        ErrorCodes.UNDOCUMENTED_PROTECTED_NESTED_CLASS,
        ErrorCodes.UNDOCUMENTED_PRIVATE_NESTED_CLASS,
        ErrorCodes.UNDOCUMENTED_PUBLIC_METHOD,
        ErrorCodes.UNDOCUMENTED_PROTECTED_METHOD,
        ErrorCodes.UNDOCUMENTED_PRIVATE_METHOD,
        ErrorCodes.UNDOCUMENTED_PROTECTED_FUNCTION,
    ]


def test_method_receivers() -> None:
    """Require the first parameter only for static methods."""
    assert check('''
        class Service:
            """Service."""
            @classmethod
            def create(cls):
                """Create."""
            @staticmethod
            def run(value):
                """Run."""
    ''') == [ErrorCodes.UNDOCUMENTED_PARAM]
    assert common.errors[0].params["name"] == "value"


def test_exception_names() -> None:
    """Compare distinct raised classes against documented exception names."""
    assert check('''
        def run():
            """Run.

            Raises:
                ValueError: Invalid value.
                TypeError: Unexpected type.
                LookupError: Missing key.
            """
            if missing:
                raise errors.LookupError()
            if invalid:
                raise ValueError()
            if failed:
                raise RuntimeError()
            raise RuntimeError()
    ''') == [ErrorCodes.DOCSTRING_MISSING_EXCEPTION, ErrorCodes.DOCSTRING_EXTRANEOUS_EXCEPTION]
    assert [error.params for error in common.errors] == [{"id": "RuntimeError"}, {"id": "TypeError"}]
