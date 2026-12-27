# fulldoc

[![Documentation Status](https://readthedocs.org/projects/fulldoc/badge/?version=latest)](https://app.readthedocs.org/projects/fulldoc/)

[Documentation](https://fulldoc.readthedocs.io/en/latest/)

`fulldoc` compares Python docstrings with the syntax tree of your project.
It checks names and documentation for modules, packages, classes, functions
and methods, including nested, private and protected definitions.

## Installation and first run

Use Python 3.12 or later and Git. From the repository root, install the
project's dependencies and run the checker in the same environment.

```bash
pip install fulldoc
uv add fulldoc
fulldoc
```

With uv, use `uv add --dev fulldoc` and `uv run fulldoc`.

By default, the checker scans tracked Python files and untracked Python
files that Git does not ignore. Use `--entry` (`-e`) to check only the
specified file and its direct and transitive local imports. Both modes
check internal definitions. Resolving imports can load parent packages,
so run the checker on trusted projects.

```bash
fulldoc --entry app.py
fulldoc --docstring numpy
```

## Example

Leave a blank line after the summary and indent Google-style entries.

```python
"""Small examples of documented Python definitions."""


class User:
    """User profile.

    Attributes:
        name: Display name.
    """

    name: str


def initials(name: str) -> str:
    """Extract the first letter of each word.

    Args:
        name: Display name with words separated by whitespace.

    Returns:
        Uppercase initials in word order.

    Raises:
        ValueError: If the name contains no words.
    """
    if not name.strip():
        raise ValueError("Empty name")
    return "".join(word[0].upper() for word in name.split())
```

Removing the `name` entry from `Args` produces `D417`. Removing the entire
`Returns` section produces `DOC201`.

## Rules

- Use nonempty docstrings enclosed in triple double quotes.
- Document positional and keyword-only parameters, including those with
  defaults. Omit the receiver of an instance or class method. Variadic
  parameters are optional. If documented, use their names without stars.
- Use `Attributes` for names declared in the class body. Assignments to
  `self` inside methods are outside this check. See the [rules](https://fulldoc.readthedocs.io/en/latest/rules.html)
  for exemptions.
- Use `Returns` for value returns, `Yields` for generators and `Raises` for
  explicit exceptions. The checker compares exception class names and
  reports missing or extra entries. It does not evaluate prose quality.

Google style is the default. Use `--docstring rest` for reStructuredText
fields or `--docstring numpy` for NumPy sections. The selected style
applies to the entire run. See the [examples](https://fulldoc.readthedocs.io/en/latest/examples.html).

## Results and CI

Diagnostics include severity, rule code, file, line and message. Codes cover
docstrings (`D`, `DOC`) and naming (`N`). `NONE` marks a diagnostic without
an assigned code, including attribute and import errors. See the
[diagnostic reference](https://fulldoc.readthedocs.io/en/latest/status-codes.html).

After checkout and dependency installation, add a GitHub Actions step.

```yaml
- name: Check docstrings
  run: fulldoc
```

A completed check exits with status 0 on success or 1 for validation errors.

## Python API

```python
from fulldoc import ProjectParser

ProjectParser().check()
```

The Python API scans the full Git project by default. Pass
`entry_file=Path("main.py")` from `pathlib` to follow imports instead.
Construction parses files. Each `check()` starts with the project's import
diagnostics and raises `SystemExit(1)` on errors. Construct a new parser
after editing source files.

## License

MIT
