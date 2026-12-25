"""Organisms: genomes and the struct-of-arrays population that holds them."""

from .genome import GENOME_LENGTH, TRAIT_INDEX, TRAITS
from .population import Population

__all__ = ["GENOME_LENGTH", "TRAITS", "TRAIT_INDEX", "Population"]
