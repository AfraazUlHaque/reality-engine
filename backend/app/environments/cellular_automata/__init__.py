"""Conditional neural cellular automaton that grows and repairs organism bodies."""

from .rules import CHANNELS, GENES, PATCH, NeuralCA, load_default_nca, seed_states

__all__ = ["CHANNELS", "GENES", "PATCH", "NeuralCA", "load_default_nca", "seed_states"]
