"""Exercise Google, reStructuredText and NumPy style selection."""

from pathlib import Path
from textwrap import dedent

import pytest

from fulldoc import common
from fulldoc.config import DocstringTypes, ErrorCodes
from fulldoc.parsers import NumPyDocstringParser, ReSTDocstringParser
from fulldoc.parsers.modules import ModuleParser


@pytest.mark.parametrize(
    ("style", "parser_type", "fields"),
    [
        (
            DocstringTypes.RE_STRUCTURED_TEXT,
            ReSTDocstringParser,
            """
    :param first: First value.
    :param second: Second value.
    :raises ValueError: Invalid value.
    :return: Total.
    :rtype: int
    """,
        ),
        (
            DocstringTypes.NUMPY,
            NumPyDocstringParser,
            """
    Parameters
    ----------
    first : int
        First value.
    second : int
        Second value.

    Raises
    ------
    ValueError
        Invalid value.

    Returns
    -------
    int
        Total.
    """,
        ),
    ],
)
def test_fields(
    style: DocstringTypes, parser_type: type[ReSTDocstringParser] | type[NumPyDocstringParser], fields: str
) -> None:
    """Detect structured fields after a summary and respect explicit overrides.

    Args:
        style: Selected format.
        parser_type: Expected automatic parser.
        fields: Parameter, exception and return descriptions.
    """
    path = Path("example.py")
    documentation = '"""Summary.\n\n' + dedent(fields).strip() + '\n"""'
    path.write_text(
        documentation
        + "\ndef total(first, second):\n    "
        + documentation
        + "\n    if first < 0: raise ValueError()\n    return first + second"
    )
    module = ModuleParser(path)
    module.parse()
    assert isinstance(module.docstring, parser_type)
    module.check(style)
    assert not common.errors
    module.check(DocstringTypes.GOOGLE)
    assert [error.code for error in common.errors] == [
        ErrorCodes.UNDOCUMENTED_PARAM,
        ErrorCodes.UNDOCUMENTED_PARAM,
        ErrorCodes.DOCSTRING_MISSING_RETURNS,
        ErrorCodes.DOCSTRING_MISSING_EXCEPTION,
    ]


def test_numpy_attributes_and_yields() -> None:
    """Recognize class attributes and yielded values independently."""
    path = Path("example.py")
    path.write_text(
        dedent('''
        """Example."""

        class Items:
            """Collection.

            Attributes
            ----------
            count : int
                Number of items.
            """
            count: int

            def values(self):
                """Iterate.

                Yields
                ------
                int
                    An item.
                """
                yield 1
    ''')
    )
    module = ModuleParser(path)
    module.parse()
    module.check(DocstringTypes.NUMPY)
    assert not common.errors


def test_rest_fields_without_summary() -> None:
    """Parse an initial instance field and reject a redundant return field."""
    path = Path("example.py")
    path.write_text(
        dedent('''
        """Example."""

        class Item:
            """:ivar name: Display name."""
            name: str

            def clear(self):
                """Reset.

                :return: Nothing.
                """
                self.name = ""
    ''')
    )
    module = ModuleParser(path)
    module.parse()
    module.check()
    assert [error.code for error in common.errors] == [ErrorCodes.DOCSTRING_EXTRANEOUS_RETURNS]
