Quick Start
===========

Run from a trusted project root. Import resolution can load parent packages.
By default, fulldoc scans tracked Python files and non-ignored untracked
Python files in the Git repository. Use ``--entry`` to check only the
specified file and its direct and transitive local imports.

.. code-block:: bash

   fulldoc
   fulldoc --entry app.py
   fulldoc --docstring rest

The short options are ``-e`` and ``-d``. Google style is the
default. All modes include internal definitions. A missing entry file
exits with status 2. Validation errors produce status 1 and success gives 0.

In CI, run after checkout and dependency installation.

.. code-block:: yaml

   - name: Run fulldoc
     run: fulldoc
