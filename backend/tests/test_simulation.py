import numpy as np
import pytest

from app.environments.cellular_automata import load_default_nca, seed_states
from app.environments.cellular_automata.targets import render_all_targets
from app.environments.reaction_diffusion import GrayScott
from app.organisms.genome import TRAIT_INDEX
from app.simulation import Universe, UniverseParams
from app.simulation.laws import energy_rate, resource_rate, velocity_rate


def test_same_seed_gives_identical_history(small_params):
    a, b = Universe(small_params), Universe(small_params)
    a.step(60)
    b.step(60)
    assert a.state_hash() == b.state_hash()


def test_different_seed_gives_different_history(small_params):
    a = Universe(small_params)
    b = Universe(small_params.updated({"seed": 12}))
    a.step(20)
    b.step(20)
    assert a.state_hash() != b.state_hash()


def test_clone_continues_identically_and_independently(universe):
    universe.step(25)
    twin = universe.clone()
    universe.step(25)
    twin.step(25)
    assert universe.state_hash() == twin.state_hash()
    twin.step(1)
    assert universe.step_count == 50 and twin.step_count == 51


def test_clone_with_new_rules_diverges(universe):
    hot = universe.clone({"temperature": 1.6})
    universe.step(80)
    hot.step(80)
    assert hot.summary()["stats"]["mean_energy"] < universe.summary()["stats"]["mean_energy"]


def test_structural_parameters_cannot_change(universe):
    with pytest.raises(ValueError, match="structural"):
        universe.set_params({"width": 128})


def test_resource_law_holds_exactly_in_observations(universe):
    universe.step(5)
    before = universe.resource.copy()
    universe.step(1)
    field = universe.transitions["field"]
    np.testing.assert_allclose(field["resource"], before)
    predicted = resource_rate(field["resource"], field["laplacian"], field["biomass"], universe.params.laws())
    valid = field["valid"]
    assert valid.mean() > 0.9
    np.testing.assert_allclose(field["change"][valid], predicted[valid], atol=1e-12)


def test_energy_law_holds_exactly_in_observations(universe):
    universe.step(30)
    e = universe.transitions["energy"]
    predicted = energy_rate(e["intake"], e["mass"], e["temperature"], e["speed"], universe.params.laws())
    np.testing.assert_allclose(e["change"][e["valid"]], predicted[e["valid"]], atol=1e-9)


def test_velocity_law_holds_exactly_without_jitter(small_params):
    u = Universe(small_params.updated({"movement_noise": 0.0, "predation": False}))
    u.step(20)
    v = u.transitions["velocity"]
    predicted = velocity_rate(
        v["velocity"],
        v["resource_gradient"],
        v["biomass_gradient"],
        v["chemosensitivity"],
        v["crowd_aversion"],
        u.params.laws(),
    )
    np.testing.assert_allclose(v["change"][v["valid"]], predicted[v["valid"]], atol=1e-9)


def test_food_eaten_equals_food_removed(universe):
    universe.step(10)
    slots = universe.pop.living
    before = universe.resource.copy()
    universe.step(1)
    field = universe.transitions["field"]
    consumption_removed = float((field["biomass"] * 0.06 * before / (0.25 + before))[~universe.obstacles].sum())
    assert universe.transitions["energy"]["intake"].sum() == pytest.approx(consumption_removed, rel=1e-6)
    assert slots.size > 0


def test_seed_cells_grow_into_their_target_body():
    nca = load_default_nca()
    rng = np.random.default_rng(0)
    states = seed_states(6)
    genes = np.eye(6, dtype=np.float32)
    for _ in range(80):
        states = nca.step(states, genes, rng)
    grown = np.clip(states[..., :4], 0, 1)
    targets = render_all_targets().transpose(0, 2, 3, 1)
    error = ((grown - targets) ** 2).mean(axis=(1, 2, 3))
    assert error.max() < 0.02, f"per-plan error {error.round(4)}"


def test_damaged_bodies_regenerate():
    nca = load_default_nca()
    rng = np.random.default_rng(1)
    states = seed_states(6)
    genes = np.eye(6, dtype=np.float32)
    for _ in range(80):
        states = nca.step(states, genes, rng)
    before = np.clip(states[..., 3], 0, 1).sum(axis=(1, 2))
    states[:, :, 10:] = 0.0  # cut every body in half
    wounded = np.clip(states[..., 3], 0, 1).sum(axis=(1, 2))
    for _ in range(100):
        states = nca.step(states, genes, rng)
    after = np.clip(states[..., 3], 0, 1).sum(axis=(1, 2))
    assert np.all(wounded < 0.8 * before)  # the crescent keeps more than half
    assert np.mean(after / before > 0.85) >= 5 / 6, (after / before).round(2)


def test_damage_in_the_universe_is_tracked_as_regeneration(universe):
    universe.step(5)
    oid = universe.organisms()[0]["id"]
    universe.intervene("damage", organism_id=oid)
    assert universe.inspect(oid)["healing"]
    universe.step(150)
    detail = universe.inspect(oid)
    assert universe.totals["regeneration_success"] >= 1 or not detail["alive"]


def test_reproduction_creates_lineage_with_mutations(small_params):
    u = Universe(small_params.updated({"mutation_rate": 1.0, "resource_level": 1.2, "maturity_age": 10}))
    u.step(250)
    assert u.totals["births"] > 0 and u.totals["mutations"] > 0
    child = next(r for r in u.lineage.records.values() if r["parent"])
    parent = u.lineage.records[child["parent"]]
    assert child["generation"] == parent["generation"] + 1
    assert child["id"] in parent["children"]
    assert child["mutations"]


def test_no_mutation_keeps_genes_fixed(small_params):
    u = Universe(small_params.updated({"mutation_rate": 0.0, "maturity_age": 10}))
    u.step(200)
    assert u.totals["mutations"] == 0


def test_starvation_without_food(small_params):
    u = Universe(small_params.updated({"regrowth": 0.0, "inflow": 0.0, "resource_level": 0.0, "resource_patches": 0}))
    start = u.pop.count
    u.step(150)
    assert u.pop.count < start and u.totals["starvation"] > 0


def test_walls_block_resources(universe):
    universe.intervene("wall", x=20, y=20, radius=6)
    universe.step(3)
    assert np.all(universe.resource[universe.obstacles] == 0)


def test_interventions_and_unknown_kind(universe):
    result = universe.intervene("meteor", x=32, y=32, radius=30)
    assert result["affected"] > 0
    universe.intervene("drought")
    universe.step(1)
    assert not universe.transitions["field"]["valid"].any()
    with pytest.raises(ValueError):
        universe.intervene("teleport")


def test_body_size_gene_changes_mass(universe):
    slot = int(universe.pop.living[0])
    cell = universe.cell_sizes(np.array([slot]))[0]
    universe.pop.genome[slot, TRAIT_INDEX["size"]] = 1.3
    assert universe.cell_sizes(np.array([slot]))[0] != pytest.approx(cell) or cell == pytest.approx(0.35 * 1.3)


def test_history_and_survival_are_consistent(universe):
    universe.step(40)
    history = universe.history.as_dict()
    assert len(history["step"]) == 41
    curve = universe.survival()
    assert curve["survival"][0] == 1.0
    assert all(a >= b for a, b in zip(curve["survival"], curve["survival"][1:], strict=False))


def test_params_reject_unknown_fields():
    with pytest.raises(ValueError):
        UniverseParams.model_validate({"gravity": 9.8})


def test_gray_scott_forms_patterns():
    chamber = GrayScott(size=64, pattern="coral", seed=1)
    chamber.step(400)
    assert 0.02 < chamber.summary()["coverage"] < 0.95
    assert np.isfinite(chamber.u).all()
