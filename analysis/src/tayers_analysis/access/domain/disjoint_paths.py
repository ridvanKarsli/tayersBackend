"""Toplam uzunluğu en küçük k düğüm-ayrık yol (en küçük maliyetli akış).

Yollar tek tek eklenir; yeni yol, daha önce bulunanların bir parçasını geri alabilir. Böylece önce
seçilen kısa yol ötekilerin tek geçidini kapatamaz ve k ayrık yol varsa hepsi bulunur (Suurballe ve
Bhandari'nin yöntemi).

Her kavşağın varış ve ayrılış olmak üzere iki durumu vardır; ikisi arasından bir kez geçilebilir.
Geri alınan kenarın maliyeti eksidir; düğüm potansiyelleri maliyetleri eksi olmaktan çıkarır ve
Dijkstra kullanılabilir. Uzunluklar milimetreye yuvarlanır: tam sayıyla hesap kesindir, eşitlik
her makinede aynı bozulur.
"""

from __future__ import annotations

import heapq
import math
from collections import defaultdict
from collections.abc import Iterator

from tayers_analysis.access.domain.road_network import RoadNetwork
from tayers_analysis.access.domain.route_area import RouteArea

_ARRIVING, _LEAVING = 0, 1
_MILLIMETERS = 1000


def shortest_disjoint_paths(
    network: RoadNetwork, area: RouteArea, count: int
) -> list[tuple[int, ...]]:
    """Kaynaktan hedefe ``count`` ayrık yolun kenarları; o kadar yol yoksa ``ValueError``."""
    search = _Search(network, area)
    for found in range(count):
        if not search.add_path():
            raise ValueError(f"{count} ayrık yol istendi, {found} bulundu.")
    return search.paths()


class _Search:
    def __init__(self, network: RoadNetwork, area: RouteArea) -> None:
        self._net = network
        self._area = area
        self._tail: dict[int, int] = {}  # Seçilen kenar → yolun kenara girdiği uç.
        self._entry: dict[int, int] = {}  # Dolu kavşak → yolun kavşağa geldiği kenar.
        self._potential: defaultdict[int, int] = defaultdict(int)

    def add_path(self) -> bool:
        """Yol sayısını, toplam uzunluğu en az artırarak bir çoğaltır."""
        distance: dict[int, int] = {_state(s, _LEAVING): 0 for s in self._free_sources()}
        via: dict[int, tuple[int, int | None]] = {}
        heap = [(0, state) for state in distance]
        settled: dict[int, int] = {}
        while heap:
            length, state = heapq.heappop(heap)
            if state in settled:
                continue
            settled[state] = length
            node, side = divmod(state, 2)
            if side == _ARRIVING and node in self._area.targets:
                self._raise_potentials(settled, length)
                self._apply(state, via)
                return True
            base = length + self._potential[state]
            for following, cost, edge in self._steps(node, side):
                candidate = base + cost - self._potential[following]
                if candidate < distance.get(following, math.inf):
                    distance[following] = candidate
                    via[following] = (state, edge)
                    heapq.heappush(heap, (candidate, following))
        return False

    def paths(self) -> list[tuple[int, ...]]:
        leaving = {tail: edge for edge, tail in self._tail.items() if tail in self._entry}
        found = []
        for edge, tail in sorted(self._tail.items()):
            if tail not in self._area.sources:
                continue
            path = [edge]
            while (node := self._head(path[-1])) not in self._area.targets:
                path.append(leaving[node])
            found.append(tuple(path))
        return found

    def _steps(self, node: int, side: int) -> Iterator[tuple[int, int, int | None]]:
        """``(sonraki durum, maliyet, kenar)``; kenar yoksa kavşağın içinden geçilir."""
        if side == _ARRIVING:
            entry = self._entry.get(node)
            if entry is None:
                yield _state(node, _LEAVING), 0, None
            else:
                yield _state(self._tail[entry], _LEAVING), -self._cost(entry), entry
            return
        if node in self._entry:
            yield _state(node, _ARRIVING), 0, None
        for index in self._net.incident(node):
            other = self._net.edge(index).other(node)
            if index not in self._tail and self._area.permits(other):
                yield _state(other, _ARRIVING), self._cost(index), index

    def _free_sources(self) -> list[int]:
        sources = sorted(self._area.sources)
        if not self._area.one_exit_per_source:
            return sources
        taken = set(self._tail.values())
        return [source for source in sources if source not in taken]

    def _raise_potentials(self, settled: dict[int, int], length: int) -> None:
        for state, distance in settled.items():
            self._potential[state] += distance - length

    def _apply(self, state: int, via: dict[int, tuple[int, int | None]]) -> None:
        """Bulunan artırma yolunu işler: yeni kenarlar eklenir, geri alınanlar çıkarılır."""
        while state in via:
            previous, edge = via[state]
            node, side = divmod(previous, 2)
            if edge is not None and side == _LEAVING:
                self._tail[edge] = node
            elif edge is not None:
                del self._tail[edge]
            state = previous
        heads = ((self._head(edge), edge) for edge in self._tail)
        self._entry = {node: edge for node, edge in heads if node not in self._area.targets}

    def _head(self, edge: int) -> int:
        return self._net.edge(edge).other(self._tail[edge])

    def _cost(self, edge: int) -> int:
        return round(self._net.edge(edge).length_m * _MILLIMETERS)


def _state(node: int, side: int) -> int:
    return 2 * node + side
