"""Verify the Hart state machine's cycle boundaries with an L1 and the snooping bus.

Tests that check rows of the state table (docs/architecture.md §3.1) name
them in their docstring. x1 holds DMEM_BASE; every instruction takes 1 base cycle unless
the test changes instruction_cycles.
"""

import pytest

from rvcoh.checker import CoherenceViolation
from rvcoh.config import INSTRUCTION_CYCLES, Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.system import System

LW_X5 = 0x0000A283  # lw   x5, 0(x1)
SW_X5 = 0x0050A023  # sw   x5, 0(x1)
ADDI_X5_1 = 0x00100293  # addi x5, zero, 1
ADDI_X6_2 = 0x00200313  # addi x6, zero, 2
ECALL = 0x00000073


def make_system(words, latency=3, cores=1, memory_size="1KiB", data=b""):
    """Build a cached System; DMEM data goes in the image so the Checker sees it."""
    config = Config.from_mapping(
        {
            "system": {"num_cores": cores},
            "imem": {"size": "2^6"},
            "dmem": {"size": memory_size, "stack_size": "2^4", "latency": latency},
        }
    )
    code = b"".join(word.to_bytes(4, "little") for word in words)
    segments = (ELFSegment(0, len(code), 5, code), ELFSegment(DMEM_BASE, len(data), 6, data))
    image = ELFImage(0, segments, {})
    system = System(config, image)
    for hart in system.harts:
        hart.write_reg(1, DMEM_BASE)
    return system


@pytest.mark.parametrize("duration", [1, 2, 5])
def test_alu_commits_only_after_its_own_cycles(duration):
    """Rows IDLE, EXECUTE (countdown) and EXECUTE (not a load/store)."""
    system = make_system([ADDI_X5_1, ADDI_X6_2])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = duration
    assert system.run(0) == 0 and system.cycle == 0 and hart.state == "IDLE"
    for _ in range(duration - 1):
        system.step()
        assert hart.state == "EXECUTE" and hart.pc == 0 and hart.read_reg(5) == 0
    system.step()
    assert system.cycle == duration and hart.pc == 4 and hart.read_reg(5) == 1
    assert hart.read_reg(6) == 0 and hart.pending_result is None and hart.state == "IDLE"
    assert INSTRUCTION_CYCLES["ADDI"] == 1


@pytest.mark.parametrize("latency", [1, 3, 20])
@pytest.mark.parametrize("memory_size", ["1KiB", "4KiB"])
@pytest.mark.parametrize(
    "funct3, expected", [(0, 0xFFFFFF80), (1, 0xFFFF8080), (2, 0x80808080), (4, 128), (5, 0x8080)]
)
def test_load_miss_waits_then_extends_and_writes_back(latency, memory_size, funct3, expected):
    """Rows EXECUTE (MISS), WAIT_BUS (not done) and WAIT_BUS (done)."""
    word = (1 << 15) | (funct3 << 12) | (5 << 7) | 0x03
    data = (0x80808080).to_bytes(4, "little")
    system = make_system([word, 0x00100313], latency, memory_size=memory_size, data=data)
    hart = system.harts[0]
    system.step()
    request = hart.pending_request
    assert request.ready_cycle == 1 + latency and hart.state == "WAIT_BUS" and hart.stalled
    for _ in range(latency - 1):
        system.step()
        assert hart.pending_request is request and hart.state == "WAIT_BUS"
        assert hart.pc == 0 and hart.read_reg(5) == 0
    system.step()  # the bus completes, and the Hart accesses its L1 again in the same cycle
    assert request.done and hart.pending_request is None and hart.state == "IDLE"
    assert hart.read_reg(5) == expected and hart.pc == 4 and hart.read_reg(6) == 0
    system.step()
    assert hart.read_reg(6) == 1


@pytest.mark.parametrize("funct3, size", [(0, 1), (1, 2), (2, 4)])
def test_store_becomes_visible_only_when_it_retires(funct3, size):
    word = (5 << 20) | (1 << 15) | (funct3 << 12) | 0x23
    system = make_system([word])
    hart = system.harts[0]
    hart.write_reg(5, 0xAABBCCDD)
    assert system.run(3) == 3
    assert system.debug_read(DMEM_BASE, 4) == 0 and hart.pc == 0
    system.step()
    assert system.debug_read(DMEM_BASE, 4) == 0xAABBCCDD & ((1 << (8 * size)) - 1)
    assert hart.pc == 4 and hart.state == "IDLE"


def test_failed_post_bus_load_keeps_request_until_retirement():
    system = make_system([LW_X5], latency=1)
    hart = system.harts[0]
    system.step()
    request = hart.pending_request
    system.checker.record_store(DMEM_BASE, 4, 1)

    for _ in range(2):
        with pytest.raises(CoherenceViolation, match="last write was 0x00000001"):
            system.step()
        assert request.done and hart.pending_request is request
        assert hart.state == "WAIT_BUS" and hart.pc == 0

    system.checker.record_store(DMEM_BASE, 4, 0)
    system.step()
    assert hart.state == "IDLE" and hart.pc == 4 and hart.pending_request is None


def test_l1_is_accessed_once_after_the_base_cycles():
    system = make_system([LW_X5], latency=3)
    hart = system.harts[0]
    hart.instruction_cycles["LW"] = 2
    system.step()
    assert hart.state == "EXECUTE" and hart.pending_request is None
    system.step()  # last base cycle: the L1 misses and the bus is selected at once
    assert hart.state == "WAIT_BUS" and hart.pending_request.ready_cycle == 5
    assert system.run(2) == 2 and hart.pc == 0
    system.step()
    assert system.cycle == 5 and hart.pc == 4


def test_hit_retires_in_the_same_tick():
    """Row EXECUTE (HIT): no bus request, the Hart goes straight back to IDLE."""
    system = make_system([LW_X5, LW_X5], latency=3)
    hart = system.harts[0]
    system.run(4)  # first load: miss, 3 cycles on the bus, retire in cycle 4
    assert hart.pc == 4
    system.step()
    assert hart.pc == 8 and hart.state == "IDLE" and hart.pending_request is None


def test_other_hart_can_exit_while_one_waits_and_run_resumes():
    system = make_system([LW_X5, ECALL], latency=3, cores=2)
    first, second = system.harts
    for hart in system.harts:
        hart.write_reg(17, 93)
        hart.write_reg(10, 0)
    second.pc = 4
    assert system.run(2) == 2
    assert second.state == "EXITED" and first.state == "WAIT_BUS" and not system.finished
    request = first.pending_request
    assert system.run(100) == 3
    assert system.cycle == 5 and system.finished and request.done
    assert system.run(100) == 0 and system.cycle == 5


@pytest.mark.parametrize("word", [LW_X5, SW_X5])
@pytest.mark.parametrize("offset, error", [(1, ValueError), (1024, IndexError)])
def test_bad_access_does_not_queue_or_write_back(word, offset, error):
    system = make_system([word])
    hart = system.harts[0]
    hart.write_reg(1, DMEM_BASE + offset)
    for _ in range(2):  # the error stays in EXECUTE; the next tick tries the access again
        with pytest.raises(error, match=f"Hart 0, PC=0x00000000: .*0x{DMEM_BASE + offset:08x}"):
            system.step()
        assert hart.pc == 0 and hart.read_reg(5) == 0 and hart.state == "EXECUTE"
        assert hart.pending_request is None and system.bus.queue == [None]


def test_reset_is_refused_while_waiting_for_the_bus():
    """D081: a waiting request is already counted, so reset() raises and changes nothing."""
    system = make_system([SW_X5, ECALL], cores=2)
    for hart in system.harts:
        hart.write_reg(5, 42)
        hart.write_reg(10, 0)  # exit code
        hart.write_reg(17, 93)  # exit syscall
    system.step()  # both miss: Hart 0 is selected, Hart 1 waits in the queue
    first, second = system.harts
    active, queued = first.pending_request, second.pending_request
    assert system.bus.active is active and system.bus.queue[1] is queued
    queued_at = system.stats.queued_at[:]
    selected_at = system.stats.selected_at[:]
    stats = system.stats.to_dict()
    for hart in system.harts:
        request = hart.pending_request
        result = hart.pending_result
        registers = hart.regs[:]
        message = f"Hart {hart.hart_id}, PC=0x00000000: cannot reset while waiting for the bus"
        with pytest.raises(RuntimeError, match=message):
            hart.reset(4, system.dmem.end_address, 2)
        assert hart.state == "WAIT_BUS" and hart.pending_request is request
        assert hart.pc == 0 and hart.regs == registers and hart.pending_result is result
    assert system.bus.active is active and system.bus.queue[1] is queued
    assert system.stats.queued_at == queued_at and system.stats.selected_at == selected_at
    assert system.stats.to_dict() == stats
    system.run(100)  # the run goes on as if reset() was never called
    assert system.finished and not system.failed and system.debug_read(DMEM_BASE, 4) == 42
    assert system.stats.check_consistency() == []
    first.reset(4, system.dmem.end_address, 2)  # nothing in flight any more: allowed
    assert first.state == "IDLE" and first.pc == 4


def test_timed_and_functional_steps_cannot_mix_mid_instruction():
    system = make_system([ADDI_X5_1])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = 2
    system.step()
    with pytest.raises(ValueError, match="functional step"):
        hart.step()
    system.step()
    assert hart.pc == 4


@pytest.mark.parametrize("duration", [0, -1, True, 1.5])
def test_invalid_stub_duration_fails_before_execution(duration):
    system = make_system([ADDI_X5_1])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = duration
    with pytest.raises(ValueError, match="positive integer"):
        system.step()
    assert hart.pending_result is None and hart.state == "IDLE"
    assert hart.pc == 0 and hart.read_reg(5) == 0


def test_same_opcode_instructions_have_independent_durations():
    system = make_system([ADDI_X5_1, 0x0022E313])  # addi x5, zero, 1; ori x6, x5, 2
    hart = system.harts[0]
    hart.instruction_cycles["ORI"] = 3
    system.step()
    assert hart.pc == 4 and hart.read_reg(5) == 1
    system.run(2)
    assert hart.pc == 4 and hart.read_reg(6) == 0
    system.step()
    assert system.cycle == 4 and hart.pc == 8 and hart.read_reg(6) == 3


@pytest.mark.parametrize("word, op, pc", [(0x008002EF, "JAL", 8), (ECALL, "ECALL", 0)])
def test_jump_and_exit_commit_only_at_end(word, op, pc):
    """Row EXECUTE (not a load/store) going to IDLE or, for ECALL exit, EXITED."""
    system = make_system([word, 0x00000013, 0x00000013])
    hart = system.harts[0]
    hart.write_reg(17, 93)
    hart.instruction_cycles[op] = 3
    system.run(2)
    assert hart.pc == 0 and hart.read_reg(5) == 0 and hart.state == "EXECUTE"
    system.step()
    assert hart.pc == pc
    assert hart.state == ("EXITED" if op == "ECALL" else "IDLE")
    assert hart.read_reg(5) == (4 if op == "JAL" else 0)


def test_exited_hart_stays_exited():
    """Row EXITED: further ticks do nothing."""
    system = make_system([ECALL])
    hart = system.harts[0]
    hart.write_reg(17, 93)
    system.step()
    assert hart.state == "EXITED"
    assert hart.tick(2) is None and hart.state == "EXITED" and hart.pc == 0


def test_reset_discards_partial_alu_execution():
    system = make_system([ADDI_X5_1, ADDI_X6_2])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = 3
    system.step()
    hart.reset(4, system.dmem.end_address, 1)
    assert hart.pending_result is None and hart.remaining_cycles == 0 and hart.state == "IDLE"
    system.run(3)
    assert hart.read_reg(5) == 0 and hart.read_reg(6) == 2


def test_state_and_pending_fields_are_visible_every_cycle():
    """The UI and tests read where an instruction is from these fields alone."""
    system = make_system([LW_X5, 0x00100313], latency=2, data=(42).to_bytes(4, "little"))
    hart = system.harts[0]
    hart.instruction_cycles["LW"] = 3
    for remaining in (2, 1):
        system.step()
        assert hart.state == "EXECUTE" and hart.remaining_cycles == remaining
        assert hart.pending_result.instruction.op == "LW"
        assert hart.pending_result.address == DMEM_BASE and hart.pending_request is None
        assert hart.pc == 0 and hart.read_reg(5) == 0
    system.step()
    request = hart.pending_request
    assert hart.state == "WAIT_BUS" and hart.remaining_cycles == 0 and request.ready_cycle == 5
    system.step()
    assert hart.pending_request is request and not request.done and hart.pc == 0
    system.step()
    assert request.done and hart.pending_result is None and hart.pending_request is None
    assert hart.state == "IDLE" and hart.pc == 4
    assert hart.read_reg(5) == 42 and hart.read_reg(6) == 0
    system.step()
    assert hart.read_reg(6) == 1


@pytest.mark.parametrize("word, op, cycles", [(ADDI_X5_1, "ADDI", 1), (LW_X5, "LW", 2)])
def test_tick_returns_instruction_only_when_it_retires(word, op, cycles):
    system = make_system([word], latency=1)
    hart = system.harts[0]
    for cycle in range(1, cycles + 1):
        system.bus.complete(cycle)  # the order of System.step() (§3.1)
        completed = hart.tick(cycle)
        system.bus.select(cycle)
        if cycle < cycles:
            assert completed is None
        else:
            assert completed.op == op and hart.pc == 4
            assert hart.pending_result is None and hart.pending_request is None


def test_error_does_not_silently_skip_next_attempt():
    system = make_system([0xFFFFFFFF])
    hart = system.harts[0]
    with pytest.raises(ValueError, match="unsupported"):
        system.step()
    assert hart.pending_result is None and hart.pc == 0 and hart.state == "IDLE"
    system.imem.write(0, ADDI_X5_1, 4)
    system.step()
    assert system.cycle == 2 and hart.pc == 4 and hart.read_reg(5) == 1
