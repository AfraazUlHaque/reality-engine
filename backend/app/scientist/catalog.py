"""Names of the discovery methods and selection strategies.

Kept free of heavy imports so the server can describe them without loading the
numerical back ends.
"""

METHODS = {
    "sindy": "SINDy (polynomial library, PySINDy STLSQ, bootstrap ensemble)",
    "symbolic": "Symbolic regression (built-in multi-gene genetic programming)",
    "neural": "Neural dynamics (deep ensemble of change-predicting MLPs)",
    "hybrid": "Neural-symbolic hybrid (distillation + motif search + genetic programming)",
}

STRATEGIES = {
    "passive": "Watch the undisturbed universe (no interventions)",
    "random": "Run experiments drawn uniformly from the pool",
    "active": "Run the experiment with the highest expected information gain",
}
