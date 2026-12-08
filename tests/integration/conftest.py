"""Build small instruction streams to exercise System's monitoring connections."""

import pytest

from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System


@pytest.fixture
def monitored_system():
    def build(programs, *, size=32, line_size=16, assoc=1, check=True, data=b"", jitter=0):
        config = Config.from_mapping(
            {
                "system": {"num_cores": len(programs), "check_invariants": check, "seed": 7},
                "imem": {"size": "1KiB"},
                "dmem": {"size": "1KiB", "stack_size": "2^6", "latency": 3},
                "l1d": {
                    "size": f"2^{size.bit_length() - 1}",
                    "line_size": f"2^{line_size.bit_length() - 1}",
                    "assoc": assoc,
                },
                "bus": {"c2c_latency": 2, "upgrade_latency": 1, "latency_jitter": jitter},
            }
        )
        segments = []
        for hart_id, words in enumerate(programs):
            code = b"".join(word.to_bytes(4, "little") for word in words)
            segments.append(ELFSegment(hart_id * 256, len(code), 5, code))
        segments.append(ELFSegment(DMEM_BASE, len(data), 6, data))
        system = System(config, ELFImage(0, tuple(segments), {}))
        for hart in system.harts:
            hart.pc = hart.hart_id * 256
            hart.write_reg(1, DMEM_BASE)
        return system

    return build
