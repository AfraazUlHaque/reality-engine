"""Family records of every organism that has lived (oldest leaf records are pruned)."""

from __future__ import annotations

from typing import Any


class Lineage:
    def __init__(self, limit: int = 8000) -> None:
        self.limit = limit
        self.records: dict[int, dict[str, Any]] = {}
        self.pruned = 0

    def birth(
        self,
        oid: int,
        parent: int,
        generation: int,
        step: int,
        species: int,
        archetype: str,
        mutations: list[dict[str, Any]],
    ) -> None:
        self.records[oid] = {
            "id": oid,
            "parent": parent,
            "generation": generation,
            "born": step,
            "died": None,
            "cause": None,
            "species": species,
            "archetype": archetype,
            "mutations": mutations,
            "children": [],
        }
        if parent in self.records:
            self.records[parent]["children"].append(oid)
        if len(self.records) > self.limit:
            self._prune()

    def death(self, oid: int, step: int, cause: str) -> None:
        record = self.records.get(oid)
        if record:
            record["died"] = step
            record["cause"] = cause

    def _prune(self) -> None:
        """Drop the oldest dead organisms that left no descendants in the record."""
        excess = len(self.records) - self.limit + self.limit // 10
        for oid in [k for k, r in self.records.items() if r["died"] is not None and not r["children"]][:excess]:
            parent = self.records[oid]["parent"]
            del self.records[oid]
            self.pruned += 1
            if parent in self.records:
                self.records[parent]["children"].remove(oid)

    def ancestors(self, oid: int, depth: int = 50) -> list[dict[str, Any]]:
        chain: list[dict[str, Any]] = []
        current = self.records.get(oid)
        while current and len(chain) < depth:
            parent = self.records.get(current["parent"])
            if parent is None:
                break
            chain.append(parent)
            current = parent
        return chain

    def tree(self, living: set[int], max_nodes: int = 400) -> list[dict[str, Any]]:
        """Genealogy of the living: each living organism with all its ancestors."""
        keep: set[int] = set()
        for oid in sorted(living, reverse=True):
            node = self.records.get(oid)
            chain: list[int] = []
            while node and node["id"] not in keep:
                chain.append(node["id"])
                node = self.records.get(node["parent"])
            if len(keep) + len(chain) > max_nodes:
                break
            keep.update(chain)
        fields = ("id", "parent", "generation", "born", "died", "species", "archetype")
        return [{**{k: self.records[i][k] for k in fields}, "alive": i in living} for i in sorted(keep)]
