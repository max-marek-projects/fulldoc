Diagnostic Codes
================

The checker prints a severity, code, path, line number and message.
Module-level findings can use line zero.

=================  ============================================================
Code               Meaning
=================  ============================================================
D100 / D104        Missing public module or package docstring
D101 / D106        Missing public class or nested class docstring
D102 / D103        Missing public method or function docstring
D300               Docstring does not end with triple double quotes
D419               Empty docstring after whitespace cleanup
D417 / DOC102      Missing or extra parameter entry
DOC201 / DOC202    Missing or extra return entry
DOC402 / DOC403    Missing or extra yield entry
DOC501 / DOC502    Missing or extra exception documentation
N801 / N802        Invalid class or function/method name
N807               Unrecognized double-underscore special name
N999               Invalid module or package name
NONE               No assigned code. Read the accompanying message.
=================  ============================================================

``NONE`` includes missing internal docstrings, missing or extra class
attributes and unresolved imports. These findings can fail a check.
