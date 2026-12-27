Validation Rules
================

Scope and style
---------------

Modules, package initializers, classes, functions and methods are checked
recursively, including private and protected definitions. Use triple double
quotes, a nonempty summary, a blank line and Google-style sections.

The CLI applies one style per run. Use ``--docstring google`` (default),
``--docstring rest`` or ``--docstring numpy``. The rules below use Google
section names. reStructuredText uses fields such as ``:param name:``,
``:ivar name:``, ``:raises ValueError:`` and ``:return:`` (also for yields).
NumPy uses underlined headings with indented descriptions and a Parameters
section in place of Args.

Arguments
---------

List positional-only, ordinary and keyword-only parameters in ``Args``,
including parameters with defaults. The first parameter of a method is
skipped unless the parser sees a bare ``@staticmethod`` decorator.
Variadic parameters are optional. Use bare names such as ``args`` and
``kwargs`` if documenting them. Unmatched entries are reported.

Attributes
----------

Use ``Attributes`` for simple names assigned or annotated in the class
body, including dataclass fields. Names defined only through ``self``,
properties or inheritance can be reported as extra entries.

Documentation is optional for names beginning with an underscore, constants
made of uppercase letters separated into words by underscores, fields of
direct ``TypedDict`` subclasses and fields annotated with bare ``InitVar[T]``.

Returns, yields and exceptions
------------------------------

* Use ``Returns`` for a return expression other than literal ``None``.
  A bare ``return`` needs no entry.
* Use ``Yields`` for ``yield`` or ``yield from``. A generator returning a
  final value can need both sections.
* Use ``Raises`` for explicit exceptions. When no entries are found, the
  checker reports each missing exception class once. It also reports
  documented names absent from explicit raises. Comparison uses the final
  name in a qualified reference. Bare raises and exceptions propagated
  from calls do not supply a class name.
