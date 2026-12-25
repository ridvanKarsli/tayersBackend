"""Yol ağı üzerinde mekânsal sorgular (``NetworkGeometry`` portu, shapely STRtree).

Mesafeler, ağın ortalama enleminde metreye çevrilmiş eşdikdörtgen izdüşümde ölçülür; 30 km'lik
alt graf ve 2 km'lik güvenli bölge mesafesi için hata %2'nin altındadır.
"""

from __future__ import annotations

import numpy as np
import shapely
from shapely import STRtree, wkt
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry

from tayers_analysis.access.application.ports import (
    NetworkGeometry,
    RoadData,
    SourceNodes,
    SourceOrigin,
)
from tayers_analysis.shared.application.errors import InputDataError
from tayers_analysis.shared.domain.geo import (
    METERS_PER_DEGREE,
    Coordinate,
    meters_per_lon_degree,
)


class ShapelyNetworkGeometry:
    def __init__(self, roads: RoadData, province_wkt: str) -> None:
        if not roads.coordinates:
            raise InputDataError("Yol ağı boş: kesitte grafa giren yol yok.")
        mean_latitude = sum(c.lat for c in roads.coordinates) / len(roads.coordinates)
        self._scale = np.array([meters_per_lon_degree(mean_latitude), METERS_PER_DEGREE])
        self._xy = np.array([(c.lon, c.lat) for c in roads.coordinates]) * self._scale
        self._nodes = STRtree(shapely.points(self._xy))
        self._roads = roads
        self._edge_tree: STRtree | None = None
        self._lands = shapely.get_parts(self._metric(wkt.loads(province_wkt)))

    def source_nodes(self, footprint_wkt: str, max_distance_m: float) -> SourceNodes:
        """Kaynak düğümler: alan içindekiler, yoksa alandan geçen kenarların uçları, yoksa en yakın.

        Üçüncü kademe ``max_distance_m`` içindeki en yakın düğüm(ler)dir. İkinci kademe:
        köyün içinden düğümsüz uzun bir yol geçiyorsa (OSM'de kavşak yok) çıkışlar o yolun iki
        yönünden sayılır; 1 km ötedeki rastgele bir kavşaktan değil.
        """
        area = self._metric(wkt.loads(footprint_wkt))
        inside = self._nodes.query(area, predicate="intersects")
        if len(inside):
            return SourceNodes(frozenset(int(i) for i in inside), SourceOrigin.INSIDE)
        crossing = self._edges().query(area, predicate="intersects")
        if len(crossing):
            edges = self._roads.network.edges
            ends = frozenset(node for i in crossing.tolist() for node in (edges[i].u, edges[i].v))
            return SourceNodes(ends, SourceOrigin.CROSSING)
        nearest = self.nearest_node(footprint_wkt, max_distance_m, frozenset())
        nodes = frozenset() if nearest is None else frozenset({nearest})
        return SourceNodes(nodes, SourceOrigin.NEAREST)

    def nearest_node(
        self, footprint_wkt: str, max_distance_m: float, excluded: frozenset[int]
    ) -> int | None:
        """Aynı kara parçasında, ``max_distance_m`` içinde, ``excluded`` dışındaki en yakın."""
        area = self._metric(wkt.loads(footprint_wkt))
        nearby = self._nodes.query(area, predicate="dwithin", distance=max_distance_m)
        candidates = np.array([i for i in nearby.tolist() if i not in excluded], dtype=np.int64)
        candidates = candidates[self._on_same_land(area, candidates)]
        if not len(candidates):
            return None
        distances = shapely.distance(area, shapely.points(self._xy[candidates]))
        return int(candidates[np.argmin(distances)])

    def _on_same_land(self, area: BaseGeometry, nodes: np.ndarray) -> np.ndarray:
        """Düğümler yerleşimin bulunduğu kara parçasında mı.

        Sınırın dışında kalan düğüm (komşu il ya da kıyının kaba çizimi) aynı karada sayılır;
        yalnızca ilin başka bir parçasında (karşı ada) olan düğüm elenir.
        """
        if len(self._lands) == 1 or not len(nodes):
            return np.ones(len(nodes), dtype=bool)
        home = int(np.argmin(shapely.distance(self._lands, area)))
        others = shapely.union_all(np.delete(self._lands, home))
        elsewhere: np.ndarray = shapely.intersects(others, shapely.points(self._xy[nodes]))
        return ~elsewhere

    def nodes_within(self, point: Coordinate, radius_m: float) -> dict[int, float]:
        center = np.array([point.lon, point.lat]) * self._scale
        indices = self._nodes.query(Point(center), predicate="dwithin", distance=radius_m)
        distances = np.hypot(*(self._xy[indices] - center).T)
        return dict(zip(indices.tolist(), distances.tolist(), strict=True))

    def crossing_roads(self, footprint_wkt: str, buffer_m: float, excluded: frozenset[str]) -> int:
        """Alanın tamponunun sınırını kesen, dışlanmayan sınıflardaki yol kenarı sayısı."""
        ring = self._metric(wkt.loads(footprint_wkt)).buffer(buffer_m).boundary
        hits = self._edges().query(ring, predicate="intersects")
        edges = self._roads.network.edges
        return sum(1 for i in hits.tolist() if edges[i].road_class not in excluded)

    def _edges(self) -> STRtree:
        if self._edge_tree is None:
            lines = [
                LineString([(c.lon * self._scale[0], c.lat * self._scale[1]) for c in line])
                for line in self._roads.geometries
            ]
            self._edge_tree = STRtree(lines)
        return self._edge_tree

    def _metric(self, geometry: BaseGeometry) -> BaseGeometry:
        scale = self._scale
        return shapely.transform(geometry, lambda coordinates: coordinates * scale)


class ShapelyNetworkGeometryFactory:
    def build(self, roads: RoadData, province_wkt: str) -> NetworkGeometry:
        return ShapelyNetworkGeometry(roads, province_wkt)
