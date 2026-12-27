"""Exercise repository discovery, dependency resolution and the CLI."""

import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import git
import pytest

from fulldoc import ProjectParser, common, fulldoc
from fulldoc.config import ErrorCodes
from fulldoc.parsers.modules import (
    ModuleParser,
    ModuleParserBasic,
    PackageParser,
    ProtectedModuleParser,
    ProtectedPackageParser,
)


def test_discovery() -> None:
    """Include tracked and untracked sources, respecting Git exclusions."""
    with git.Repo.init() as repo:
        Path("tracked.py").write_text('"""Tracked."""')
        repo.git.add("tracked.py")
    Path(".gitignore").write_text("ignored.py\ntracked.py\n")
    Path("ignored.py").touch()
    for name in ("_hidden.py", "_internal/__init__.py", "public/__init__.py"):
        path = Path(name)
        path.parent.mkdir(exist_ok=True)
        path.write_text('"""Example."""')
    project = ProjectParser()
    assert project.name == Path.cwd().name
    assert Path(".gitignore") in project.files
    assert [type(m) for m in project.modules] == [
        ProtectedModuleParser,
        ProtectedPackageParser,
        PackageParser,
        ModuleParser,
    ]
    assert [m.full_name for m in project.modules] == ["_hidden", "_internal", "public", "tracked"]
    assert sorted(project.modules) == project.modules
    for module in project.modules:
        assert type(ModuleParserBasic.determine(module.path)) is type(module)
    project.check()


def test_dependencies(monkeypatch: pytest.MonkeyPatch) -> None:
    """Separate standard library modules, distributions and local imports.

    Args:
        monkeypatch: Restore imported module bindings after resolution.
    """
    git.Repo.init().close()
    helper = Path("localhelper.py").absolute()
    helper.write_text("value = 1")
    spec = spec_from_file_location("localhelper", helper)
    assert spec is not None
    monkeypatch.setitem(sys.modules, "localhelper", module_from_spec(spec))
    Path("entry.py").write_text("""
import sys as system
from os import path
import pytest
from pytest import fixture
import localhelper as helper
from localhelper import value
""")
    project = ProjectParser()
    builtins, distributions = project.libraries
    assert builtins == ["os", "sys"]
    assert {d.name for d in distributions} == {"pytest"}
    assert {m.name for m in project.modules[0].imported_modules} == {"localhelper"}
    assert not common.errors


def test_unreachable_module() -> None:
    """Identify a standalone file outside an entry point with no imports."""
    git.Repo.init().close()
    Path("entry.py").touch()
    Path("unused.py").touch()
    project = ProjectParser()
    assert [m.name for m in project.get_not_imported_files(Path("entry.py"))] == ["unused"]


def test_invalid_project(capsys: pytest.CaptureFixture[str]) -> None:
    """Report module and package errors with file locations and fail the check.

    Args:
        capsys: Captured diagnostic output.
    """
    git.Repo.init().close()
    Path("Bad").mkdir()
    Path("Bad/__init__.py").touch()
    Path("sample.py").write_text("import missing_fulldoc_dependency.submodule")
    project = ProjectParser()
    with pytest.raises(SystemExit) as exc:
        project.check()
    assert exc.value.code == 1
    assert {e.code for e in common.errors} == {
        ErrorCodes.NO_MODULE_NAMED,
        ErrorCodes.INVALID_MODULE_NAME,
        ErrorCodes.UNDOCUMENTED_PUBLIC_PACKAGE,
        ErrorCodes.UNDOCUMENTED_PUBLIC_MODULE,
    }
    output = capsys.readouterr().out
    assert "missing_fulldoc_dependency.submodule" in output
    assert "sample.py" in output
    assert "D104" in output
    assert "D100" in output


def test_cli(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Run the console entry point with explicit arguments.

    Args:
        monkeypatch: Restore process arguments and import state.
        capsys: Captured console output.
    """
    git.Repo.init().close()
    Path("example.py").write_text('"""Valid."""')
    monkeypatch.setattr(sys, "argv", ["fulldoc", "-d", "google"])
    monkeypatch.setitem(sys.modules, "fulldoc", sys.modules["fulldoc"])
    fulldoc()
    assert "No issues" in capsys.readouterr().out


def test_reachable_modules() -> None:
    """Follow direct and transitive local imports through a cycle."""
    git.Repo.init().close()
    Path("entry.py").write_text("import local_middle")
    Path("local_middle.py").write_text("import local_end")
    Path("local_end.py").write_text("import local_middle")
    Path("unused.py").touch()
    project = ProjectParser()
    for entry in (Path("entry.py"), Path.cwd() / "entry.py"):
        assert [m.name for m in project.get_not_imported_files(entry)] == ["unused"]


def test_entry_graph(monkeypatch: pytest.MonkeyPatch) -> None:
    """Follow a package submodule, its initializer and a relative import cycle.

    Args:
        monkeypatch: Restore package bindings after module resolution.
    """
    package = Path("sample_graph")
    package.mkdir()
    initializer = package / "__init__.py"
    initializer.write_text('"""Package."""')
    spec = spec_from_file_location(package.name, initializer)
    assert spec is not None
    monkeypatch.setitem(sys.modules, package.name, module_from_spec(spec))
    (package / "child.py").write_text('"""Child."""\nfrom . import sibling')
    (package / "sibling.py").write_text('"""Sibling."""\nimport main')
    Path("main.py").write_text('"""Main."""\nfrom sample_graph import child')
    Path("unused.py").write_text("invalid python!")
    project = ProjectParser(entry_file=Path("main.py"))
    assert sorted(m.full_name for m in project.modules) == [
        "main",
        "sample_graph",
        "sample_graph.child",
        "sample_graph.sibling",
    ]
    project.check()


def test_repeat_checks() -> None:
    """Preserve import errors once per run and discard stale diagnostics."""
    git.Repo.init().close()
    path = Path("main.py")
    path.write_text("import missing_fulldoc_dependency")
    project = ProjectParser(entry_file=path)
    for _ in range(2):
        with pytest.raises(SystemExit):
            project.check()
        assert [e.code for e in common.errors] == [ErrorCodes.NO_MODULE_NAMED, ErrorCodes.UNDOCUMENTED_PUBLIC_MODULE]
    path.write_text('"""Main."""')
    Path("unused.py").touch()
    clean = ProjectParser(entry_file=path)
    clean.check()
    assert common.errors == []
    with pytest.raises(SystemExit):
        ProjectParser().check()
    assert [e.code for e in common.errors] == [ErrorCodes.UNDOCUMENTED_PUBLIC_MODULE]


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ([], 1),
        (["-e", "main.py"], 0),
        (["--all"], 2),
        (["-a"], 2),
        (["--entry", "alternate.py"], 1),
        (["--entry", "alternate.py", "--docstring", "rest"], 0),
        (["--entry", "missing.py"], 2),
        (["--entry", "numeric.py", "-d", "numpy"], 0),
    ],
)
def test_cli_selection(monkeypatch: pytest.MonkeyPatch, options: list[str], expected: int) -> None:
    """Check file selection and style overrides through the console entry point.

    Args:
        monkeypatch: Restore process arguments and imports.
        options: CLI arguments.
        expected: Process exit status.
    """
    git.Repo.init().close()
    Path("main.py").write_text('"""Main."""\nimport helper')
    Path("helper.py").write_text('"""Helper."""')
    Path("alternate.py").write_text('"""Other."""\ndef run(x):\n    """Run.\n\n    :param x: Value.\n    """')
    Path("numeric.py").write_text(
        '"""Other."""\ndef run(x):\n    """Run.\n\n    Parameters\n    ----------\n    x : int\n        Value.\n    """'
    )
    monkeypatch.setattr(sys, "argv", ["fulldoc", *options])
    monkeypatch.setitem(sys.modules, "fulldoc", sys.modules["fulldoc"])
    if expected:
        with pytest.raises(SystemExit) as exc:
            fulldoc()
        assert exc.value.code == expected
    else:
        fulldoc()


def test_default_scope_without_main() -> None:
    """Check a library without requiring a main module."""
    git.Repo.init().close()
    Path("library.py").write_text('"""Library."""')
    project = ProjectParser()
    project.check()
    assert not common.errors
    assert len(set(project.modules)) == 1
