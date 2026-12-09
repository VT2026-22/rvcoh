"""Check the DWARF line-table reader against addr2line and hand-built programs."""

from pathlib import Path

import pytest

from rvcoh.debug_line import ByteReader, LineTable, SourceLine
from rvcoh.elf_loader import ELFLoader

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests" / "fixtures" / "debug_line"
NO_DEBUG_ELF = FIXTURE / "main_nodebug.elf"  # the same program with debug info stripped


def expected_lines():
    """(address, SourceLine or None) pairs that addr2line gave for the fixture."""
    pairs = []
    for row in (FIXTURE / "expected.txt").read_text(encoding="utf-8").splitlines():
        if row.startswith("#"):
            continue
        address, path, line = row.split()
        pairs.append((int(address, 16), None if path == "-" else SourceLine(path, int(line))))
    return pairs


# ---- A real ELF built with -g ----------------------------------------------


@pytest.mark.parametrize("address, expected", expected_lines(), ids=lambda v: str(v))
def test_lookup_matches_addr2line(address, expected):
    table = ELFLoader.from_file(FIXTURE / "main.elf").parse().line_table
    assert table.lookup(address) == expected


def test_elf_without_debug_info_has_no_line_table():
    assert ELFLoader.from_file(NO_DEBUG_ELF).parse().line_table is None


@pytest.mark.parametrize(
    ("directory", "stem"),
    [
        ("scenarios/two_harts", "main"),
        ("scenarios/hello_harts", "main"),
        ("scenarios/matmul", "main"),
        ("scenarios/matmul", "race"),
        ("isa_tests/rv32im", "main"),
    ],
)
def test_rebuilt_example_maps_main_to_repository_source(directory, stem):
    source_dir = f"programs/{directory}"
    image = ELFLoader.from_file(ROOT / source_dir / f"{stem}.elf").parse()
    table = image.line_table
    assert table is not None
    main_line = table.lookup(image.symbols["main"])
    assert main_line is not None
    assert main_line.path == f"{source_dir}/{stem}.c"
    for line in table.lines:
        if line is not None:
            assert line.path.startswith("programs/")
            assert (ROOT / line.path).is_file()


def test_debug_info_does_not_change_what_is_loaded():
    image = ELFLoader.from_file(FIXTURE / "main.elf").parse()
    assert image.symbols["main"] == 0x14 and image.entry_point == 0


# ---- LEB128 ------------------------------------------------------------------


@pytest.mark.parametrize(
    "data, unsigned, signed",
    [
        (b"\x02", 2, 2),
        (b"\x7f", 127, -1),
        (b"\x80\x01", 128, 128),
        (b"\xe5\x8e\x26", 624485, 624485),
    ],
)
def test_leb128(data, unsigned, signed):
    assert ByteReader(data).uleb() == unsigned
    assert ByteReader(data).sleb() == signed


def test_negative_sleb():
    assert ByteReader(b"\xc0\xbb\x78").sleb() == -123456


# ---- Hand-built line programs -------------------------------------------------

LINE_BASE, LINE_RANGE, OPCODE_BASE = -5, 14, 13
ARGUMENT_COUNTS = [0, 1, 1, 1, 1, 0, 0, 0, 1, 0, 0, 1]  # standard opcodes 1..12


def uleb(value):
    out = bytearray()
    while True:
        byte, value = value & 0x7F, value >> 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def unit(program: bytes, version=5, files=("a.c", "b.c")) -> bytes:
    """One DWARF 5 line-program unit with inline strings (DW_FORM_string)."""
    rest = bytes([4, 1, 1, LINE_BASE & 0xFF, LINE_RANGE, OPCODE_BASE, *ARGUMENT_COUNTS])
    rest += bytes([1, 1, 0x08]) + uleb(1) + b"src\0"  # directories: path as a string
    rest += bytes([2, 1, 0x08, 2, 0x0F]) + uleb(len(files))  # files: path, directory index
    for name in files:
        rest += name.encode() + b"\0" + uleb(0)
    after_length = (version).to_bytes(2, "little") + bytes([4, 0])
    after_length += len(rest).to_bytes(4, "little") + rest + program
    return len(after_length).to_bytes(4, "little") + after_length


def set_address(address):
    return bytes([0, 5, 2]) + address.to_bytes(4, "little")


END_SEQUENCE = bytes([0, 1, 1])


def special(address_steps, line_step):
    return bytes([(line_step - LINE_BASE) + LINE_RANGE * address_steps + OPCODE_BASE])


PROGRAM = (
    set_address(0x100)
    + special(0, 2)  # row 0x100, file 1 (b.c), line 3
    + bytes([2]) + uleb(2)  # advance_pc: 2 * 4 bytes -> 0x108
    + bytes([3, 0x7F])  # advance_line: -1 -> line 2
    + bytes([1])  # copy: row 0x108, b.c, 2
    + bytes([4]) + uleb(0)  # set_file 0 (a.c)
    + bytes([8])  # const_add_pc: (255 - 13) // 14 = 17 steps = 68 bytes -> 0x14c
    + bytes([5]) + uleb(7)  # set_column: only skipped
    + bytes([1])  # copy: row 0x14c, a.c, 2
    + bytes([9, 4, 0])  # fixed_advance_pc 4 -> 0x150
    + bytes([0, 2, 4, 1])  # set_discriminator: an extended opcode that is only skipped
    + bytes([1])  # copy: row 0x150, a.c, 2
    + END_SEQUENCE  # 0x150 ends the sequence
    + set_address(0x80)  # a second sequence, placed before the first one in memory
    + bytes([1])  # copy: row 0x80, b.c, 1
    + bytes([2]) + uleb(32)  # -> 0x100, where the first sequence starts
    + END_SEQUENCE
)  # fmt: skip


@pytest.mark.parametrize(
    "address, expected",
    [
        (0x7C, None),
        (0x80, SourceLine("src/b.c", 1)),
        (0xFC, SourceLine("src/b.c", 1)),
        (0x100, SourceLine("src/b.c", 3)),  # the next sequence starts where one ends
        (0x104, SourceLine("src/b.c", 3)),
        (0x108, SourceLine("src/b.c", 2)),
        (0x14C, SourceLine("src/a.c", 2)),
        (0x150, None),
    ],
)
def test_every_opcode_kind(address, expected):
    assert LineTable.from_sections(unit(PROGRAM)).lookup(address) == expected


def test_two_units_in_one_section():
    first = unit(set_address(0x0) + bytes([1]) + bytes([2]) + uleb(1) + END_SEQUENCE)
    second = unit(set_address(0x4) + special(0, 4) + bytes([2]) + uleb(1) + END_SEQUENCE)
    table = LineTable.from_sections(first + second)
    assert table.lookup(0x0) == SourceLine("src/b.c", 1)
    assert table.lookup(0x4) == SourceLine("src/b.c", 5)
    assert table.lookup(0x8) is None


@pytest.mark.parametrize("version", [2, 3, 4])
def test_older_dwarf_is_refused(version):
    with pytest.raises(ValueError, match=f"DWARF {version} line table"):
        LineTable.from_sections(unit(END_SEQUENCE, version=version))


def test_64_bit_dwarf_is_refused():
    with pytest.raises(ValueError, match="64-bit"):
        LineTable.from_sections(b"\xff\xff\xff\xff" + bytes(20))


def test_truncated_table_is_refused():
    data = unit(PROGRAM)
    with pytest.raises(ValueError, match="truncated"):
        LineTable.from_sections(data[: len(data) // 2])


def test_line_header_cannot_extend_into_the_program():
    data = bytearray(unit(PROGRAM))
    header_length = int.from_bytes(data[8:12], "little")
    data[8:12] = (header_length - 1).to_bytes(4, "little")
    with pytest.raises(ValueError, match="truncated"):
        LineTable.from_sections(data)


@pytest.mark.parametrize(
    ("program", "message"),
    [
        (b"\0\x02\x04", "truncated"),
        (b"\x04\x02\x01" + END_SEQUENCE, "invalid DWARF file index"),
        (b"\x01", "missing end_sequence"),
    ],
)
def test_invalid_line_program_is_refused(program, message):
    with pytest.raises(ValueError, match=message):
        LineTable.from_sections(unit(program))


def test_zero_line_range_is_refused():
    data = bytearray(unit(PROGRAM))
    data[16] = 0
    with pytest.raises(ValueError, match="invalid DWARF line-program header"):
        LineTable.from_sections(data)
