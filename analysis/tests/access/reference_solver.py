"""Saf Python akış çözücüsü (Edmonds-Karp): hızlı çözücünün sonucu bununla karşılaştırılır."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator

from tayers_analysis.access.domain.flow import INFINITE, Capacity, Flow, FlowSpec
from tayers_analysis.access.domain.road_network import RoadNetwork

_SOURCE = -1
_SINK = -2


class PythonNetworkSolver:
    def __init__(self, network: RoadNetwork) -> None:
        self._net = network

    def max_flow(self, spec: FlowSpec, limit: int = INFINITE) -> Flow:
        return _Solver(self._net, spec).solve(limit)

    def connected(self, spec: FlowSpec) -> bool:
        seen = {s for s in spec.sources if s not in spec.blocked_nodes}
        queue = deque(seen)
        while queue:
            node = queue.popleft()
            if node in spec.targets:
                return True
            for index in self._net.incident(node):
                if index in spec.blocked_edges:
                    continue
                other = self._net.edge(index).other(node)
                if other not in seen and spec.permits(other):
                    seen.add(other)
                    queue.append(other)
        return False


class _Solver:
    def __init__(self, network: RoadNetwork, spec: FlowSpec) -> None:
        self._net = network
        self._spec = spec
        self._terminals = (spec.sources - spec.capped_sources) | spec.targets
        edge_arcs = 2 * len(network.edges)
        self._vertex_base = edge_arcs
        self._source_base = edge_arcs + network.node_count
        self._target_base = edge_arcs + 2 * network.node_count
        self._flow: dict[int, int] = {}

    def _f(self, arc: int) -> int:
        return self._flow.get(arc, 0)

    def _edge_capacity(self, index: int) -> int:
        if self._spec.capacity is Capacity.UNIT:
            return 1
        return self._net.edge(index).capacity_vph

    def _vertex_capacity(self, node: int) -> int:
        return 1 if self._spec.unit_vertices and node not in self._terminals else INFINITE

    def _residual(self, arc: int, direction: int) -> int:
        if direction < 0:
            return self._f(arc)
        if arc < self._vertex_base:
            return self._edge_capacity(arc // 2) - self._f(arc)
        if arc < self._source_base:
            return self._vertex_capacity(arc - self._vertex_base) - self._f(arc)
        return INFINITE - self._f(arc)

    def _residual_steps(self, state: int) -> Iterator[tuple[int, int, int]]:
        """``(sonraki durum, yay, +1 ileri / -1 geri)``; yalnızca artık kapasitesi olanlar."""
        if state == _SOURCE:
            return self._from_source()
        node, is_out = divmod(state, 2)
        return self._from_out(node) if is_out else self._from_in(node)

    def _from_source(self) -> Iterator[tuple[int, int, int]]:
        for node in sorted(self._spec.sources):
            if node not in self._spec.blocked_nodes:
                yield 2 * node, self._source_base + node, 1

    def _from_in(self, node: int) -> Iterator[tuple[int, int, int]]:
        vertex_arc = self._vertex_base + node
        if self._vertex_capacity(node) - self._f(vertex_arc) > 0:
            yield 2 * node + 1, vertex_arc, 1
        if node in self._spec.targets:
            yield _SINK, self._target_base + node, 1
        for index in self._net.incident(node):
            if index in self._spec.blocked_edges:
                continue
            edge = self._net.edge(index)
            arc = 2 * index + (0 if edge.v == node else 1)  # Bu düğüme giren yay.
            if self._f(arc) > 0:
                yield 2 * edge.other(node) + 1, arc, -1

    def _from_out(self, node: int) -> Iterator[tuple[int, int, int]]:
        vertex_arc = self._vertex_base + node
        if self._f(vertex_arc) > 0:
            yield 2 * node, vertex_arc, -1
        for index in self._net.incident(node):
            if index in self._spec.blocked_edges:
                continue
            edge = self._net.edge(index)
            other = edge.other(node)
            if not self._spec.permits(other):
                continue
            arc = 2 * index + (0 if edge.u == node else 1)  # Bu düğümden çıkan yay.
            if self._edge_capacity(index) - self._f(arc) > 0:
                yield 2 * other, arc, 1

    def solve(self, limit: int) -> Flow:
        value = 0
        while value < limit and (path := self._augmenting_path()) is not None:
            bottleneck = min(limit - value, *(self._residual(a, d) for a, d in path))
            for arc, direction in path:
                self._flow[arc] = self._f(arc) + direction * bottleneck
            value += bottleneck
        return self._result(value)

    def _augmenting_path(self) -> list[tuple[int, int]] | None:
        parents: dict[int, tuple[int, int, int]] = {}
        queue = deque([_SOURCE])
        seen = {_SOURCE}
        while queue:
            state = queue.popleft()
            for following, arc, direction in self._residual_steps(state):
                if following in seen:
                    continue
                seen.add(following)
                parents[following] = (state, arc, direction)
                if following == _SINK:
                    return _walk_back(parents)
                queue.append(following)
        return None

    def _result(self, value: int) -> Flow:
        edges: dict[int, int] = {}
        for arc, amount in self._flow.items():
            if arc < self._vertex_base:
                index, backwards = divmod(arc, 2)
                edges[index] = edges.get(index, 0) + (-amount if backwards else amount)
        return Flow(value, {k: v for k, v in edges.items() if v})


def _walk_back(parents: dict[int, tuple[int, int, int]]) -> list[tuple[int, int]]:
    path: list[tuple[int, int]] = []
    state = _SINK
    while state != _SOURCE:
        previous, arc, direction = parents[state]
        path.append((arc, direction))
        state = previous
    return path
