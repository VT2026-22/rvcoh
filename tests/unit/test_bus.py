"""Verify unlimited bus forwarding, stable completion order and Hart routing."""

import pytest

from rvcoh.bus import Bus
from rvcoh.hart import Hart
from rvcoh.memory import DMEM_BASE, DataMemory, InstructionMemory


@pytest.mark.parametrize("count", [1, 2, 256])
@pytest.mark.parametrize("latency", [1, 3, 20])
def test_bus_accepts_all_requests_and_preserves_issue_order(count, latency):
    memory = DataMemory(64, latency)
    bus = Bus(memory)
    requests = [bus.request(hart, DMEM_BASE, 4, 10, hart + 1) for hart in range(count)]
    assert len(bus.pending) == len(memory.pending) == count
    assert [transfer.hart_id for transfer in bus.pending] == list(range(count))
    assert [transfer.request for transfer in bus.pending] == requests
    assert all(request.ready_cycle == 10 + latency for request in requests)
    for cycle in range(11, 10 + latency):
        memory.tick(cycle)
        bus.tick(cycle)
        assert len(bus.pending) == count and memory.read(DMEM_BASE, 4) == 0
    memory.tick(10 + latency)
    bus.tick(10 + latency)
    assert all(request.done for request in requests)
    assert memory.read(DMEM_BASE, 4) == count
    assert bus.pending == memory.pending == []


@pytest.mark.parametrize("store_first", [False, True])
def test_same_cycle_read_write_observe_issue_order(store_first):
    memory = DataMemory(64, 2)
    bus = Bus(memory)
    values = [42, None] if store_first else [None, 42]
    requests = [bus.request(hart, DMEM_BASE, 4, 1, value) for hart, value in enumerate(values)]
    memory.tick(2)
    bus.tick(2)
    assert not any(request.done for request in requests)
    memory.tick(3)
    bus.tick(3)
    load = requests[1 if store_first else 0]
    assert load.result == (42 if store_first else 0)
    assert memory.read(DMEM_BASE, 4) == 42


def test_bus_does_not_advance_memory_or_add_delay():
    memory = DataMemory(64, 2)
    bus = Bus(memory)
    request = bus.request(0, DMEM_BASE, 4, 1, 42)
    bus.tick(3)
    assert not request.done and memory.read(DMEM_BASE, 4) == 0
    memory.tick(3)
    bus.tick(3)
    assert request.done and bus.pending == []
    assert memory.read(DMEM_BASE, 4) == 42


def test_bad_request_is_not_enqueued_in_either_component():
    memory = DataMemory(64, 2)
    bus = Bus(memory)
    with pytest.raises(IndexError):
        bus.request(0, memory.end_address, 4, 1)
    assert bus.pending == memory.pending == []


def test_hart_reset_cancels_only_its_bus_transaction():
    memory = DataMemory(64, 2)
    imem = InstructionMemory(16)
    bus = Bus(memory)
    imem.write(0, 0x0050A023, 4)  # sw x5, 0(x1)
    harts = [Hart(index, imem, bus) for index in range(2)]
    for hart in harts:
        hart.write_reg(1, DMEM_BASE + 4 * hart.hart_id)
        hart.write_reg(5, 42)
        hart.tick(1)
    cancelled, live = [transfer.request for transfer in bus.pending]
    harts[0].reset(0, memory.end_address, 2)
    memory.tick(3)
    bus.tick(3)
    harts[1].tick(3)
    assert cancelled.cancelled and not cancelled.done
    assert live.done and harts[1].pc == 4
    assert memory.read(DMEM_BASE, 4) == 0 and memory.read(DMEM_BASE + 4, 4) == 42
    assert bus.pending == memory.pending == []


def test_timed_and_functional_data_access_both_use_bus(monkeypatch):
    memory = DataMemory(64, 1)
    imem = InstructionMemory(16)
    bus = Bus(memory)
    hart = Hart(0, imem, bus)
    hart.write_reg(1, DMEM_BASE)
    imem.write(0, 0x0050A023, 4)  # sw x5, 0(x1)
    imem.write(4, 0x0000A303, 4)  # lw x6, 0(x1)
    calls = []
    read, write, request = bus.read, bus.write, bus.request

    def read_spy(*args):
        calls.append("read")
        return read(*args)

    def write_spy(*args):
        calls.append("write")
        return write(*args)

    def request_spy(*args):
        calls.append("request")
        return request(*args)

    monkeypatch.setattr(bus, "read", read_spy)
    monkeypatch.setattr(bus, "write", write_spy)
    monkeypatch.setattr(bus, "request", request_spy)
    hart.step()
    hart.step()
    hart.pc = 4
    hart.tick(1)
    memory.tick(2)
    bus.tick(2)
    hart.tick(2)
    assert calls == ["write", "read", "request"]


def test_fetch_does_not_create_bus_traffic():
    bus = Bus(DataMemory(64))
    hart = Hart(0, InstructionMemory(16), bus)
    hart.imem.write(0, 0x00100293, 4)
    assert hart.tick(1).op == "ADDI"
    assert hart.read_reg(5) == 1 and bus.pending == bus.memory.pending == []


def _ready_offsets(latency_jitter, seed, count=50, latency=3):
    memory = DataMemory(64, latency)
    bus = Bus(memory, latency_jitter, seed)
    requests = [bus.request(0, DMEM_BASE, 4, 10) for _ in range(count)]
    return [request.ready_cycle - 10 - latency for request in requests]


@pytest.mark.parametrize("latency_jitter", [1, 5, 20])
def test_jitter_adds_zero_to_max_extra_cycles(latency_jitter):
    offsets = _ready_offsets(latency_jitter, seed=1)
    assert all(0 <= offset <= latency_jitter for offset in offsets)
    assert len(set(offsets)) > 1


def test_same_seed_gives_same_delays_and_other_seeds_differ():
    assert _ready_offsets(10, seed=7) == _ready_offsets(10, seed=7)
    assert _ready_offsets(10, seed=7) != _ready_offsets(10, seed=8)


def test_zero_jitter_never_draws_from_generator():
    bus = Bus(DataMemory(64, 3), 0, 123)
    state = bus.jitter_source.getstate()
    request = bus.request(0, DMEM_BASE, 4, 10)
    assert request.ready_cycle == 13
    assert bus.jitter_source.getstate() == state


def test_jitter_generator_is_private():
    import random

    random.seed(0)
    first = _ready_offsets(10, seed=3)
    random.seed(999)
    assert _ready_offsets(10, seed=3) == first


def test_negative_jitter_is_rejected():
    with pytest.raises(ValueError):
        Bus(DataMemory(64), -1)


def test_jittered_write_lands_only_at_its_ready_cycle():
    memory = DataMemory(64, 2)
    bus = Bus(memory, 10, 5)
    request = bus.request(0, DMEM_BASE, 4, 1, 42)
    for cycle in range(2, request.ready_cycle):
        memory.tick(cycle)
        bus.tick(cycle)
        assert not request.done and memory.read(DMEM_BASE, 4) == 0
    memory.tick(request.ready_cycle)
    bus.tick(request.ready_cycle)
    assert request.done and memory.read(DMEM_BASE, 4) == 42
