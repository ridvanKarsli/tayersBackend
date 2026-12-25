"""İş kaydı: başarı, bekletme ve hata tek yerden, hatayı yutmadan yazılır."""

import pytest

from tayers_analysis.shared.application.errors import InputDataError, PublishHeldError
from tayers_analysis.shared.application.job_run import recorded_run
from tests.fakes import JobLogSpy


def test_success_records_the_province_and_the_item_count() -> None:
    log = JobLogSpy()
    with recorded_run(log, "is", "Muğla") as run:
        run.items = 3
    assert log.calls == [("start", "is", "Muğla"), ("succeed", 3)]


def test_held_result_is_recorded_and_raised() -> None:
    log = JobLogSpy()
    with pytest.raises(PublishHeldError), recorded_run(log, "is", "Muğla"):
        raise PublishHeldError(["sınıf değişimi %12"])
    assert log.calls[-1] == ("hold", "Kalite kapısı: sınıf değişimi %12")


def test_expected_failure_is_recorded_with_its_message() -> None:
    log = JobLogSpy()
    with pytest.raises(InputDataError), recorded_run(log, "is"):
        raise InputDataError("bozuk dosya")
    assert log.calls[-1] == ("fail", "bozuk dosya")


def test_unexpected_failure_is_recorded_with_its_stack_trace() -> None:
    # "KeyError: 5" tek başına nerede olduğunu söylemez.
    log = JobLogSpy()

    def lookup() -> None:
        {}[5]

    with pytest.raises(KeyError), recorded_run(log, "is"):
        lookup()

    result, text = log.calls[-1]
    assert result == "fail"
    assert "in lookup" in str(text)
    assert str(text).endswith("KeyError: 5")
