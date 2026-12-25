"""En ucuz atama (Macar algoritması, tam sayılı).

Eşleştirmenin basamaklı maliyetleri 10^70'i aşar. Kayan noktada bu büyüklükte küçük basamaklar
yuvarlanıp kaybolur ve son ölçütler (yer türü, uzaklık) hiç uygulanmaz; tam sayıda kaybolmaz.
"""

from __future__ import annotations

from collections.abc import Sequence

Costs = Sequence[Sequence[int]]


def cheapest_assignment(costs: Costs) -> list[int]:
    """Her satıra ayrı bir sütun, toplam maliyet en küçük (satır sayısı ≤ sütun sayısı).

    Kuhn-Munkres'in potansiyelli O(n²·m) biçimi. Gruplar küçüktür (aynı adı taşıyan birkaç kayıt
    ve aday); saf Python yeterlidir ve domain dış kütüphaneye bağımlı kalmaz.
    """
    state = _Potentials(costs)
    for row in range(1, len(costs) + 1):
        state.add_row(row)
    column_of = {row: column for column, row in enumerate(state.owner) if column and row}
    return [column_of[row] - 1 for row in range(1, len(costs) + 1)]


class _Potentials:
    """Satır ve sütun potansiyelleri ile sütun sahipleri (1 tabanlı; 0 boş demektir)."""

    def __init__(self, costs: Costs) -> None:
        columns = len(costs[0]) if costs else 0
        self._costs = costs
        self._u = [0] * (len(costs) + 1)
        self._v = [0] * (columns + 1)
        self.owner = [0] * (columns + 1)

    def add_row(self, row: int) -> None:
        self.owner[0] = row
        column = 0
        used: set[int] = set()
        slack: dict[int, int] = {}
        came_from: dict[int, int] = {}
        while self.owner[column]:
            used.add(column)
            slack.pop(column, None)
            current = self.owner[column]
            for j in range(1, len(self._v)):
                if j in used:
                    continue
                reduced = self._costs[current - 1][j - 1] - self._u[current] - self._v[j]
                if j not in slack or reduced < slack[j]:
                    slack[j], came_from[j] = reduced, column
            column = min(slack, key=slack.__getitem__)
            delta = slack[column]
            for j in used:
                self._u[self.owner[j]] += delta
                self._v[j] -= delta
            for j in slack:
                slack[j] -= delta
        while column:
            self.owner[column] = self.owner[came_from[column]]
            column = came_from[column]
