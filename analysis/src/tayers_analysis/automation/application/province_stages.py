"""İl başına aşamaları sırayla güncel tutmak (yangın ve yol işlerinin ortak çarkı).

Bir ilin aşamaları art arda biter, sonra öteki ile geçilir: çıkışları yenilenen ilin risk puanı da
hemen yenilenir. Güncel olmayan aşama kalite kapısıyla yeniden hesaplanır. Bir aşama bekletilirse
ya da hata verirse o ilin sonraki aşamaları bu turda atlanır; diğer iller sürer. Hatalar tur sonunda
birlikte bildirilir.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from tayers_analysis.automation.application.ports import Outcome, OutcomeKind, ProvinceStage
from tayers_analysis.shared.application.errors import PublishHeldError
from tayers_analysis.shared.domain.errors import TayersError


@dataclass(frozen=True, slots=True)
class NamedStage:
    """``follow_up``: yalnızca ilin önceki bir aşaması bu turda yenilendiyse çalışır."""

    label: str
    stage: ProvinceStage
    follow_up: bool = False


@dataclass
class StageRun:
    computed: list[str] = field(default_factory=list)  # "Muğla: eşleştirme" gibi
    held: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)


def run_stages(
    provinces: Sequence[str],
    stages: Sequence[NamedStage],
    *,
    approve: bool,
    progress: Callable[[str], None],
) -> StageRun:
    run = StageRun()
    for province in provinces:
        renewed = False
        for named in stages:
            if named.follow_up and not renewed:
                continue
            try:
                if named.stage.is_current(province):
                    continue
                progress(f"{province}: {named.label} yeniden hesaplanıyor")
                named.stage.execute(province, gated=not approve)
            except PublishHeldError as held:
                run.held.append(f"{province} {named.label} yayımlanmadı: {held}")
                break
            except TayersError as error:
                run.failures.append(f"{province} {named.label}: {error}")
                break
            run.computed.append(f"{province}: {named.label}")
            renewed = True
    return run


def stage_lines(run: StageRun) -> list[str]:
    lines = [f"Yeniden hesaplanan: {', '.join(run.computed)}"] if run.computed else []
    return [*lines, *run.held, *run.failures]


def outcome(items: int, lines: Sequence[str], *, held: bool) -> Outcome:
    """İşin sonucu: bekletilen varsa ``HELD``, iş yapıldıysa ``UPDATED``."""
    if held:
        return Outcome(OutcomeKind.HELD, items, tuple(lines))
    return Outcome(OutcomeKind.UPDATED if items else OutcomeKind.UNCHANGED, items, tuple(lines))


class ProvinceFailuresError(TayersError):
    """Bir ya da daha çok il hesaplanamadı (diğerleri yayımlandı)."""

    def __init__(self, lines: Sequence[str]) -> None:
        super().__init__(" | ".join(lines))
