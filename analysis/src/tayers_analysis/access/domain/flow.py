"""Yol ağında en büyük akış ve bağlantı soruları: problem tanımı ve çözücü sözleşmesi.

Yönsüz her kenar iki yönlü iki yay olarak modellenir. Düğüm kapasitesi için her düğüm iç ve dış
olarak ikiye bölünür (iç → dış yayı düğümün kapasitesidir). Aynı model üç soruyu yanıtlar:

* kenar-ayrık yol sayısı: kenar kapasitesi 1, düğüm kapasitesi sınırsız;
* düğüm-ayrık yol sayısı: kenar ve düğüm kapasitesi 1 (kaynak ve hedef düğümleri sınırsız);
* darboğaz kapasitesi: kenar kapasitesi araç/saat.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol

INFINITE = 1 << 30  # 32 bitlik tamsayıya sığar (hızlı çözücüler için).


class Capacity(Enum):
    """Kenar kapasitesi: birim (yol sayımı) ya da yolun araç/saat kapasitesi."""

    UNIT = "unit"
    ROAD = "road"


@dataclass(frozen=True, slots=True)
class FlowSpec:
    """Bir akış probleminin tanımı.

    ``allowed``: aramanın dolaşabileceği düğümler (ör. 30 km alt graf); kaynak ve hedefler her
    zaman dahildir. ``unit_vertices``: kaynak/hedef dışındaki düğümlerin kapasitesi 1'dir;
    ``capped_sources`` ise yerleşim alanının **dışındaki** kaynaklardır: birim kapasiteli
    kalırlar, yoksa dışarıdaki bir kavşağın her kolu ayrı "çıkış" sayılırdı.
    """

    sources: frozenset[int]
    targets: frozenset[int]
    allowed: frozenset[int]
    capacity: Capacity = Capacity.UNIT
    unit_vertices: bool = False
    blocked_edges: frozenset[int] = frozenset()
    blocked_nodes: frozenset[int] = frozenset()
    capped_sources: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        if self.sources & self.targets:
            raise ValueError("Kaynak ve hedef düğümleri ortak olamaz.")
        if not self.capped_sources <= self.sources:
            raise ValueError("capped_sources kaynakların alt kümesi olmalı.")

    def permits(self, node: int) -> bool:
        return node not in self.blocked_nodes and (
            node in self.allowed or node in self.sources or node in self.targets
        )


@dataclass(slots=True)
class Flow:
    """Akışın sonucu. ``edge_flow``: kenar başına net akış (``u → v`` yönü pozitif)."""

    value: int
    edge_flow: dict[int, int] = field(default_factory=dict)


class NetworkSolver(Protocol):
    """Yol ağı üzerinde akış ve bağlantı soruları."""

    def max_flow(self, spec: FlowSpec, limit: int = INFINITE) -> Flow:
        """En büyük akış; ``limit``e ulaşınca durabilir ("en az şu kadar mı?" sorusu)."""
        ...

    def connected(self, spec: FlowSpec) -> bool:
        """Engeller varken kaynaklardan bir hedefe yol var mı?"""
        ...
