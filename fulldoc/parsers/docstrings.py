"""Docstrings parsing."""

from __future__ import annotations

import ast
import re
from abc import ABC
from dataclasses import InitVar, dataclass
from inspect import cleandoc
from textwrap import dedent
from typing import TYPE_CHECKING, ClassVar, Literal, final

from ..config import DocstringTypes as Style
from ..config import ErrorCodes
from .basic import BasicParser

if TYPE_CHECKING:
    from .basic import EntityParser


@dataclass
class _Patterns:
    """Docstring parsing patterns.

    Attributes:
        returns: Pattern for return value description.
        arg: Pattern for argument value description.
        raises: Pattern for raised exception description.
        any_sign: Pattern for any sign of current docstring type.
    """

    returns: re.Pattern[str]
    arg: re.Pattern[str]
    raises: re.Pattern[str]
    any_sign: re.Pattern[str]
    # additional
    yields_extra: InitVar[re.Pattern[str] | None] = None
    attr_extra: InitVar[re.Pattern[str] | None] = None
    attrs_section_extra: InitVar[re.Pattern[str] | None] = None
    raise_section_extra: InitVar[re.Pattern[str] | None] = None
    args_section_extra: InitVar[re.Pattern[str] | None] = None

    def __post_init__(
        self,
        yields_extra: re.Pattern[str] | None,
        attr_extra: re.Pattern[str] | None,
        attrs_section_extra: re.Pattern[str] | None,
        raise_section_extra: re.Pattern[str] | None,
        args_section_extra: re.Pattern[str] | None,
    ) -> None:
        """Initialize optional patterns.

        Args:
            yields_extra: extra pattern for yielded value description (defaults to return pattern).
            attr_extra: extra pattern for attribute value description (defaults to arg pattern).
            attrs_section_extra: extra pattern for attributes section (defaults to the first line).
            raise_section_extra: extra pattern for raise section (defaults to the first line).
            args_section_extra: extra pattern for arguments section (defaults to the first line).
        """
        self.yields = yields_extra or self.returns
        self.attr = attr_extra or self.arg
        self.attrs_section = attrs_section_extra or re.compile(r"(?P<section>.*)")
        self.raise_section = raise_section_extra or re.compile(r"(?P<section>.*)")
        self.args_section = args_section_extra or re.compile(r"(?P<section>.*)")


@dataclass
class DocstringParser(BasicParser[ast.Expr, BasicParser | None], ABC):
    """Parser for any docstring style.

    Attributes:
        value: docstring string value.
    """

    value: str

    _patterns: ClassVar[_Patterns]

    @classmethod
    def from_entity(cls, entity: EntityParser, style: Style | None = None) -> DocstringParser | None:
        """Parse a leading string literal using a requested or detected style.

        Args:
            entity: Entity to inspect.
            style: Explicit parser selection, or None for automatic detection.

        Returns:
            The first matching parser, defaulting to Google, or None without a docstring.
        """
        if not entity.nodes:
            return None
        node = entity.nodes[0]
        if (
            not isinstance(node, ast.Expr)
            or not isinstance(node.value, ast.Constant)
            or not isinstance(node.value.value, str)
        ):
            return None
        value = node.value.value
        parsers: dict[Style, type[DocstringParser]] = {
            Style.GOOGLE: GoogleDocstringParser,
            Style.RE_STRUCTURED_TEXT: ReSTDocstringParser,
            Style.NUMPY: NumPyDocstringParser,
        }
        if style is None:
            cleaned = cleandoc(value)
            style = next(
                (key for key, parser in parsers.items() if parser._patterns.any_sign.search(cleaned)), Style.GOOGLE
            )
        return parsers[style](node, entity, value)

    def __post_init__(self) -> None:
        """Split off the first paragraph and extract structured fields from the remaining text."""
        self._raw_value = self.get_source_segment(self.data)
        self.source = cleandoc(self.value)
        self._title, _, self._description = self.source.partition("\n\n")
        if self._patterns.any_sign.match(self.source):
            self._title, self._description = "", self.source
        # parse return value
        return_value_match = re.search(self._patterns.returns, self._description)
        if return_value_match:
            self._return_value: DocstringItem | None = DocstringItem(
                return_value_match.group("type"),
                return_value_match.group("description"),
            )
            self._description = self._description.replace(return_value_match.group(), "")
        else:
            self._return_value = None
        # parse yield value
        if self.has_separate_yield_statement:
            yield_value_match = re.search(self._patterns.yields, self._description)
            if yield_value_match:
                self._yield_value: DocstringItem | None = DocstringItem(
                    yield_value_match.group("type"),
                    yield_value_match.group("description"),
                )
                self._description = self._description.replace(yield_value_match.group(), "")
            else:
                self._yield_value = None
        else:
            self._yield_value = self.return_value
        # parse arguments
        arguments_block_match = re.search(self._patterns.args_section, self._description)
        self._args_data: dict[str, DocstringItem] = {}
        if arguments_block_match:
            for arg_match in re.finditer(self._patterns.arg, dedent(arguments_block_match.group("section"))):
                self._args_data[arg_match.group("name")] = DocstringItem(
                    arg_match.group("type"),
                    arg_match.group("description"),
                )
                self._description = self._description.replace(arg_match.group(), "")
        # parse attributes
        attributes_block_match = re.search(self._patterns.attrs_section, self._description)
        self._attrs_data: dict[str, DocstringItem] = {}
        if attributes_block_match:
            for attr_match in re.finditer(self._patterns.attr, dedent(attributes_block_match.group("section"))):
                self._attrs_data[attr_match.group("name")] = DocstringItem(
                    attr_match.group("type"),
                    attr_match.group("description"),
                )
                self._description = self._description.replace(attr_match.group(), "")
        # parse raise block
        raise_section_match = re.search(self._patterns.raise_section, self._description)
        self._raise_data: list[DocstringItem] = []
        if raise_section_match:
            for raise_match in re.finditer(self._patterns.raises, dedent(raise_section_match.group("section"))):
                self._raise_data.append(
                    DocstringItem(
                        raise_match.group("type"),
                        raise_match.group("description"),
                    ),
                )
                self._description = self._description.replace(raise_match.group(), "")

    @property
    def has_separate_yield_statement(self) -> bool:
        """Check if docstring has separate yield statement.

        Returns:
            True if regular expressions for yields and return statements are different.
        """
        return self._patterns.returns != self._patterns.yields

    @property
    def title(self) -> str:
        """Docstring title.

        Returns:
            The first paragraph up to the first blank line.
        """
        return self._title

    @property
    def description(self) -> str:
        """Docstring description.

        Returns:
            Text remaining after field extraction, which can include section headings.
        """
        return self._description

    @property
    def return_value(self) -> DocstringItem | None:
        """Documented return value.

        Returns:
            The parsed return entry, or None if absent.
        """
        return self._return_value

    @property
    def yield_value(self) -> DocstringItem | None:
        """Documented yield value.

        Returns:
            The yield entry or None. Styles without a separate yield pattern reuse the return entry.
        """
        return self._yield_value

    @property
    def args_data(self) -> dict[str, DocstringItem]:
        """Data from docstring about function arguments.

        Returns:
            A mapping from parameter names to parsed entries.
        """
        return self._args_data

    @property
    def attrs_data(self) -> dict[str, DocstringItem]:
        """Data from docstring about attributes.

        Returns:
            A mapping from attribute names to parsed entries.
        """
        return self._attrs_data

    @property
    def raise_data(self) -> list[DocstringItem]:
        """Data from docstring about raised exceptions.

        Returns:
            Exception entries in match order.
        """
        return self._raise_data

    def validate(self) -> None:
        """Report empty text or a closing delimiter other than triple double quotes."""
        if not self._raw_value.endswith('"""'):
            self.save_error(ErrorCodes.TRIPLE_SINGLE_QUOTES)
        if not self.source.strip():
            self.save_error(ErrorCodes.EMPTY_DOCSTRING)
        # TODO: D206-D210, D214-D215, D300-D301, D400-D405, D415, D418, D419, D420

    # abstract methods overload

    @property
    def start_line_number(self) -> int:
        """Start code row number.

        Returns:
            Number of start row for current element.
        """
        return self.data.lineno


@final
class GoogleDocstringParser(DocstringParser):
    """Parser for Google-style sections."""

    _patterns = _Patterns(
        returns=re.compile(
            r"Returns:\n\s+(?:(?P<type>\w+): )?(?P<description>[\s\S]*?)(?=\n\S|\Z)",
            re.MULTILINE,
        ),
        arg=re.compile(
            r"(?P<name>\**\w+?)(?: *\((?P<type>.+?)?\))?(?:[ ]*:[ ]*)(?P<description>[\s\S]*?)(?=\n\S|\Z)",
            re.DOTALL | re.MULTILINE,
        ),
        raises=re.compile(
            r"^(?P<type>[\w.]+)(?:[ ]*:[ ]*)(?P<description>[\s\S]*?)(?=\n\S|\Z)",
            re.DOTALL | re.MULTILINE,
        ),
        any_sign=re.compile(r"^(Attributes|Raises|Args|Returns|Yields):\n", re.MULTILINE),
        # additional
        yields_extra=re.compile(
            r"Yields:\n\s+(?:(?P<type>\w+): )?(?P<description>[\s\S]*?)(?=\n\S|\Z)",
            re.MULTILINE,
        ),
        attrs_section_extra=re.compile(r"Attributes:\n(?P<section>[\s\S]*?)(?=\n\S|\Z)", re.MULTILINE),
        raise_section_extra=re.compile(
            r"Raises:\n(?P<section>[\s\S]*?)(?=\n\S|\Z)",
            re.MULTILINE,
        ),
        args_section_extra=re.compile(r"Args:\n(?P<section>[\s\S]*?)(?=\n\S|$)"),
    )


@final
class ReSTDocstringParser(DocstringParser):
    """Parser for a subset of reStructuredText fields.

    Recognize parameter, instance variable, return and exception fields.
    """

    _patterns = _Patterns(
        returns=re.compile(
            r"(?<=:return: )(?P<description>[\S\s]*?)(?=\n:(?:rtype: (?P<type>[\S\s]*?)(?=\n:|$))?|$)",
        ),
        arg=re.compile(
            r"^:param (?P<name>\w+)\s*:[ \t]*(?P<description>[\s\S]*?)"
            r"(?=\n:(?:type \1: (?P<type>[^\n]+))?|\Z)",
            re.MULTILINE,
        ),
        raises=re.compile(r"^:raises? (?P<type>[\w.]+) *: *(?P<description>[\s\S]*?)(?=\n:|\Z)", re.MULTILINE),
        any_sign=re.compile(r"^:(raises?|param|return|rtype|type|ivar)\b", re.MULTILINE),
        attr_extra=re.compile(r"^:ivar (?:(?P<type>\w+) )?(?P<name>\w+): *(?P<description>[^\n]*)", re.MULTILINE),
        args_section_extra=re.compile(r"(?P<section>.*)", re.DOTALL),
        attrs_section_extra=re.compile(r"(?P<section>.*)", re.DOTALL),
        raise_section_extra=re.compile(r"(?P<section>.*)", re.DOTALL),
    )


def _numpy_section(name: str) -> re.Pattern[str]:
    """Match an underlined NumPy section up to the next heading.

    Args:
        name: Section label.

    Returns:
        Pattern capturing the section body.
    """
    return re.compile(rf"^{name}\n-+\n(?P<section>.*?)(?=\n\S[^\n]*\n-+(?:\n|\Z)|\Z)", re.MULTILINE | re.DOTALL)


@final
class NumPyDocstringParser(DocstringParser):
    """Parse NumPy sections with underlined headings and indented descriptions."""

    _patterns = _Patterns(
        returns=re.compile(
            r"^Returns\n-+\n(?P<type>[^\n]+)\n(?P<description>[ \t]+[^\n]*(?:\n[ \t]+[^\n]*)*)", re.MULTILINE
        ),
        yields_extra=re.compile(
            r"^Yields\n-+\n(?P<type>[^\n]+)\n(?P<description>[ \t]+[^\n]*(?:\n[ \t]+[^\n]*)*)", re.MULTILINE
        ),
        arg=re.compile(
            r"^(?P<name>\w+) *: *(?P<type>[^\n]+)\n(?P<description>[ \t]+[^\n]*(?:\n[ \t]+[^\n]*)*)", re.MULTILINE
        ),
        raises=re.compile(r"^(?P<type>[\w.]+)\n(?P<description>[ \t]+[^\n]*(?:\n[ \t]+[^\n]*)*)", re.MULTILINE),
        any_sign=re.compile(r"^(Parameters|Attributes|Raises|Returns|Yields)\n-+$", re.MULTILINE),
        args_section_extra=_numpy_section("Parameters"),
        attrs_section_extra=_numpy_section("Attributes"),
        raise_section_extra=_numpy_section("Raises"),
    )


DocstringTypes = Literal["google", "rest", "numpy"]


@dataclass
class DocstringItem:
    """Python docstring item data.

    Attributes:
        type: Type or exception name captured by the pattern, or None if omitted.
        description: docstring item text description.
    """

    type: str | None
    description: str
