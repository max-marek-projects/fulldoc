"""Project parsing functionality."""

import sys
from dataclasses import dataclass
from importlib.metadata import Distribution
from pathlib import Path

import git

from . import common
from .config import DocstringTypes, TerminalColors
from .logger import get_logger
from .parsers.modules import (
    ModuleParser,
    ModuleParserBasic,
    PackageParser,
    ProtectedModuleParser,
    ProtectedPackageParser,
)
from .utils import FormatTerminal, Singleton


@dataclass
class ProjectParser:
    """Parse a Git project or the local dependencies of an entry file.

    Construct this parser at the repository root. Initialization reads files,
    resolves imports and collects dependencies before validation starts.

    Attributes:
        docstrings_type: Style applied to every checked definition.
        entry_file: Follow imports from this file, or scan the full Git project when omitted.
    """

    docstrings_type: DocstringTypes = DocstringTypes.GOOGLE
    entry_file: Path | None = None

    def __post_init__(self) -> None:
        """Read modules, collect dependencies and use the working directory name as the project name."""
        common.errors.clear()
        Singleton._instances.clear()
        self.logger = get_logger()
        self._libraries: set[str | Distribution] = set()
        self._modules: list[ModuleParserBasic] = []
        if self.entry_file is None:
            self.files = self.get_all_files()
            self._modules = self.get_all_modules()
            for module in self.modules:
                module.parse()
        else:
            self._modules = self._follow_imports(self.entry_file)
            self.files = [module.path.relative_to(Path.cwd()) for module in self.modules]
        for module in self.modules:
            self._libraries.update(module.libraries)
        self._parse_errors = common.errors.copy()
        self.name = Path.cwd().name

    def _follow_imports(self, entry: Path) -> list[ModuleParserBasic]:
        """Parse only reachable Python files, visiting each path once.

        Args:
            entry: Source file inside the working directory.

        Returns:
            Reachable parsers in discovery order.
        """
        pending = [entry.resolve()]
        visited: dict[Path, ModuleParserBasic] = {}
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            module = ModuleParserBasic.determine(path.relative_to(Path.cwd()))
            visited[path] = module
            module.parse()
            pending.extend(item.path for item in module.imported_modules)
        return list(visited.values())

    def get_all_files(self) -> list[Path]:
        """List existing paths reported by Git in sorted order.

        Returns:
            Tracked paths and untracked paths that Git does not ignore.
        """
        return [
            file_path
            for file in sorted(
                git.Repo(search_parent_directories=True)
                .git.ls_files("--cached", "--others", "--exclude-standard")
                .splitlines(),
            )
            if (file_path := Path(file)).exists()
        ]

    @property
    def modules(self) -> list[ModuleParserBasic]:
        """All project modules.

        Returns:
            List of all modules in this project.
        """
        return self._modules

    def get_all_modules(self) -> list[ModuleParserBasic]:
        """Create module and package parsers for discovered Python files.

        Returns:
            Parsers for files with the .py suffix, in discovery order.
        """
        modules: list[ModuleParserBasic] = []
        for file in self.files:
            if file.suffix == ".py":
                if file.stem == "__init__":
                    if file.parent.stem.startswith("_"):
                        module_parser: ModuleParserBasic = ProtectedPackageParser(file)
                    else:
                        module_parser = PackageParser(file)
                elif file.stem.startswith("_"):
                    module_parser = ProtectedModuleParser(file)
                else:
                    module_parser = ModuleParser(file)
                modules.append(module_parser)
        return modules

    def get_not_imported_files(self, main_module: Path) -> list[ModuleParserBasic]:
        """Find project modules outside the recorded local import graph.

        Args:
            main_module: Entry file for traversal. Only imports already recorded by parsers are followed.

        Returns:
            Project modules not reached directly or transitively from the entry file.
        """
        by_path = {module.path: module for module in self.modules}
        pending = {main_module.absolute()}
        visited: set[Path] = set()
        while pending:
            path = pending.pop()
            visited.add(path)
            if path in by_path:
                pending.update(item.path for item in by_path[path].imported_modules if item.path not in visited)
        return [module for module in self.modules if module.path not in visited]

    @property
    def libraries(self) -> tuple[list[str], list[Distribution]]:
        """Libraries used in the whole project.

        Returns:
            A pair of lists containing sorted standard library names and installed
            distributions sorted by name.
        """
        builtin_libraries: list[str] = []
        installed_libraries: list[Distribution] = []
        for module in self._libraries:
            if isinstance(module, str):
                builtin_libraries.append(module)
                continue
            installed_libraries.append(module)
        return sorted(builtin_libraries), sorted(installed_libraries, key=lambda library: library.name)

    def check(self) -> None:
        """Validate names and docstrings and print all accumulated diagnostics.

        Each run starts with this project's import diagnostics. Any error
        causes SystemExit with status 1.
        """
        common.errors[:] = self._parse_errors
        for module in self.modules:
            module.check(self.docstrings_type)
        error_level_found = False
        for error in common.errors:
            if error.level == "ERROR":
                error_level_found = True
            error.show()
        if error_level_found:
            print(FormatTerminal.color(f"{len(common.errors)} documentation error found", TerminalColors.RED))  # ruff: ignore[print]
            sys.exit(1)
        print(FormatTerminal.color("No issues with documentation found", TerminalColors.GREEN))  # ruff: ignore[print]
