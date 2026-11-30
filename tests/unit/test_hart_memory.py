"""Verify Hart memory routing, access widths, alignment and error context."""

import pytest

from rvcoh.bus import Bus
from rvcoh.hart import Hart
from rvcoh.memory import DMEM_BASE, DataMemory, InstructionMemory


@pytest.fixture(params=[16, 64, 4096])
def hart(request):
    core = Hart(3, InstructionMemory(request.param), Bus(DataMemory(request.param)))
    core.reset(0, core.dmem.end_address, 4)
    return core


def _access_word(opcode, funct3, offset=0, rd=3):
    bits = offset & 0xFFF
    common = (1 << 15) | (funct3 << 12) | opcode
    if opcode == 0x03:
        return (bits << 20) | common | (rd << 7)
    return ((bits >> 5) << 25) | (2 << 20) | common | ((bits & 31) << 7)


def _step(hart, word):
    hart.imem.write(hart.pc, word, 4)
    return hart.step()


@pytest.mark.parametrize(
    ("funct3", "size", "value", "expected"),
    [
        (0, 1, 0x80, 0xFFFFFF80),
        (0, 1, 0x7F, 0x7F),
        (1, 2, 0x8001, 0xFFFF8001),
        (1, 2, 0x7FFF, 0x7FFF),
        (2, 4, 0x80000001, 0x80000001),
        (2, 4, 0x7FFFFFFF, 0x7FFFFFFF),
        (4, 1, 0x80, 0x80),
        (5, 2, 0x8001, 0x8001),
    ],
)
def test_load_width_and_extension(hart, funct3, size, value, expected):
    hart.write_reg(1, DMEM_BASE + 8)
    hart.dmem.write(DMEM_BASE + 4, value, size)
    _step(hart, _access_word(0x03, funct3, -4))
    assert hart.read_reg(3) == expected and hart.pc == 4


@pytest.mark.parametrize(("funct3", "size"), [(0, 1), (1, 2), (2, 4)])
def test_store_truncates_and_preserves_neighbor_bytes(hart, funct3, size):
    hart.dmem.write_bytes(DMEM_BASE, b"\xaa" * hart.dmem.size)
    hart.write_reg(1, DMEM_BASE + 8)
    hart.write_reg(2, 0x12345678)
    _step(hart, _access_word(0x23, funct3, -4))
    expected = bytearray(b"\xaa" * hart.dmem.size)
    expected[4 : 4 + size] = bytes.fromhex("78563412")[:size]
    assert hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size) == expected
    assert hart.pc == 4


@pytest.mark.parametrize(("funct3", "size"), [(0, 1), (1, 2), (2, 4)])
def test_access_last_valid_bytes(hart, funct3, size):
    hart.write_reg(1, hart.dmem.end_address - size)
    hart.write_reg(2, 0x12345678)
    _step(hart, _access_word(0x23, funct3))
    _step(hart, _access_word(0x03, funct3))
    assert hart.read_reg(3) == 0x12345678 & ((1 << (8 * size)) - 1)


@pytest.mark.parametrize(
    ("opcode", "funct3"), [(0x03, 1), (0x03, 2), (0x03, 5), (0x23, 1), (0x23, 2)]
)
def test_misaligned_data_access_has_no_side_effects(hart, opcode, funct3):
    hart.write_reg(1, DMEM_BASE + 1)
    hart.write_reg(2, 0x12345678)
    hart.write_reg(3, 99)
    before = hart.regs.copy()
    memory = hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size)
    with pytest.raises(ValueError, match=r"Hart 3, PC=0x00000000:.*0x80000001"):
        _step(hart, _access_word(opcode, funct3))
    assert hart.pc == 0 and hart.regs == before
    assert hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size) == memory


@pytest.mark.parametrize("opcode", [0x03, 0x23])
@pytest.mark.parametrize("location", ["imem", "below", "end"])
def test_data_out_of_range_has_no_side_effects(hart, opcode, location):
    addresses = {"imem": 0, "below": DMEM_BASE - 4, "end": hart.dmem.end_address}
    address = addresses[location]
    hart.write_reg(1, address)
    before = hart.regs.copy()
    memory = hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size)
    with pytest.raises(IndexError, match=f"Hart 3, PC=0x00000000:.*0x{address:08x}"):
        _step(hart, _access_word(opcode, 2))
    assert hart.pc == 0 and hart.regs == before
    assert hart.dmem.read_bytes(DMEM_BASE, hart.dmem.size) == memory


@pytest.mark.parametrize("address", [2, DMEM_BASE, 0xFFFFFFFC])
def test_fetch_errors_report_hart_pc_and_address(hart, address):
    hart.pc = address
    error_type = ValueError if address == 2 else IndexError
    with pytest.raises(error_type, match=f"Hart 3, PC=0x{address:08x}:.*0x{address:08x}"):
        hart.fetch()
    assert hart.pc == address


def test_fetch_checks_entire_instruction_range():
    hart = Hart(0, InstructionMemory(6), Bus(DataMemory(16)))
    hart.pc = 4
    with pytest.raises(IndexError, match="PC=0x00000004"):
        hart.fetch()


def test_load_x0_still_performs_memory_access(hart):
    hart.write_reg(1, DMEM_BASE)
    _step(hart, _access_word(0x03, 2, rd=0))
    assert hart.read_reg(0) == hart.regs[0] == 0
    hart.write_reg(1, 0)
    with pytest.raises(IndexError):
        _step(hart, _access_word(0x03, 2, rd=0))
    assert hart.pc == 4


def test_load_can_overwrite_address_register(hart):
    hart.write_reg(1, DMEM_BASE)
    hart.dmem.write(DMEM_BASE, 42, 4)
    _step(hart, _access_word(0x03, 2, rd=1))
    assert hart.read_reg(1) == 42


@pytest.mark.parametrize("opcode", [0x03, 0x23])
def test_effective_address_wraps_to_32_bits(hart, opcode):
    hart.write_reg(1, 0xFFFFFFFC)
    with pytest.raises(IndexError, match="out of range: 0x00000000"):
        _step(hart, _access_word(opcode, 2, 4))
    assert hart.pc == 0
