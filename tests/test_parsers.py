"""Exercise AST dispatch and structured docstring access."""

import ast
from pathlib import Path

import pytest

from fulldoc import common
from fulldoc.config import ErrorCodes, ErrorLevels
from fulldoc.exceptions import LogicError, MutuallyExclusiveArgumentsError, WrongValueError
from fulldoc.parsers.classes import ClassParser
from fulldoc.parsers.docstrings import DocstringItem, GoogleDocstringParser, ReSTDocstringParser
from fulldoc.parsers.functions import FunctionParser
from fulldoc.parsers.imports import ImportRow
from fulldoc.parsers.modules import ModuleParser


def test_node_contracts() -> None:
    """Reject mismatched node types before updating parser state."""
    path = Path("example.py")
    path.write_text("class Example: pass\ndef run() -> int: pass")
    module = ModuleParser(path)
    cls, function = module.nodes
    assert isinstance(cls, ast.ClassDef)
    assert isinstance(function, ast.FunctionDef)
    class_parser = ClassParser(cls, module)
    function_parser = FunctionParser(function, module)
    assert isinstance(function_parser.return_value, ast.Name)
    assert function_parser.return_value.id == "int"
    assert repr(function_parser) == 'FunctionParser: "example.run"'
    for parser in (module, class_parser, function_parser):
        for handler in parser.node_parsers.values():
            with pytest.raises(WrongValueError):
                handler(ast.Pass())
    assert module.attributes == []


def test_google_fields() -> None:
    """Preserve the title, prose and typed fields of a Google docstring."""
    path = Path("example.py")
    path.write_text('"""Summary.\n\nDetails.\n\nArgs:\n    name (str): Display name.\n"""')
    parser = ModuleParser(path).docstring
    assert isinstance(parser, GoogleDocstringParser)
    assert parser.title == "Summary."
    assert parser.description.startswith("Details.")
    assert parser.args_data == {"name": DocstringItem("str", "Display name.")}


def test_rest_return() -> None:
    """Read the reStructuredText return description and optional type."""
    path = Path("example.py")
    path.write_text('"""Summary.\n\n:return: Count.\n:rtype: int\n"""')
    module = ModuleParser(path)
    node = module.nodes[0]
    assert isinstance(node, ast.Expr)
    value = ast.get_docstring(module.data)
    assert value is not None
    parser = ReSTDocstringParser(node, module, value)
    assert parser.return_value == DocstringItem("int", "Count.")
    assert parser.yield_value == parser.return_value
    assert not parser.has_separate_yield_statement


def test_missing_parent() -> None:
    """Reject a definition without a containing module."""
    node = ast.parse("def work(): pass").body[0]
    assert isinstance(node, ast.FunctionDef)
    with pytest.raises(LogicError):
        _ = FunctionParser(node, None).module


def test_import_bindings() -> None:
    """Preserve aliases and reject incompatible import forms."""
    path = Path("example.py")
    path.write_text("\nimport sys as system")
    module = ModuleParser(path)
    node = module.nodes[0]
    assert isinstance(node, ast.Import)
    row = ImportRow(node, module)
    assert row.start_line_number == 2
    assert row.imported_items == {"system": ("sys", None)}
    with pytest.raises(MutuallyExclusiveArgumentsError):
        row._parse_imported_module("sys", 2, imported_names=[("path", None)], as_name="system")


def test_warning() -> None:
    """Render warning severity, file position and message arguments."""
    path = Path("example.py")
    path.touch()
    module = ModuleParser(path)
    module.save_error(
        ErrorCodes.NO_MODULE_NAMED, level=ErrorLevels.WARNING, line_number=7, params={"module_name": "absent"}
    )
    (warning,) = common.errors
    output = str(warning)
    assert "WARNING" in output
    assert "example.py" in output
    assert ":7" in output
    assert "absent" in output


def test_namespace_package() -> None:
    """Accept an importable namespace package without a source file."""
    Path("sample_namespace").mkdir()
    path = Path("entry.py")
    path.write_text("import sample_namespace")
    module = ModuleParser(path)
    module.parse()
    assert not common.errors
    assert list(module.imported_modules) == []


def test_invalid_relative_import() -> None:
    """Propagate a relative import resolution error outside a package."""
    path = Path("entry.py")
    path.write_text("from .missing import value")
    module = ModuleParser(path)
    with pytest.raises(ImportError):
        module.parse()


def test_external_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Report source files outside both the project and the interpreter.

    Args:
        monkeypatch: Add a temporary external source directory to the import path.
    """
    external = Path.cwd() / "external"
    external.mkdir()
    (external / "external_sample.py").touch()
    monkeypatch.syspath_prepend(str(external))
    project = Path("project")
    project.mkdir()
    monkeypatch.chdir(project)
    path = Path("entry.py")
    path.write_text("import external_sample")
    ModuleParser(path).parse()
    (error,) = common.errors
    assert error.code == ErrorCodes.NO_MODULE_NAMED
    assert error.params == {"module_name": "external_sample"}
