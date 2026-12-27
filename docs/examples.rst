Examples
========

Google-style fields
-------------------

Save this module as profiles.py in a Git repository.

.. code-block:: python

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

Generator
---------

Use a separate Yields section for values produced by a generator.

.. code-block:: python

   def words(name: str):
       """Split a display name into words.

       Args:
           name: Display name.

       Yields:
           Each word in the original order.
       """
       yield from name.split()

reStructuredText
----------------

Use ``--docstring rest`` for field lists.

.. code-block:: python

   def size(name: str) -> int:
       """Count characters.

       :param name: Display name.
       :return: Number of characters.
       :rtype: int
       """
       return len(name)

NumPy
-----

Use ``--docstring numpy`` for underlined section headings.

.. code-block:: python

   def size(name: str) -> int:
       """Count characters.

       Parameters
       ----------
       name : str
           Display name.

       Returns
       -------
       int
           Number of characters.
       """
       return len(name)
