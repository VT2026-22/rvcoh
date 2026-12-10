"""Workloads in programs/workloads/ finish, check themselves and match the golden model."""

import pytest

from experiments.common import load_image
from experiments.rq1_false_sharing import run as rq1_run
from experiments.rq2_protocols import run as rq2_run
from experiments.rq5_l1_capacity import run as rq5_run
from rvcoh.config import Config
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System, run_headless


def run_both(elf: str, params: dict, config: dict):
    """Run with L1 caches and with the golden model; return both Systems."""
    config = Config.from_mapping(config)
    image = load_image(elf, params)
    golden = System(config, image, use_cache=False)
    golden.run(1_000_000)
    return run_headless(config, image), golden


def assert_same_result(system, golden):
    assert system.finished and not system.failed
    assert golden.finished and not golden.failed
    assert system.stats.check_consistency() == []
    size = system.dmem.size
    assert system.debug_read(DMEM_BASE, size) == golden.debug_read(DMEM_BASE, size)


@pytest.mark.parametrize("padded", [0, 1])
@pytest.mark.parametrize("protocol", ["MSI", "MESI", "MOESI"])
@pytest.mark.parametrize("line_size", ["2^4", "2^5", "2^6"])
def test_false_sharing(padded, protocol, line_size):
    system, golden = run_both(
        "programs/workloads/false_sharing/main.elf",
        {"param_iterations": 20, "param_padded": padded},
        {
            "system": {"num_cores": 2, "protocol": protocol, "max_cycles": 100_000},
            "l1d": {"line_size": line_size},
        },
    )
    assert_same_result(system, golden)
    coherence_misses = system.stats.total("miss_coherence")
    assert (coherence_misses == 0) == bool(padded)  # only packed counters share a line


@pytest.mark.parametrize(("finished", "errors"), [(False, ""), (True, "bad counter")])
@pytest.mark.parametrize("runner", [rq1_run, rq2_run, rq5_run], ids=["rq1", "rq2", "rq5"])
def test_reports_failed_sweep_and_keeps_results(monkeypatch, tmp_path, finished, errors, runner):
    row = {"run_id": 0, "finished": finished, "cross_check_errors": errors}
    monkeypatch.setattr(runner, "run_sweep", lambda points, workers: ([row], [], []))
    monkeypatch.setattr(runner, "make_meta", lambda sweep: {})
    monkeypatch.setattr(runner, "OUT_DIR", tmp_path)

    assert runner.main() == 1
    assert (tmp_path / "runs.csv").is_file()


@pytest.mark.parametrize("assoc", [1, 2])
@pytest.mark.parametrize("size", ["2^8", "2^10"])
def test_capacity(assoc, size):
    system, golden = run_both(
        "programs/workloads/capacity/main.elf",
        {"param_elems": 16, "param_passes": 3},
        {
            "system": {"num_cores": 2, "protocol": "MESI", "max_cycles": 200_000},
            "l1d": {"size": size, "line_size": "2^4", "assoc": assoc},
        },
    )
    assert_same_result(system, golden)
    conflict_misses = system.stats.total("miss_conflict")
    assert (conflict_misses > 0) == (assoc == 1)  # a[i] and b[i] share a set


@pytest.mark.parametrize("protocol", ["MSI", "MESI", "MOESI"])
def test_private_rw(protocol):
    system, golden = run_both(
        "programs/workloads/private_rw/main.elf",
        {"param_elems": 32, "param_passes": 2},
        {"system": {"num_cores": 2, "protocol": protocol, "max_cycles": 200_000}},
    )
    assert_same_result(system, golden)
    upgrades = system.stats.bus.tx_BusUpgr
    assert (upgrades > 0) == (protocol == "MSI")  # E makes the write a hit


@pytest.mark.parametrize("protocol", ["MSI", "MESI", "MOESI"])
def test_producer_consumer(protocol):
    system, golden = run_both(
        "programs/workloads/producer_consumer/main.elf",
        {"param_words": 8, "param_rounds": 3},
        {"system": {"num_cores": 2, "protocol": protocol, "max_cycles": 200_000}},
    )
    assert_same_result(system, golden)
    snoop_writebacks = system.stats.total("writebacks_snoop")
    assert (snoop_writebacks == 0) == (protocol == "MOESI")  # O supplies without writing back
