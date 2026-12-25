"""The live loop and the bookkeeping of why organisms die."""

import time

from app.core.sessions import SessionManager
from app.simulation import Universe, UniverseParams


def test_universes_nobody_watches_slow_down():
    manager = SessionManager()
    session = manager.create_life(overrides={"width": 64, "height": 64, "initial_population": 4, "seed": 1})
    manager.start()
    try:
        manager.control([session.sid], "play", speed=60)
        time.sleep(1.5)
        unwatched = session.world.step_count
        session.watchers = 1
        time.sleep(1.5)
        watched = session.world.step_count - unwatched
    finally:
        manager.shutdown()
    assert unwatched <= 6  # about two ticks a second
    assert watched > 2 * unwatched


def test_only_a_bite_counts_as_predation(small_params: UniverseParams):
    universe = Universe(small_params.updated({"predation": False}))
    wounded, bitten = (int(s) for s in universe.pop.living[:2])
    universe.intervene("damage", organism_id=int(universe.pop.oid[wounded]))
    universe.pop.bitten_at[bitten] = 1
    ids = [int(universe.pop.oid[s]) for s in (wounded, bitten)]
    universe.pop.energy[[wounded, bitten]] = -100.0
    universe.step(1)
    causes = [universe.lineage.records[i]["cause"] for i in ids]
    assert causes == ["starvation", "predation"]
