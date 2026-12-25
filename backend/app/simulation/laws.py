"""THE HIDDEN LAWS OF THE ARTIFICIAL UNIVERSE.

These are rules that *we invented* for a simulated world.  They borrow familiar
shapes from ecology (logistic growth, saturating feeding, temperature-dependent
metabolism) but they are not measurements of any real organism and discovering
them says nothing about biology.

This module is the single source of truth: the simulator advances the world with
these functions and the benchmark scores discoveries against them.  The AI
Scientist never imports coefficients from here; it only receives observations.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

Array = np.ndarray


@dataclass(frozen=True)
class Laws:
    """Coefficients of the three rules a universe obeys (all rates are per tick)."""

    # Resource ecology, evaluated in every grid cell
    diffusion: float = 0.15
    regrowth: float = 0.016
    capacity: float = 1.0
    inflow: float = 0.0015
    consumption: float = 0.06
    half_saturation: float = 0.25
    # Metabolism, evaluated for every organism
    assimilation: float = 0.8
    metabolic_rate: float = 0.022
    thermal_sensitivity: float = 1.2
    movement_cost: float = 0.6
    # Locomotion, evaluated for every organism and axis
    drag: float = 0.2
    chemotaxis: float = 1.5
    crowding: float = 0.15


def feeding_rate(resource: Array, laws: Laws) -> Array:
    """Resource removed per unit of biomass: kappa * R / (h + R) (saturating intake)."""
    return laws.consumption * resource / (laws.half_saturation + resource)


def resource_rate(resource: Array, laplacian: Array, biomass: Array, laws: Laws) -> Array:
    """Law 1 - change of the resource field in one tick.

    dR = D lap(R) + rho R (1 - R/K) + sigma - kappa B R / (h + R)
    """
    return (
        laws.diffusion * laplacian
        + laws.regrowth * resource * (1.0 - resource / laws.capacity)
        + laws.inflow
        - biomass * feeding_rate(resource, laws)
    )


def energy_rate(intake: Array, mass: Array, temperature: Array, speed: Array, laws: Laws) -> Array:
    """Law 2 - change of an organism's energy store in one tick.

    dE = eps F - beta M exp(a (T - 1)) - gamma v^2
    """
    return (
        laws.assimilation * intake
        - laws.metabolic_rate * mass * np.exp(laws.thermal_sensitivity * (temperature - 1.0))
        - laws.movement_cost * speed**2
    )


def velocity_rate(
    velocity: Array,
    resource_gradient: Array,
    biomass_gradient: Array,
    chemosensitivity: Array,
    crowd_aversion: Array,
    laws: Laws,
) -> Array:
    """Law 3 - change of one velocity component in one tick (before random jitter).

    dv = -lambda v + chi g dR/dx - mu c dB/dx
    """
    return (
        -laws.drag * velocity
        + laws.chemotaxis * chemosensitivity * resource_gradient
        - laws.crowding * crowd_aversion * biomass_gradient
    )
