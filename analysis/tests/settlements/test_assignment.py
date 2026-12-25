"""En ucuz atama: gerçek maliyet büyüklüklerinde kaba kuvvetle karşılaştırma."""

import itertools
import random

import pytest

from tayers_analysis.settlements.domain.assignment import cheapest_assignment


@pytest.mark.parametrize("seed", range(40))
@pytest.mark.parametrize("scale", [1, 10**72])
def test_cheapest_assignment_matches_brute_force(seed: int, scale: int) -> None:
    rng = random.Random(seed)
    rows, columns = rng.randint(1, 4), rng.randint(4, 6)
    # Üst basamaklar çoğunlukla eşittir; kararı 72 basamak aşağıdaki küçük farklar verir.
    costs = [
        [rng.randint(0, 1) * scale + rng.randint(0, 9) for _ in range(columns)] for _ in range(rows)
    ]

    assignment = cheapest_assignment(costs)

    assert len(set(assignment)) == rows
    assert sum(costs[row][column] for row, column in enumerate(assignment)) == min(
        sum(costs[row][column] for row, column in enumerate(columns_of))
        for columns_of in itertools.permutations(range(columns), rows)
    )


def test_nothing_to_assign() -> None:
    assert cheapest_assignment([]) == []
