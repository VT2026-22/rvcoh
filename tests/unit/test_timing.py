"""Verify exact cycle boundaries with direct DMEM and no cache or bus."""

import pytest

from rvcoh.config import STUB_INSTRUCTION_CYCLES, Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE, DataMemory
from rvcoh.system import System


def make_system(words, latency=3, cores=1, memory_size="2^6"):
    config = Config.from_mapping(
        {
            "system": {"num_cores": cores},
            "imem": {"size": "2^6"},
            "dmem": {"size": memory_size, "stack_size": "2^4", "latency": latency},
        }
    )
    data = b"".join(word.to_bytes(4, "little") for word in words)
    image = ELFImage(0, (ELFSegment(0, len(data), 5, data),), {})
    system = System(config, image, use_cache=False)
    for hart in system.harts:
        hart.write_reg(1, DMEM_BASE)
    return system


@pytest.mark.parametrize("duration", [1, 2, 5])
def test_alu_commits_only_after_its_own_cycles(duration):
    system = make_system([0x00100293, 0x00200313])  # addi x5, zero, 1; addi x6, zero, 2
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = duration
    assert system.run(0) == 0 and system.cycle == 0
    for _ in range(duration - 1):
        system.step()
        assert hart.pc == 0 and hart.read_reg(5) == 0
    system.step()
    assert system.cycle == duration and hart.pc == 4 and hart.read_reg(5) == 1
    assert hart.read_reg(6) == 0 and hart.pending_result is None
    assert STUB_INSTRUCTION_CYCLES["ADDI"] == 1


@pytest.mark.parametrize("latency", [1, 3, 20])
@pytest.mark.parametrize("memory_size", ["2^6", "1KiB"])
@pytest.mark.parametrize(
    "funct3, expected", [(0, 0xFFFFFF80), (1, 0xFFFF8080), (2, 0x80808080), (4, 128), (5, 0x8080)]
)
def test_load_waits_then_extends_and_writes_back(latency, memory_size, funct3, expected):
    word = (1 << 15) | (funct3 << 12) | (5 << 7) | 0x03
    system = make_system([word, 0x00100313], latency, memory_size=memory_size)
    hart = system.harts[0]
    system.dmem.write(DMEM_BASE, 0x80808080, 4)
    system.step()
    request = hart.pending_request
    assert request.ready_cycle == 1 + latency and hart.stalled
    for _ in range(latency - 1):
        system.step()
        assert hart.pending_request is request and len(system.dmem.pending) == 1
        assert hart.pc == 0 and hart.read_reg(5) == 0
    system.step()
    assert request.done and hart.pending_request is None and not hart.stalled
    assert hart.read_reg(5) == expected and hart.pc == 4 and hart.read_reg(6) == 0
    assert system.dmem.pending == []
    system.step()
    assert hart.read_reg(6) == 1


@pytest.mark.parametrize("funct3, size", [(0, 1), (1, 2), (2, 4)])
def test_store_becomes_visible_only_at_completion(funct3, size):
    word = (5 << 20) | (1 << 15) | (funct3 << 12) | 0x23
    system = make_system([word])
    hart = system.harts[0]
    hart.write_reg(5, 0xAABBCCDD)
    assert system.run(3) == 3
    assert system.dmem.read(DMEM_BASE, 4) == 0 and hart.pc == 0
    system.step()
    assert system.dmem.read(DMEM_BASE, 4) == 0xAABBCCDD & ((1 << (8 * size)) - 1)
    assert hart.pc == 4 and not hart.stalled


def test_memory_latency_is_added_once_after_base_cycles():
    system = make_system([0x0000A283], latency=3)  # lw x5, 0(x1)
    hart = system.harts[0]
    hart.instruction_cycles["LW"] = 2
    system.step()
    assert hart.pending_request is None and system.dmem.pending == []
    system.step()
    assert hart.pending_request.ready_cycle == 5
    system.dmem.write(DMEM_BASE, 42, 4)  # read 在完成時取值，而非 request 當下
    assert system.run(2) == 2 and hart.pc == 0
    system.step()
    assert system.cycle == 5 and hart.read_reg(5) == 42 and hart.pc == 4


def test_other_hart_can_exit_while_one_waits_and_run_resumes():
    system = make_system([0x0000A283, 0x00000073], latency=3, cores=2)
    first, second = system.harts
    for hart in system.harts:
        hart.write_reg(17, 93)
        hart.write_reg(10, 0)
    second.pc = 4
    assert system.run(2) == 2
    assert second.exited and first.stalled and not system.finished
    request = first.pending_request
    assert system.run(100) == 3
    assert system.cycle == 5 and system.finished and request.done
    assert system.run(100) == 0 and system.cycle == 5


@pytest.mark.parametrize("store_first", [False, True])
def test_concurrent_requests_complete_in_issue_order(store_first):
    system = make_system([0x0050A023, 0x0000A303], cores=2)  # sw x5, 0(x1); lw x6, 0(x1)
    store, load = system.harts if store_first else reversed(system.harts)
    store.write_reg(5, 42)
    load.pc = 4
    system.step()
    assert len(system.dmem.pending) == 2
    assert {request.ready_cycle for request in system.dmem.pending} == {4}
    system.run(3)
    assert system.dmem.read(DMEM_BASE, 4) == 42
    assert load.read_reg(6) == (42 if store_first else 0)


@pytest.mark.parametrize("word", [0x0000A283, 0x0050A023])
@pytest.mark.parametrize("offset, error", [(1, ValueError), (64, IndexError)])
def test_bad_access_does_not_enqueue_or_write_back(word, offset, error):
    system = make_system([word])
    hart = system.harts[0]
    hart.write_reg(1, DMEM_BASE + offset)
    for _ in range(2):
        with pytest.raises(error, match=f"Hart 0, PC=0x00000000: .*0x{DMEM_BASE + offset:08x}"):
            system.step()
        assert hart.pc == 0 and hart.read_reg(5) == 0 and not hart.stalled
        assert system.dmem.pending == []


def test_reset_cancels_pending_store():
    system = make_system([0x0050A023, 0x00000073])
    hart = system.harts[0]
    hart.write_reg(5, 42)
    system.step()
    request = hart.pending_request
    hart.reset(4, system.dmem.end_address, 1)
    hart.write_reg(17, 93)
    assert request.cancelled and hart.pending_result is None
    assert hart.remaining_cycles == 0 and not hart.stalled
    for _ in range(4):
        system.step()
    assert system.dmem.read(DMEM_BASE, 4) == 0 and system.dmem.pending == []


def test_timed_and_functional_steps_cannot_mix_mid_instruction():
    system = make_system([0x00100293])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = 2
    system.step()
    with pytest.raises(ValueError, match="functional step"):
        hart.step()
    system.step()
    assert hart.pc == 4


@pytest.mark.parametrize("duration", [0, -1, True, 1.5])
def test_invalid_stub_duration_fails_before_execution(duration):
    system = make_system([0x00100293])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = duration
    with pytest.raises(ValueError, match="positive integer"):
        system.step()
    assert hart.pending_result is None and hart.pc == 0 and hart.read_reg(5) == 0


def test_memory_completes_a_request_only_once():
    memory = DataMemory(64, latency=2)
    request = memory.request(DMEM_BASE, 4, 1, 42)
    memory.tick(2)
    assert not request.done and memory.read(DMEM_BASE, 4) == 0
    memory.tick(3)
    assert request.done and memory.read(DMEM_BASE, 4) == 42
    memory.write(DMEM_BASE, 99, 4)
    memory.tick(4)
    assert memory.read(DMEM_BASE, 4) == 99


def test_same_opcode_instructions_have_independent_durations():
    system = make_system([0x00100293, 0x0022E313])  # addi x5, zero, 1; ori x6, x5, 2
    hart = system.harts[0]
    hart.instruction_cycles["ORI"] = 3
    system.step()
    assert hart.pc == 4 and hart.read_reg(5) == 1
    system.run(2)
    assert hart.pc == 4 and hart.read_reg(6) == 0
    system.step()
    assert system.cycle == 4 and hart.pc == 8 and hart.read_reg(6) == 3


@pytest.mark.parametrize("word, op, pc", [(0x008002EF, "JAL", 8), (0x00000073, "ECALL", 0)])
def test_jump_and_exit_commit_only_at_end(word, op, pc):
    system = make_system([word, 0x00000013, 0x00000013])
    hart = system.harts[0]
    hart.write_reg(17, 93)
    hart.instruction_cycles[op] = 3
    system.run(2)
    assert hart.pc == 0 and hart.read_reg(5) == 0 and not hart.exited
    system.step()
    assert hart.pc == pc
    assert hart.exited == (op == "ECALL")
    assert hart.read_reg(5) == (4 if op == "JAL" else 0)


def test_reset_discards_partial_alu_execution():
    system = make_system([0x00100293, 0x00200313])
    hart = system.harts[0]
    hart.instruction_cycles["ADDI"] = 3
    system.step()
    hart.reset(4, system.dmem.end_address, 1)
    assert hart.pending_result is None and hart.remaining_cycles == 0
    system.run(3)
    assert hart.read_reg(5) == 0 and hart.read_reg(6) == 2


def test_generator_keeps_public_state_visible_at_each_yield():
    system = make_system([0x0000A283, 0x00100313], latency=2)
    hart = system.harts[0]
    hart.instruction_cycles["LW"] = 3
    system.dmem.write(DMEM_BASE, 42, 4)
    for remaining in (2, 1):
        system.step()
        assert hart.pending_result.instruction.op == "LW"
        assert hart.pending_result.address == DMEM_BASE
        assert hart.remaining_cycles == remaining and hart.pending_request is None
        assert not hart.stalled and hart.pc == 0 and hart.read_reg(5) == 0
    system.step()
    request = hart.pending_request
    assert hart.remaining_cycles == 0 and hart.stalled and request.ready_cycle == 5
    system.step()
    assert hart.pending_request is request and not request.done and hart.pc == 0
    system.step()
    assert request.done and hart.pending_result is None and hart.pending_request is None
    assert hart.remaining_cycles == 0 and not hart.stalled and hart.pc == 4
    assert hart.read_reg(5) == 42 and hart.read_reg(6) == 0
    system.step()
    assert hart.read_reg(6) == 1


def test_generator_uses_latest_cycle_after_external_stall():
    system = make_system([0x0000A283], latency=3)
    hart = system.harts[0]
    hart.instruction_cycles["LW"] = 3
    system.step()
    hart.stalled = True
    system.run(2)
    assert hart.remaining_cycles == 2 and hart.pending_request is None
    hart.stalled = False
    system.run(2)
    assert system.cycle == 5 and hart.pending_request.ready_cycle == 8
    system.run(3)
    assert hart.pc == 4 and hart.pending_result is None


@pytest.mark.parametrize("word, op, cycles", [(0x00100293, "ADDI", 1), (0x0000A283, "LW", 2)])
def test_tick_returns_instruction_only_when_generator_finishes(word, op, cycles):
    system = make_system([word], latency=1)
    hart = system.harts[0]
    for cycle in range(1, cycles + 1):
        system.dmem.tick(cycle)
        system.bus.tick(cycle)
        completed = hart.tick(cycle)
        if cycle < cycles:
            assert completed is None
        else:
            assert completed.op == op and hart.pc == 4
            assert hart.pending_result is None and hart.pending_request is None


def test_generator_error_does_not_silently_skip_next_attempt():
    system = make_system([0xFFFFFFFF])
    hart = system.harts[0]
    with pytest.raises(ValueError, match="unsupported"):
        system.step()
    assert hart.pending_result is None and hart.pc == 0
    system.imem.write(0, 0x00100293, 4)
    system.step()
    assert system.cycle == 2 and hart.pc == 4 and hart.read_reg(5) == 1


@pytest.mark.parametrize("latency", [1, 3, 20])
def test_memory_generator_waits_exact_latency_with_visible_state(latency):
    memory = DataMemory(64, latency=latency)
    memory.write(DMEM_BASE, 7, 4)
    request = memory.request(DMEM_BASE, 4, 10)
    assert request.ready_cycle == 10 + latency
    assert not request.done and not request.cancelled and request.result is None
    for cycle in range(10, 10 + latency):
        memory.tick(cycle)
        assert memory.pending == [request] and request.result is None and not request.done
    memory.write(DMEM_BASE, 42, 4)
    memory.tick(10 + latency)
    assert request.result == 42 and request.done and memory.pending == []
    assert request._execution is None


def test_memory_generators_overlap_with_different_start_cycles():
    memory = DataMemory(64, latency=3)
    store = memory.request(DMEM_BASE, 4, 10, 42)
    memory.tick(11)
    load = memory.request(DMEM_BASE, 4, 11)
    memory.tick(12)
    assert not store.done and not load.done and memory.read(DMEM_BASE, 4) == 0
    memory.tick(13)
    assert store.done and not load.done and memory.pending == [load]
    memory.tick(14)
    assert load.done and load.result == 42 and memory.pending == []


@pytest.mark.parametrize("value", [None, 42])
def test_cancelled_memory_generator_is_closed_without_access(value):
    memory = DataMemory(64, latency=3)
    request = memory.request(DMEM_BASE, 4, 10, value)
    execution = request._execution
    request.cancelled = True
    memory.tick(11)
    assert memory.pending == [] and request._execution is None
    assert request.cancelled and not request.done and request.result is None
    with pytest.raises(StopIteration):
        execution.send(13)
    assert memory.read(DMEM_BASE, 4) == 0
