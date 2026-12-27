Contributing
============

From the repository root with uv and Make installed, set up development dependencies.

.. code-block:: bash

   make req-dev

Run the tests and display line coverage for the fulldoc package.

.. code-block:: bash

   uv run pytest --cov=fulldoc --cov-report=term-missing

The same command is available through ``make test``.

Run checks without applying automatic fixes.

.. code-block:: bash

   make lint

Build the HTML documentation in ``_build/html``.

.. code-block:: bash

   make html
