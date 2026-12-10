"""Workloads in programs/workloads/ finish, check themselves and match the golden model."""

import pytest

from experiments.common import load_image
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
@pytest.mark.parametrize("line_size", ["2^4", "2^6"])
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
