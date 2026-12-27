"""Classes parsing."""

import ast
import re
from abc import ABC
from typing import final

from fulldoc.utils import Validation

from ..config import ErrorCodes, Regexes
from ..exceptions import WrongValueError
from .basic import EntityNameParser
from .docstrings import DocstringParser


class ClassParserBasic(EntityNameParser[ast.ClassDef], ABC):
    """Parser for any class."""

    _naming_convention_code = ErrorCodes.INVALID_CLASS_NAME

    def validate_docstring(self, docstring: DocstringParser | None) -> None:
        """Compare documented attributes with names declared in the class body.

        Missing entries are allowed for constants, non-public names, direct
        TypedDict fields and annotations of the form InitVar[T].

        Args:
            docstring: Parsed class docstring, or None if absent.
        """
        super().validate_docstring(docstring)
        if not docstring:
            return
        attrs_data = docstring.attrs_data.copy()
        for attribute in self.attributes:
            if (
                not attrs_data.pop(attribute.name, None)
                and not self.is_typeddict  # allow missing attributes definitions in typeddict
                and not Validation.check_upper_snake_case(attribute.name)  # allow missing constants
                and not attribute.name.startswith("_")  # do not require private attributes
                and not (
                    isinstance(attribute.annotation, ast.Subscript)
                    and isinstance(attribute.annotation.value, ast.Name)
                    and attribute.annotation.value.id == "InitVar"  # allow missing InitVars
                )
            ):
                self.save_error(
                    ErrorCodes.UNDOCUMENTED_ATTRIBUTE, params={"definition": self.name, "name": attribute.name}
                )
        for left_attr_name in attrs_data:
            self.save_error(ErrorCodes.DOCSTRING_EXTRANEOUS_ATTRIBUTE, params={"id": left_attr_name})

    def _parse_function(self, node: ast.AST) -> None:
        """Register a method by visibility and detect a bare @staticmethod decorator.

        Args:
            node: parsed ast node.

        Raises:
            WrongValueError: if received node is not ast.FunctionDef or ast.AsyncFunctionDef.
        """
        from .functions import (
            MethodParser,
            PrivateMethodParser,
            ProtectedMethodParser,
        )

        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            raise WrongValueError("Received other node than ast.FunctionDef or ast.AsyncFunctionDef")
        is_static = False
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name) and decorator.id == "staticmethod":
                is_static = True
                break
        if node.name.startswith("__"):
            self._entities.append(PrivateMethodParser(node, self, is_static=is_static))
            return
        if node.name.startswith("_"):
            self._entities.append(ProtectedMethodParser(node, self, is_static=is_static))
            return
        self._entities.append(MethodParser(node, self, is_static=is_static))

    def _parse_class(self, node: ast.AST) -> None:
        """Register a nested class parser based on leading underscores.

        Args:
            node: single node.

        Raises:
            WrongValueError: if received wrong ast node.
        """
        if not isinstance(node, ast.ClassDef):
            raise WrongValueError("Wrong ast node received")
        if node.name.startswith("__"):
            self._entities.append(PrivateNestedClassParser(node, self))
            return
        if node.name.startswith("_"):
            self._entities.append(ProtectedNestedClassParser(node, self))
            return
        self._entities.append(NestedClassParser(node, self))

    @property
    def is_typeddict(self) -> bool:
        """Check for a direct TypedDict base.

        Returns:
            True if a base is named TypedDict or ends in .TypedDict.
        """
        for base in self.data.bases:
            if isinstance(base, ast.Name) and base.id == "TypedDict":
                return True
            if isinstance(base, ast.Attribute) and base.attr == "TypedDict":
                return True
        return False


@final
class ClassParser(ClassParserBasic):
    """Parser for public class."""

    _missing_docstring_code = ErrorCodes.UNDOCUMENTED_PUBLIC_CLASS
    _naming_convention_regex = re.compile(f"^{Regexes.UPPER_CAMEL_CASE}$")


@final
class ProtectedClassParser(ClassParserBasic):
    """Parser for protected class."""

    _missing_docstring_code = ErrorCodes.UNDOCUMENTED_PROTECTED_CLASS
    _naming_convention_regex = re.compile(f"^_{Regexes.UPPER_CAMEL_CASE}")


@final
class NestedClassParser(ClassParserBasic):
    """Parser for a public nested class."""

    _missing_docstring_code = ErrorCodes.UNDOCUMENTED_PUBLIC_NESTED_CLASS
    _naming_convention_regex = re.compile(f"^{Regexes.UPPER_CAMEL_CASE}$")


@final
class PrivateNestedClassParser(ClassParserBasic):
    """Parser for a private nested class."""

    _missing_docstring_code = ErrorCodes.UNDOCUMENTED_PRIVATE_NESTED_CLASS
    _naming_convention_regex = re.compile(f"^__{Regexes.UPPER_CAMEL_CASE}")


@final
class ProtectedNestedClassParser(ClassParserBasic):
    """Parser for a protected nested class."""

    _missing_docstring_code = ErrorCodes.UNDOCUMENTED_PROTECTED_NESTED_CLASS
    _naming_convention_regex = re.compile(f"^_{Regexes.UPPER_CAMEL_CASE}")
