import numpy as np
import pytest

from app.simulation import Universe, UniverseParams


@pytest.fixture
def small_params() -> UniverseParams:
    return UniverseParams(seed=11, width=64, height=64, initial_population=12, population_cap=40)


@pytest.fixture
def universe(small_params: UniverseParams) -> Universe:
    return Universe(small_params)


@pytest.fixture
def rng() -> np.random.Generator:
    return np.random.default_rng(0)
