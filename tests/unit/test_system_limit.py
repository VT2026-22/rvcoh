"""The configured execution limit applies across run chunks and direct cycle steps."""

from pathlib import Path

import pytest

from rvcoh.__main__ import main
from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFLoader, ELFSegment
from rvcoh.system import System

EXIT = [0x00000513, 0x05D00893, 0x73]
SPIN = [0x6F]


def make_system(words, limit, use_cache=True, cores=1):
    config = Config.from_mapping({"system": {"num_cores": cores, "max_cycles": limit}})
    code = b"".join(word.to_bytes(4, "little") for word in words)
    return System(
        config, ELFImage(0, (ELFSegment(0, len(code), 5, code),), {}), use_cache=use_cache
    )


@pytest.mark.parametrize("use_cache", [True, False])
def test_limit_is_global_across_chunks_and_cannot_be_bypassed_by_step(use_cache):
    system = make_system(SPIN, 5, use_cache)
    assert system.run(0) == 0 and system.run(3) == 3
    assert system.run(1) == 1 and system.cycle == 4
    with pytest.raises(TimeoutError, match="cycle 5: system.max_cycles=5.*Hart 0 PC=0x00000000"):
        system.run(10)
    assert system.cycle == 5 and not system.finished
    for resume in (system.step, lambda: system.run(1)):
        with pytest.raises(TimeoutError):
            resume()
        assert system.cycle == 5
    if use_cache:
        assert system.stats.cycles == system.stats.harts[0].instructions == 5
        assert system.stats.check_consistency() == []


@pytest.mark.parametrize("use_cache", [True, False])
@pytest.mark.parametrize("limit", [3, 4])
def test_exit_on_or_before_the_last_cycle_is_allowed(use_cache, limit):
    system = make_system(EXIT, limit, use_cache)
    assert system.run(100) == 3
    assert system.finished and not system.failed
    assert system.run(100) == 0


@pytest.mark.parametrize("use_cache", [True, False])
def test_finished_run_does_not_step_past_the_limit(use_cache):
    system = make_system(EXIT, 3, use_cache)
    assert system.run(100) == 3 and system.finished
    for _ in range(2):
        system.step()  # D061: no cycle runs after the limit, finished or not
    assert system.cycle == 3
    if use_cache:
        assert system.stats.cycles == 3


@pytest.mark.parametrize("use_cache", [True, False])
@pytest.mark.parametrize(("limit", "expected"), [(None, 5), (4, 4)])
def test_finished_run_can_step_until_the_limit(use_cache, limit, expected):
    system = make_system(EXIT, limit, use_cache)
    assert system.run(100) == 3
    system.step()
    assert system.cycle == 4
    system.step()
    assert system.cycle == expected
    if use_cache:
        assert system.stats.cycles == expected


def test_timeout_reports_only_harts_that_have_not_exited():
    system = make_system([*EXIT, *SPIN], 3, cores=2)
    system.harts[1].pc = 12
    with pytest.raises(TimeoutError) as error:
        system.run(3)
    assert "Hart 1 PC=0x0000000c" in str(error.value)
    assert "Hart 0" not in str(error.value)
    assert system.harts[0].exited and not system.harts[1].exited


def test_timeout_preserves_in_flight_transaction_and_partial_busy_time():
    system = make_system([0x00012283, *EXIT], 3)  # lw x5, 0(sp)
    system.harts[0].write_reg(2, system.dmem.base_address)
    with pytest.raises(TimeoutError):
        system.run(100)
    assert system.bus.active is system.harts[0].pending_request
    assert system.harts[0].stalled and not system.bus.active.done
    assert system.stats.cycles == 3 and system.stats.bus.busy_cycles == 2
    assert system.stats.harts[0].instructions == 0
    assert system.stats.check_consistency() == []


def test_instruction_error_at_limit_is_not_replaced_by_timeout():
    system = make_system([0x00100073], 1)
    with pytest.raises(RuntimeError, match="EBREAK"):
        system.run(10)
    assert system.stats.cycles == system.cycle == 1


def test_default_limit():
    assert Config().system.max_cycles is None
    assert Config.from_mapping({}).system.max_cycles is None


@pytest.mark.parametrize(("setting", "expected"), [("null", None), ("7", 7)])
def test_yaml_cycle_limit(tmp_path, setting, expected):
    path = tmp_path / "config.yaml"
    path.write_text(f"system:\n  max_cycles: {setting}\n", encoding="utf-8")
    assert Config.from_yaml(path).system.max_cycles == expected


@pytest.mark.parametrize("use_cache", [True, False])
def test_none_disables_the_global_limit(use_cache):
    system = make_system(SPIN, None, use_cache)
    assert system.run(10) == 10
    assert system.run(10) == 10
    system.step()
    assert system.cycle == 21 and not system.finished


@pytest.mark.parametrize(
    ("value", "error"),
    [(0, ValueError), (-1, ValueError), (True, TypeError), (1.5, TypeError), ("100", TypeError)],
)
def test_invalid_limit_is_rejected(value, error):
    with pytest.raises(error, match="system.max_cycles"):
        make_system(SPIN, value)


def test_cli_reports_configured_timeout(monkeypatch, capsys):
    system = make_system(SPIN, 2)
    path = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts/main.elf"
    monkeypatch.setattr(ELFLoader, "parse", lambda self: system.image)
    monkeypatch.setattr("rvcoh.__main__.System", lambda config, image: system)
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", str(path), "--steps", "100"])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    output = capsys.readouterr()
    assert "system.max_cycles=2" in output.err
    assert "Program exited" not in output.out
