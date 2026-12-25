"""Çıkış rotalarının dolaşabileceği alan."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RouteArea:
    """Rota yerleşimden çıkar, bir daha içinden geçmez ve vardığı ilk hedefte biter.

    ``one_exit_per_source``: kaynaklar yerleşim alanının dışındadır; dışarıdaki bir kavşağın her
    kolu ayrı çıkış sayılmaz.
    """

    sources: frozenset[int]
    targets: frozenset[int]
    allowed: frozenset[int]
    one_exit_per_source: bool = False

    def permits(self, node: int) -> bool:
        return node not in self.sources and (node in self.allowed or node in self.targets)

    def junctions(self, nodes: Iterable[int]) -> set[int]:
        """Rotalar arasında paylaşılamayan düğümler: yerleşimin içi ve varış noktası dışında."""
        return {n for n in nodes if n not in self.sources and n not in self.targets}
