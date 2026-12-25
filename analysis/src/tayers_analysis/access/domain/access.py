"""Çekirdek motor: bir yerleşimin güvenli bölgeye bağımsız çıkışları.

Afetten bağımsızdır; yalnızca yol grafını, kaynak düğümlerini (yerleşim) ve hedef düğümlerini
(güvenli bölge) bilir. Akış ve bağlantı soruları ``NetworkSolver`` portuyla sorulur.

* **Kenar-ayrık / düğüm-ayrık çıkış sayısı**: birim kapasiteli en büyük akış. Sınıflama düğüm-ayrık
  sayıyla yapılır; tek bir kavşak kapanınca ondan geçen bütün yollar birlikte kapanır.
* **Kritik kesit**: tek çıkış varsa, kapanınca bağlantıyı tümüyle koparan kenarlar (köprü) ve
  kavşaklar (eklem noktası).
* **Darboğaz**: kenar kapasitesi araç/saat olan en büyük akış.
* **Rotalar**: çıkışların haritada çizilen yolları (bkz. ``access.domain.routes``).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from tayers_analysis.access.domain.flow import Capacity, Flow, FlowSpec, NetworkSolver
from tayers_analysis.access.domain.road_network import RoadNetwork
from tayers_analysis.access.domain.route_area import RouteArea
from tayers_analysis.access.domain.routes import ExitPath, ExitRouter


@dataclass(frozen=True, slots=True)
class AccessResult:
    """Bir yerleşimin erişim ölçütleri (kenar ve düğüm indeksleriyle); çıkışlar kısadan uzuna."""

    edge_disjoint_exits: int
    node_disjoint_exits: int
    exits: tuple[ExitPath, ...]
    critical_edges: tuple[int, ...]
    critical_nodes: tuple[int, ...]
    bottleneck_capacity_vph: int


@dataclass(frozen=True, slots=True)
class AccessProblem:
    """Kaynaklar (yerleşim düğümleri), hedefler (güvenli bölge) ve aranacak alan."""

    sources: frozenset[int]
    targets: frozenset[int]
    allowed: frozenset[int]
    sources_outside: bool = False  # Kaynaklar yerleşim alanının dışında: birim kapasite.

    def __post_init__(self) -> None:
        if not self.sources:
            raise ValueError("En az bir kaynak düğümü gerekir.")

    def spec(self) -> FlowSpec:
        return FlowSpec(
            self.sources,
            self.targets - self.sources,
            self.allowed,
            capped_sources=self.sources if self.sources_outside else frozenset(),
        )


class AccessAnalyzer:
    """Yol grafı üzerinde erişim ölçütlerini hesaplar (G/Ç yapmaz).

    ``max_counted_exits``: Çıkış sayıları bu değerde kesilir ("en az bu kadar"). Sınıflama 1-4
    çıkışla ilgilenir; kent merkezlerinde onlarca çıkışı kanıtlamak hesabı çok uzatır.
    """

    def __init__(self, network: RoadNetwork, solver: NetworkSolver, max_counted_exits: int) -> None:
        if max_counted_exits < 1:
            raise ValueError("max_counted_exits en az 1 olmalı.")
        self._net = network
        self._solver = solver
        self._router = ExitRouter(network)
        self._limit = max_counted_exits

    def analyse(self, problem: AccessProblem) -> AccessResult:
        """Tüm ölçütler. Hedef yoksa ya da ulaşılamıyorsa çıkış sayıları 0'dır."""
        spec = problem.spec()
        edge_disjoint = self._solver.max_flow(spec, self._limit).value
        node_flow = self._solver.max_flow(replace(spec, unit_vertices=True), self._limit)
        if node_flow.value == 0:
            return AccessResult(edge_disjoint, 0, (), (), (), 0)
        area = RouteArea(spec.sources, spec.targets, spec.allowed, problem.sources_outside)
        exits = self._router.routes(
            area, self._first_edges(node_flow, spec.sources), node_flow.value
        )
        return AccessResult(
            edge_disjoint_exits=edge_disjoint,
            node_disjoint_exits=node_flow.value,
            exits=exits,
            critical_edges=self._critical_edges(spec, exits[0]) if edge_disjoint == 1 else (),
            critical_nodes=self._critical_nodes(spec, exits[0]) if node_flow.value == 1 else (),
            bottleneck_capacity_vph=self._solver.max_flow(
                replace(spec, capacity=Capacity.ROAD)
            ).value,
        )

    def _first_edges(self, flow: Flow, sources: frozenset[int]) -> list[int]:
        """Akışın yerleşimden dışarı çıktığı kenarlar."""
        found = []
        for index, amount in sorted(flow.edge_flow.items()):
            edge = self._net.edge(index)
            tail, head = (edge.u, edge.v) if amount > 0 else (edge.v, edge.u)
            if tail in sources and head not in sources:
                found.append(index)
        return found

    def _critical_nodes(self, spec: FlowSpec, path: ExitPath) -> tuple[int, ...]:
        terminals = spec.sources | spec.targets
        return tuple(
            node
            for node in path.nodes
            if node not in terminals
            and not self._solver.connected(replace(spec, blocked_nodes=frozenset({node})))
        )

    def _critical_edges(self, spec: FlowSpec, path: ExitPath) -> tuple[int, ...]:
        return tuple(
            edge
            for edge in path.edges
            if not self._solver.connected(replace(spec, blocked_edges=frozenset({edge})))
        )
