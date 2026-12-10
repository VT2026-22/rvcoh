"""Run hand-loaded instruction sequences without an ELF loader or timed System."""

import pytest

from rvcoh.bus import Bus
from rvcoh.config import Config
from rvcoh.hart import Hart
from rvcoh.memory import DMEM_BASE, DataMemory, InstructionMemory

ENTRY_POINT = 16  # start at a non-zero PC to check fetch uses it
MAX_STEPS = 64  # instruction limit so a wrong branch cannot loop forever

SIMPLE_MEMORY_WORDS = [
    0x00000097,
    0x014080E7,
    0x05D00893,
    0x00000073,
    0x0000006F,
    0x02051C63,
    0x800007B7,
    0x0047A783,
    0x02079A63,
    0x800007B7,
    0x0007A703,
    0x00570713,
    0x800007B7,
    0x00478793,
    0x00E7A023,
    0x0007A503,
    0xFF450513,
    0x00A03533,
    0x00008067,
    0x00000513,
    0x00008067,
    0x00100513,
    0x00008067,
]


@pytest.fixture(params=[("2^7", "2^6"), ("2^10", "2^8")], ids=["small", "large"])
def config(request):
    imem_size, dmem_size = request.param
    return Config.from_mapping(
        {
            "system": {"num_cores": 1},
            "imem": {"size": imem_size},
            "dmem": {"size": dmem_size, "stack_size": "2^4"},
        }
    )


def _prepare_hart(words, config):
    imem = InstructionMemory(config.imem.size)
    dmem = DataMemory(config.dmem.size)
    imem.write_bytes(ENTRY_POINT, b"".join(word.to_bytes(4, "little") for word in words))
    hart = Hart(0, imem, Bus(dmem))
    hart.reset(ENTRY_POINT, dmem.end_address, config.system.num_cores)
    return hart


def _run_until_pc(hart, stop_pc, max_steps=MAX_STEPS):
    trace = []
    for _ in range(max_steps):
        if hart.pc == stop_pc:
            break
        pc = hart.pc
        instruction = hart.step()
        trace.append((pc, instruction.op))
    assert hart.pc == stop_pc, f"step limit reached at PC=0x{hart.pc:08x}"
    return trace


def test_arithmetic_store_load_and_write_back(config):
    words = [
        0x00700293,  # addi x5, x0, 7
        0x00500313,  # addi x6, x0, 5
        0x006283B3,  # add x7, x5, x6
        0x80000437,  # lui x8, 0x80000
        0x00742023,  # sw x7, 0(x8)
        0x00042483,  # lw x9, 0(x8)
        0x00148013,  # addi x0, x9, 1; writing x0 has no effect
    ]
    expected = [(5, 7), (6, 5), (7, 12), (8, DMEM_BASE), (7, 12), (9, 12), (0, 0)]
    hart = _prepare_hart(words, config)
    original_imem = hart.imem.read_bytes(ENTRY_POINT, len(words) * 4)

    for index, (register, value) in enumerate(expected):
        instruction = hart.step()
        assert instruction.word == words[index]
        assert hart.pc == ENTRY_POINT + (index + 1) * 4
        assert hart.read_reg(register) == value
        assert hart.read_reg(0) == 0
        assert hart.dmem.read(DMEM_BASE, 4) == (12 if index >= 4 else 0)
    assert [hart.read_reg(index) for index in (5, 6, 7, 9)] == [7, 5, 12, 12]
    assert hart.imem.read_bytes(ENTRY_POINT, len(words) * 4) == original_imem


def test_function_call_return_and_stack(config):
    words = [
        0xFF010113,  # addi sp, sp, -16; make a stack frame
        0x00112623,  # sw ra, 12(sp)
        0x00700513,  # addi a0, x0, 7
        0x018000EF,  # jal ra, +24; call the function below
        0x00C12083,  # lw ra, 12(sp)
        0x01010113,  # addi sp, sp, 16; restore the stack
        0x800002B7,  # lui x5, 0x80000
        0x00A2A023,  # sw a0, 0(x5)
        0x00C0006F,  # jal x0, +12; jump to the end PC
        0x00550513,  # addi a0, a0, 5; function body
        0x00008067,  # jalr x0, ra, 0; return to the caller
    ]
    hart = _prepare_hart(words, config)
    hart.write_reg(1, 0x12345678)
    trace = _run_until_pc(hart, ENTRY_POINT + len(words) * 4)

    assert [pc - ENTRY_POINT for pc, _ in trace] == [0, 4, 8, 12, 36, 40, 16, 20, 24, 28, 32]
    assert [op for _, op in trace] == [
        "ADDI",
        "SW",
        "ADDI",
        "JAL",
        "ADDI",
        "JALR",
        "LW",
        "ADDI",
        "LUI",
        "SW",
        "JAL",
    ]
    assert hart.read_reg(1) == 0x12345678
    assert hart.read_reg(2) == hart.dmem.end_address
    assert hart.read_reg(10) == hart.dmem.read(DMEM_BASE, 4) == 12
    assert hart.dmem.read(hart.dmem.end_address - 4, 4) == 0x12345678


def test_mixed_width_memory_and_dependent_arithmetic(config):
    words = [
        0x800002B7,  # lui x5, 0x80000
        0xF8000313,  # addi x6, x0, -128
        0x00628023,  # sb x6, 0(x5)
        0x00028383,  # lb x7, 0(x5)；sign extension
        0x0002CE03,  # lbu x28, 0(x5)；zero extension
        0xFFF00313,  # addi x6, x0, -1
        0x00629123,  # sh x6, 2(x5)
        0x0022DE83,  # lhu x29, 2(x5)
        0x00229F03,  # lh x30, 2(x5)
        0x01C38FB3,  # add x31, x7, x28；-128 + 128 = 0
        0x01F2A223,  # sw x31, 4(x5)
    ]
    hart = _prepare_hart(words, config)
    hart.dmem.write(DMEM_BASE + 4, 0xDEADBEEF, 4)
    _run_until_pc(hart, ENTRY_POINT + len(words) * 4)

    assert [hart.read_reg(index) for index in (7, 28, 29, 30, 31)] == [
        0xFFFFFF80,
        0x80,
        0xFFFF,
        0xFFFFFFFF,
        0,
    ]
    assert hart.dmem.read_bytes(DMEM_BASE, 8) == bytes.fromhex("80 00 ff ff 00 00 00 00")


@pytest.mark.parametrize(
    ("bad_word", "error_type", "detail"),
    [
        (0x005320A3, ValueError, "0x80000001"),  # sw x5, 1(x6); misaligned
        (0x00002283, IndexError, "0x00000000"),  # lw x5, 0(x0); outside DMEM
        (0xFFFFFFFF, ValueError, "0xffffffff"),  # illegal encoding
        (0x00000073, ValueError, "a7=0"),  # unsupported ECALL syscall number
    ],
    ids=["misaligned-store", "out-of-range-load", "illegal-word", "unsupported-syscall"],
)
def test_program_error_preserves_completed_instructions(config, bad_word, error_type, detail):
    words = [
        0x00900293,  # addi x5, x0, 9
        0x80000337,  # lui x6, 0x80000
        0x00532023,  # sw x5, 0(x6)
        0x06300293,  # addi x5, x0, 99
        bad_word,
        0x03700393,  # addi x7, x0, 55; must never run
    ]
    hart = _prepare_hart(words, config)
    with pytest.raises(error_type) as error:
        _run_until_pc(hart, ENTRY_POINT + len(words) * 4)

    assert f"Hart 0, PC=0x{ENTRY_POINT + 16:08x}" in str(error.value)
    assert detail in str(error.value)
    assert hart.pc == ENTRY_POINT + 16
    assert hart.read_reg(5) == 99
    assert hart.read_reg(7) == 0
    assert hart.dmem.read(DMEM_BASE, 4) == 9
    assert not hart.exited and hart.exit_code is None


def test_runner_limits_infinite_loop(config):
    hart = _prepare_hart([0x0000006F], config)  # jal x0, 0; stays in place forever
    with pytest.raises(AssertionError, match="step limit reached"):
        _run_until_pc(hart, ENTRY_POINT + 4, max_steps=3)
    assert hart.pc == ENTRY_POINT and hart.read_reg(0) == 0


@pytest.mark.parametrize(
    ("hart_id", "initial_result", "expected_result", "expected_a0"),
    [(0, 0, 12, 0), (0, 9, 9, 1), (1, 0, 0, 0)],
)
def test_simple_memory_instruction_sequence(hart_id, initial_result, expected_result, expected_a0):
    config = Config.from_mapping({"system": {"num_cores": 2}})
    imem, dmem = InstructionMemory(config.imem.size), DataMemory(config.dmem.size)
    for index, word in enumerate(SIMPLE_MEMORY_WORDS):
        imem.write(index * 4, word, 4)
    dmem.write(DMEM_BASE, 7, 4)
    dmem.write(DMEM_BASE + 4, initial_result, 4)
    hart = Hart(hart_id, imem, Bus(dmem))
    hart.reset(0, dmem.end_address - hart_id * config.dmem.stack_size, config.system.num_cores)

    for _ in range(32):
        if hart.pc == 12:
            break
        hart.step()
    assert hart.pc == 12
    assert hart.read_reg(10) == expected_a0 and hart.read_reg(17) == 93
    assert dmem.read(DMEM_BASE, 4) == 7
    assert dmem.read(DMEM_BASE + 4, 4) == expected_result
    assert hart.step().op == "ECALL"
    assert hart.exited and hart.exit_code == expected_a0 and hart.pc == 12
    assert hart.step() is None


def test_backward_branch_loop_and_memory_result():
    imem, dmem = InstructionMemory(64), DataMemory(16)
    # x1 counts down from 3, x2 adds up; then 6 is stored to DMEM.
    words = [
        0x00300093,
        0x00000113,
        0x00110133,
        0xFFF08093,
        0xFE009CE3,
        0x800001B7,
        0x0021A023,
        0x0001A203,
    ]
    for index, word in enumerate(words):
        imem.write(index * 4, word, 4)
    hart = Hart(0, imem, Bus(dmem))
    for _ in range(14):
        hart.step()
    assert hart.pc == 32
    assert hart.read_reg(1) == 0 and hart.read_reg(2) == hart.read_reg(4) == 6
    assert dmem.read(DMEM_BASE, 4) == 6
