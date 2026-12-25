"""Reality Engine backend.

The scientific packages (simulation, environments, organisms, evolution, scientist,
evaluation, experiments) never import the web layer (``app.api``, ``app.main``).
``tests/test_architecture.py`` enforces this.
"""

__version__ = "0.1.0"
