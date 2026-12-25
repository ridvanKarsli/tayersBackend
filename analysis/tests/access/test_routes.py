"""Çizilen çıkış rotaları: sayı akışla aynı, rotalar ayrık, toplam uzunluk en kısa.

Ayrıklık ve uzunluk, motorun kullandığı koda değil kenar listesine bakan yardımcılarla denetlenir.
"""

import random
from collections.abc import Iterator, Sequence

import numpy as np
import pytest
from scipy.optimize import linprog

from tayers_analysis.access.domain.access import AccessAnalyzer, AccessProblem
from tayers_analysis.access.domain.disjoint_paths import shortest_disjoint_paths
from tayers_analysis.access.domain.road_network import RoadEdge, RoadNetwork
from tayers_analysis.access.domain.route_area import RouteArea
from tayers_analysis.access.domain.routes import ExitRouter
from tayers_analysis.access.infrastructure.scipy_solver import ScipyNetworkSolver
from tests.access.reference_solver import PythonNetworkSolver

Road = tuple[int, int, float]


def network(*roads: Road) -> RoadNetwork:
    edges = [
        RoadEdge(i, 100 + i, u, v, "primary", length, 1, True, 1000, False)
        for i, (u, v, length) in enumerate(roads)
    ]
    return RoadNetwork(range(max(max(u, v) for u, v, _ in roads) + 1), edges)


def area(
    net: RoadNetwork, sources: set[int], targets: set[int], *, outside: bool = False
) -> RouteArea:
    everywhere = frozenset(range(net.node_count))
    return RouteArea(frozenset(sources), frozenset(targets), everywhere, outside)


def visited(roads: Sequence[Road], path: Sequence[int], sources: set[int]) -> list[int]:
    """Yolun sırayla uğradığı düğümler; kenarlar uç uca eklenmiyorsa test düşer."""
    u, v, _ = roads[path[0]]
    nodes = [u if u in sources else v]
    for index in path:
        u, v, _ = roads[index]
        assert nodes[-1] in (u, v)
        nodes.append(v if nodes[-1] == u else u)
    return nodes


def assert_disjoint(
    roads: Sequence[Road], paths: Sequence[Sequence[int]], sources: set[int], targets: set[int]
) -> None:
    junctions: list[int] = []
    for path in paths:
        first, *middle, last = visited(roads, path, sources)
        assert first in sources
        assert last in targets
        assert not {*middle} & (sources | targets)
        junctions += middle
    assert len(junctions) == len(set(junctions))
    used = [edge for path in paths for edge in path]
    assert len(used) == len(set(used))


def every_path(
    roads: Sequence[Road], sources: set[int], targets: set[int]
) -> Iterator[tuple[int, ...]]:
    """Kaynaktan çıkıp ilk hedefte biten, kendini kesmeyen bütün yollar."""

    def extend(node: int, path: tuple[int, ...], seen: frozenset[int]) -> Iterator[tuple[int, ...]]:
        for index, (u, v, _) in enumerate(roads):
            if node not in (u, v):
                continue
            other = v if node == u else u
            if other in targets:
                yield (*path, index)
            elif other not in seen and other not in sources:
                yield from extend(other, (*path, index), seen | {other})

    for source in sources:
        yield from extend(source, (), frozenset())


def shortest_total(
    roads: Sequence[Road], sources: set[int], targets: set[int], count: int
) -> float | None:
    """Kaba kuvvet: ``count`` ayrık yolun olabilecek en küçük toplam uzunluğu."""
    options = []
    for path in every_path(roads, sources, targets):
        inner = {n for i in path for n in roads[i][:2]} - sources - targets
        options.append((sum(roads[i][2] for i in path), inner | {-1 - i for i in path}))
    best: float | None = None

    def choose(start: int, left: int, total: float, taken: set[int]) -> None:
        nonlocal best
        if left == 0:
            best = total if best is None else min(best, total)
            return
        for index in range(start, len(options)):
            length, marks = options[index]
            if (best is None or total + length < best) and not marks & taken:
                choose(index + 1, left - 1, total + length, taken | marks)

    choose(0, count, 0.0, set())
    return best


def random_roads(seed: int) -> tuple[list[Road], set[int], set[int]]:
    rng = random.Random(seed)
    count = rng.randint(6, 9)
    nodes = list(range(count))
    roads = [
        (u, v, float(rng.randint(1, 30)))
        for u in nodes
        for v in nodes[u + 1 :]
        if rng.random() < 0.42
    ]
    roads += [(u, v, float(rng.randint(1, 30))) for u, v, _ in roads if rng.random() < 0.1]
    roads.append((0, count - 1, 40.0))
    sources = set(nodes[: rng.randint(1, 2)])
    targets = set(nodes[count - rng.randint(1, 2) :])
    return roads, sources, targets


@pytest.mark.parametrize("seed", range(120))
def test_routes_on_random_networks(seed: int) -> None:
    roads, sources, targets = random_roads(seed)
    net = network(*roads)
    problem = AccessProblem(
        frozenset(sources), frozenset(targets), frozenset(range(net.node_count))
    )

    result = AccessAnalyzer(net, PythonNetworkSolver(net), 10).analyse(problem)
    fast = AccessAnalyzer(net, ScipyNetworkSolver(net), 10).analyse(problem)

    count = result.node_disjoint_exits
    assert fast.node_disjoint_exits == count
    for exits in (result.exits, fast.exits):
        assert len(exits) == count
        assert_disjoint(roads, [path.edges for path in exits], sources, targets)
        lengths = [sum(roads[i][2] for i in path.edges) for path in exits]
        assert lengths == sorted(lengths)
    assert shortest_total(roads, sources, targets, count + 1) is None  # daha çok ayrık yol yok


@pytest.mark.parametrize("seed", range(120))
def test_jointly_chosen_routes_have_the_shortest_total(seed: int) -> None:
    roads, sources, targets = random_roads(seed)
    net = network(*roads)
    limit = PythonNetworkSolver(net)
    problem = AccessProblem(
        frozenset(sources), frozenset(targets), frozenset(range(net.node_count))
    )
    count = AccessAnalyzer(net, limit, 10).analyse(problem).node_disjoint_exits

    for wanted in range(1, count + 1):
        paths = shortest_disjoint_paths(net, area(net, sources, targets), wanted)

        assert len(paths) == wanted
        assert_disjoint(roads, paths, sources, targets)
        total = sum(roads[i][2] for path in paths for i in path)
        assert total == shortest_total(roads, sources, targets, wanted)


def grid_roads(seed: int, side: int = 7) -> tuple[list[Road], set[int], set[int]]:
    """Kasaba benzeri ağ: ızgara sokaklar, yer yer eksik; köy ortada, güvenli kavşaklar kenarda."""
    rng = random.Random(seed)
    roads = []
    for row in range(side):
        for col in range(side):
            node = row * side + col
            neighbours = [node + 1] if col + 1 < side else []
            neighbours += [node + side] if row + 1 < side else []
            roads += [
                (node, n, float(rng.randint(1, 60))) for n in neighbours if rng.random() < 0.85
            ]
    middle = side * side // 2
    border = [n for n in range(side * side) if n % side in (0, side - 1) or n < side]
    return roads, {middle, middle + 1}, set(rng.sample(border, 6))


def shortest_total_by_linear_program(
    roads: Sequence[Road], sources: set[int], targets: set[int], count: int
) -> float:
    """Aynı problem doğrusal program olarak: her kavşaktan en çok bir birim akış geçer."""
    arcs = [(u, v, cost) for a, b, cost in roads for u, v in ((a, b), (b, a))]
    arcs = [(u, v, cost) for u, v, cost in arcs if v not in sources and u not in targets]
    junctions = sorted({n for u, v, _ in arcs for n in (u, v)} - sources - targets)
    conserve = np.array([[(v == n) - (u == n) for u, v, _ in arcs] for n in junctions], dtype=float)
    leaving = np.array([[u == n for u, _, _ in arcs] for n in junctions], dtype=float)
    supply = np.array([[u in sources for u, _, _ in arcs]], dtype=float)
    solution = linprog(
        [cost for *_, cost in arcs],
        A_ub=leaving,
        b_ub=np.ones(len(junctions)),
        A_eq=np.vstack([conserve, supply]),
        b_eq=[0.0] * len(junctions) + [float(count)],
        bounds=(0, 1),
    )
    assert solution.success
    return float(solution.fun)


@pytest.mark.parametrize("seed", range(25))
def test_jointly_chosen_routes_are_optimal_on_town_sized_networks(seed: int) -> None:
    roads, sources, targets = grid_roads(seed)
    net = network(*roads)
    problem = AccessProblem(
        frozenset(sources), frozenset(targets), frozenset(range(net.node_count))
    )
    count = AccessAnalyzer(net, ScipyNetworkSolver(net), 10).analyse(problem).node_disjoint_exits

    paths = shortest_disjoint_paths(net, area(net, sources, targets), count)

    assert_disjoint(roads, paths, sources, targets)
    total = sum(roads[i][2] for path in paths for i in path)
    assert total == pytest.approx(
        shortest_total_by_linear_program(roads, sources, targets, count), abs=1e-6
    )


def test_undoing_a_stretch_may_shorten_the_way_to_a_junction_already_reached() -> None:
    # Üçüncü yol, öncekinin uzun bir parçasını geri alarak daha önce uğranmış bir kavşağa daha kısa
    # varır. Potansiyeller güncellenmezse arama burada bozulur; rastgele ağlarda çok seyrektir.
    roads = [(0, 1, 3.0), (0, 2, 20.0), (0, 3, 20.0), (1, 2, 3.0), (1, 4, 3.0), (2, 4, 8.0)]
    roads += [(2, 5, 2.0), (3, 4, 2.0), (3, 5, 20.0), (3, 6, 1.0), (4, 5, 3.0), (4, 6, 8.0)]
    roads += [(5, 6, 3.0)]
    net = network(*roads)

    paths = shortest_disjoint_paths(net, area(net, {0}, {6}), 3)

    assert_disjoint(roads, paths, {0}, {6})
    assert sum(roads[i][2] for path in paths for i in path) == 60
    assert shortest_total(roads, {0}, {6}, 3) == 60


def test_second_exit_avoids_the_junctions_of_the_first() -> None:
    # 1'den ve 2'den hedefe en kısa yol 3 üzerinden; 2'nin ayrıca 4 üzerinden uzun bir yolu var.
    roads = [(0, 1, 1.0), (0, 2, 2.0), (1, 3, 1.0), (2, 3, 1.0), (3, 5, 1.0)]
    roads += [(2, 4, 5.0), (4, 5, 5.0)]
    net = network(*roads)

    routes = ExitRouter(net).routes(area(net, {0}, {5}), [0, 1], 2)

    assert [path.edges for path in routes] == [(0, 2, 4), (1, 5, 6)]
    assert routes[0].nodes == (1, 3, 5)


def test_short_route_does_not_close_the_only_passage_of_another() -> None:
    # Kısa çıkış (0-1-3-6) 3 numaralı kavşağı tutarsa 2'den çıkan yol hedefe varamaz. Birinci
    # yolun 4-5 üzerinden dolaşması gerekir: iki rota birlikte seçilir, hiçbir kavşak ortak değil.
    roads = [(0, 1, 1.0), (1, 3, 1.0), (3, 6, 1.0), (0, 2, 5.0), (2, 3, 5.0)]
    roads += [(1, 4, 4.0), (4, 5, 4.0), (5, 6, 4.0)]
    net = network(*roads)

    routes = ExitRouter(net).routes(area(net, {0}, {6}), [0, 3], 2)

    assert [path.edges for path in routes] == [(3, 4, 2), (0, 5, 6, 7)]
    assert_disjoint(roads, [path.edges for path in routes], {0}, {6})


def test_routes_may_end_in_the_same_safe_junction() -> None:
    net = network((0, 1, 1.0), (1, 3, 1.0), (0, 2, 1.0), (2, 3, 2.0), (0, 3, 9.0))

    routes = ExitRouter(net).routes(area(net, {0}, {3}), [0, 2, 4], 3)

    assert [path.nodes for path in routes] == [(1, 3), (2, 3), (3,)]


def test_flow_that_reenters_the_settlement_still_gives_the_counted_routes() -> None:
    # Akış 0-2-1-3-4 diye köye girip çıkmış: yerleşimden çıkan iki kenar var, çıkış bir tane.
    net = network((0, 2, 1.0), (2, 1, 1.0), (1, 3, 1.0), (3, 4, 1.0))

    routes = ExitRouter(net).routes(area(net, {0, 1}, {4}), [0, 2], 1)

    assert [path.edges for path in routes] == [(2, 3)]


def test_a_junction_outside_the_settlement_gives_one_exit() -> None:
    # 0 ve 1 yerleşim dışındaki iki uç; 1'in üç kolu var ama yalnız biri çıkış olabilir.
    roads = [(1, 2, 1.0), (1, 3, 2.0), (1, 4, 3.0), (0, 5, 9.0)]
    roads += [(2, 6, 1.0), (3, 6, 1.0), (4, 6, 1.0), (5, 6, 1.0)]
    net = network(*roads)
    outside = area(net, {0, 1}, {6}, outside=True)

    assert shortest_disjoint_paths(net, outside, 2) == [(0, 4), (3, 7)]
    with pytest.raises(ValueError, match="3 ayrık yol istendi, 2 bulundu"):
        shortest_disjoint_paths(net, outside, 3)


def test_equal_lengths_are_ordered_the_same_way_every_time() -> None:
    # 0, 8 ve 16 numaralı kaynaklardan hedefe üç eşit yol. Bu üç sayı kümede aynı yere düşer:
    # kümenin sırası kuruluş sırasına bağlıdır, seçilen rotalar bağlı olmamalı.
    net = network((0, 1, 1.0), (1, 4, 1.0), (8, 2, 1.0), (2, 4, 1.0), (16, 3, 1.0), (3, 4, 1.0))
    forward, backward = frozenset([0, 8, 16]), frozenset([16, 8, 0])
    assert list(forward) != list(backward)

    for sources in (forward, backward):
        wide = RouteArea(sources, frozenset({4}), frozenset(range(17)))

        assert shortest_disjoint_paths(net, wide, 2) == [(0, 1), (2, 3)]
        routes = ExitRouter(net).routes(wide, [4, 2, 0], 3)
        assert [path.edges for path in routes] == [(0, 1), (2, 3), (4, 5)]
