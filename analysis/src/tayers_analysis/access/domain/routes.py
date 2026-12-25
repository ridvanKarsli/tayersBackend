"""Çıkışların haritada çizilen rotaları: düğüm-ayrık ve olabildiğince kısa.

Çıkış sayısını akış verir, rotayı en kısa yol. En kısa çıkış önce çizilir; sonrakiler, daha önce
çizilmiş rotaların kavşaklarına uğramayan en kısa yoldan gider. Kısa rota bir başkasının tek
geçidini kapatıyorsa o yerleşimin rotaları toplamı en kısa olacak biçimde birlikte seçilir.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from tayers_analysis.access.domain.disjoint_paths import shortest_disjoint_paths
from tayers_analysis.access.domain.road_network import RoadNetwork
from tayers_analysis.access.domain.route_area import RouteArea


@dataclass(frozen=True, slots=True)
class ExitPath:
    """Bir çıkışın rotası, yerleşimden dışarı: kenarlar ve her kenarın bittiği düğüm."""

    edges: tuple[int, ...]
    nodes: tuple[int, ...]


class ExitRouter:
    def __init__(self, network: RoadNetwork) -> None:
        self._net = network

    def routes(
        self, area: RouteArea, first_edges: Sequence[int], count: int
    ) -> tuple[ExitPath, ...]:
        """``count`` ayrık rota, kısadan uzuna. ``first_edges``: akışın yerleşimden çıktığı yollar.

        Akış yerleşime girip yeniden çıktıysa çıkış yolu sayısı ``count``tan fazladır; o zaman da
        rotalar birlikte seçilir.
        """
        drawn = self._one_by_one(area, first_edges) if len(first_edges) == count else None
        if drawn is None:
            drawn = [
                self._path(edges, area) for edges in shortest_disjoint_paths(self._net, area, count)
            ]
        return tuple(sorted(drawn, key=self._order))

    def _one_by_one(self, area: RouteArea, first_edges: Sequence[int]) -> list[ExitPath] | None:
        """En kısa çıkıştan başlayarak ayrık rotalar; biri yolsuz kalırsa ``None``."""
        direct = [self._shortest(area, edge, frozenset()) for edge in first_edges]
        drawn: list[ExitPath] = []
        used: set[int] = set()
        for route in sorted((r for r in direct if r is not None), key=self._order):
            chosen: ExitPath | None = route
            if not used.isdisjoint(route.nodes):
                chosen = self._shortest(area, route.edges[0], used)
            if chosen is None:
                return None
            drawn.append(chosen)
            used |= area.junctions(chosen.nodes)
        return drawn if len(drawn) == len(first_edges) else None

    def _shortest(
        self, area: RouteArea, first_edge: int, avoided: Collection[int]
    ) -> ExitPath | None:
        """``first_edge`` ile çıkıp hedefe giden en kısa rota; ``avoided`` düğümleri kapalıdır."""
        edge = self._net.edge(first_edge)
        start = edge.v if edge.u in area.sources else edge.u
        if start in avoided:
            return None
        distance = {start: 0.0}
        via: dict[int, tuple[int, int]] = {}
        heap = [(0.0, start)]
        while heap:
            length, node = heapq.heappop(heap)
            if length > distance[node]:
                continue
            if node in area.targets:
                return self._path((first_edge, *_edges_back(via, node)), area)
            for index in self._net.incident(node):
                edge = self._net.edge(index)
                other = edge.other(node)
                candidate = length + edge.length_m
                if (
                    candidate < distance.get(other, math.inf)
                    and area.permits(other)
                    and other not in avoided
                ):
                    distance[other] = candidate
                    via[other] = (node, index)
                    heapq.heappush(heap, (candidate, other))
        return None

    def _path(self, edges: tuple[int, ...], area: RouteArea) -> ExitPath:
        first = self._net.edge(edges[0])
        node = first.u if first.u in area.sources else first.v
        nodes = []
        for index in edges:
            node = self._net.edge(index).other(node)
            nodes.append(node)
        return ExitPath(edges, tuple(nodes))

    def _order(self, path: ExitPath) -> tuple[float, tuple[int, ...]]:
        """Kısadan uzuna; eşit uzunlukta sıra kenar numarasıyla sabitlenir."""
        return sum(self._net.edge(edge).length_m for edge in path.edges), path.edges


def _edges_back(via: dict[int, tuple[int, int]], node: int) -> tuple[int, ...]:
    edges = []
    while node in via:
        node, edge = via[node]
        edges.append(edge)
    return tuple(reversed(edges))
