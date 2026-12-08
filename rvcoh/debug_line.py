"""Find the C source line of an instruction address from the ELF's DWARF line table.

This is not hardware; it is what a debugger uses for "which C line is this?".
Compiled with -g, GCC writes a .debug_line section. It does not store a
plain table: it stores a tiny program for a "line-number state machine"
(DWARF 5, §6.2). The machine has a few registers (address, file, line);
each opcode changes them, and some opcodes "emit a row" (address, file,
line). Running every program in the section gives the whole table.

A row covers the instructions from its address up to the next row's. Rows
that cover nothing (the next row has the same address) are dropped, so of
several rows at one address the last one wins, like addr2line.
LineTable.lookup(pc) then finds the last row whose address is <= pc.
Only DWARF 5 (GCC 11 and later) is supported.
"""

import bisect
import posixpath
from dataclasses import dataclass

# Standard opcodes (DWARF 5, §6.2.5.2)
DW_LNS_COPY, DW_LNS_ADVANCE_PC, DW_LNS_ADVANCE_LINE, DW_LNS_SET_FILE = 1, 2, 3, 4
DW_LNS_CONST_ADD_PC, DW_LNS_FIXED_ADVANCE_PC = 8, 9
# Extended opcodes (§6.2.5.3), introduced by opcode 0
DW_LNE_END_SEQUENCE, DW_LNE_SET_ADDRESS = 1, 2
# Header entry contents and forms (§6.2.4.1, §7.5.6)
DW_LNCT_PATH, DW_LNCT_DIRECTORY_INDEX = 1, 2
FIXED_SIZE_FORMS = {0x0B: 1, 0x05: 2, 0x06: 4, 0x07: 8, 0x1E: 16}  # data1/2/4/8/16
DW_FORM_STRING, DW_FORM_STRP, DW_FORM_UDATA, DW_FORM_LINE_STRP = 0x08, 0x0E, 0x0F, 0x1F


@dataclass(frozen=True)
class SourceLine:
    """One place in the source code."""

    path: str  # relative to the compile directory when built with -fdebug-prefix-map
    line: int  # 1 = first line of the file


class ByteReader:
    """Read numbers one after another from a byte string (little-endian)."""

    def __init__(self, data: bytes, offset: int = 0):
        self.data = data
        self.offset = offset

    def take(self, size: int) -> bytes:
        if size < 0 or self.offset + size > len(self.data):
            raise ValueError("truncated DWARF line table")
        value = self.data[self.offset : self.offset + size]
        self.offset += size
        return value

    def unsigned(self, size: int) -> int:
        return int.from_bytes(self.take(size), "little")

    def signed_byte(self) -> int:
        value = self.unsigned(1)
        return value - 256 if value >= 128 else value

    def uleb(self) -> int:
        """Unsigned LEB128: 7 bits per byte, low bits first, top bit = "more"."""
        value, shift = 0, 0
        while True:
            byte = self.unsigned(1)
            value |= (byte & 0x7F) << shift
            shift += 7
            if byte < 0x80:
                return value

    def sleb(self) -> int:
        """Signed LEB128: like uleb, then sign-extend from the last bit read."""
        value, shift = 0, 0
        while True:
            byte = self.unsigned(1)
            value |= (byte & 0x7F) << shift
            shift += 7
            if byte < 0x80:
                return value - (1 << shift) if byte & 0x40 else value

    def cstring(self) -> str:
        end = self.data.find(b"\0", self.offset)
        if end < 0:
            raise ValueError("unterminated string in DWARF line table")
        text = self.data[self.offset : end].decode("utf-8")
        self.offset = end + 1
        return text


class LineTable:
    """Rows of (address, SourceLine); None marks the end of a code sequence."""

    def __init__(self, rows: list[tuple[int, SourceLine | None]]):
        # End-of-sequence rows go first at an address, so code starting there wins.
        rows = sorted(rows, key=lambda row: (row[0], row[1] is not None))
        self.addresses = [address for address, _ in rows]
        self.lines = [line for _, line in rows]

    @classmethod
    def from_sections(cls, debug_line: bytes, line_str: bytes = b"", debug_str: bytes = b""):
        """Run every line-number program in .debug_line and collect its rows."""
        rows = []
        reader = ByteReader(debug_line)
        while reader.offset < len(debug_line):
            rows += _used_rows(_run_unit(reader, line_str, debug_str))
        return cls(rows)

    def lookup(self, address: int) -> SourceLine | None:
        """The source line that the instruction at `address` came from, if known."""
        index = bisect.bisect_right(self.addresses, address) - 1
        return self.lines[index] if index >= 0 else None


def _used_rows(rows: list) -> list:
    """Drop every row that covers no instruction: the next row has the same address.

    `rows` is in program order; each sequence ends with an (address, None) row.
    """
    used = []
    for index, (address, line) in enumerate(rows):
        next_row = rows[index + 1] if index + 1 < len(rows) else None
        if line is None or next_row is None or next_row[0] != address:
            used.append((address, line))
    return used


@dataclass
class _Header:
    """The fixed fields of one unit's header that the line program needs."""

    min_length: int  # bytes per instruction step
    line_base: int
    line_range: int
    opcode_base: int  # first special opcode
    argument_counts: list[int]  # ULEB arguments of each standard opcode
    files: list[str]

    def source_line(self, file: int, line: int) -> SourceLine:
        if file >= len(self.files):
            raise ValueError(f"invalid DWARF file index {file}")
        return SourceLine(self.files[file], line)


def _run_unit(section: ByteReader, line_str: bytes, debug_str: bytes) -> list:
    """Read one unit's header, then run its line program."""
    unit_length = section.unsigned(4)
    if unit_length >= 0xFFFFFFF0:
        raise ValueError("64-bit DWARF is not supported")
    reader = ByteReader(section.take(unit_length))
    version = reader.unsigned(2)
    if version != 5:
        raise ValueError(f"DWARF {version} line table; only DWARF 5 is supported (GCC >= 11)")
    if reader.unsigned(1) != 4 or reader.unsigned(1) != 0:
        raise ValueError("DWARF line tables require 32-bit addresses without segment selectors")
    header_size = reader.unsigned(4)
    header = _read_header(ByteReader(reader.take(header_size)), line_str, debug_str)
    return _run_program(reader, header)


def _run_program(reader: ByteReader, header: _Header) -> list:
    """Run the instructions within one line program."""
    rows = []
    address, file, line = 0, 1, 1  # the state machine's registers
    while reader.offset < len(reader.data):
        opcode = reader.unsigned(1)
        if opcode >= header.opcode_base:  # special opcode: advance both, then emit a row
            step = opcode - header.opcode_base
            address += (step // header.line_range) * header.min_length
            line += header.line_base + step % header.line_range
            rows.append((address, header.source_line(file, line)))
        elif opcode == 0:
            length = reader.uleb()
            payload = ByteReader(reader.take(length))
            sub_opcode = payload.unsigned(1)
            if sub_opcode == DW_LNE_END_SEQUENCE:
                rows.append((address, None))
                address, file, line = 0, 1, 1
            elif sub_opcode == DW_LNE_SET_ADDRESS:
                if length != 5:
                    raise ValueError("DWARF set_address requires a 32-bit address")
                address = payload.unsigned(4)
        elif opcode == DW_LNS_COPY:
            rows.append((address, header.source_line(file, line)))
        elif opcode == DW_LNS_ADVANCE_PC:
            address += reader.uleb() * header.min_length
        elif opcode == DW_LNS_ADVANCE_LINE:
            line += reader.sleb()
        elif opcode == DW_LNS_SET_FILE:
            file = reader.uleb()
        elif opcode == DW_LNS_CONST_ADD_PC:
            address += ((255 - header.opcode_base) // header.line_range) * header.min_length
        elif opcode == DW_LNS_FIXED_ADVANCE_PC:
            address += reader.unsigned(2)
        else:  # opcodes that only change columns or flags: skip their arguments
            for _ in range(header.argument_counts[opcode - 1]):
                reader.uleb()
    if rows and rows[-1][1] is not None:
        raise ValueError("DWARF line sequence is missing end_sequence")
    return rows


def _read_header(reader: ByteReader, line_str: bytes, debug_str: bytes) -> _Header:
    """Read a DWARF 5 line-program header (§6.2.4) up to the first opcode."""
    min_length = reader.unsigned(1)
    if reader.unsigned(1) != 1:
        raise ValueError("DWARF line tables require one operation per instruction")
    reader.unsigned(1)  # default is_stmt
    line_base = reader.signed_byte()  # smallest line step of a special opcode
    line_range = reader.unsigned(1)  # how many line steps special opcodes cover
    opcode_base = reader.unsigned(1)  # number of the first special opcode
    if not min_length or not line_range or not opcode_base:
        raise ValueError("invalid DWARF line-program header")
    argument_counts = [reader.unsigned(1) for _ in range(opcode_base - 1)]
    strings = (line_str, debug_str)
    directories = [_entry_path(entry) for entry in _read_entries(reader, strings)]
    files = []
    for entry in _read_entries(reader, strings):
        index = entry.get(DW_LNCT_DIRECTORY_INDEX, 0)
        if not isinstance(index, int) or index >= len(directories):
            raise ValueError(f"invalid DWARF directory index {index!r}")
        directory = posixpath.join(directories[0], directories[index]) if index else directories[0]
        files.append(posixpath.normpath(posixpath.join(directory, _entry_path(entry))))
    if reader.offset != len(reader.data):
        raise ValueError("unexpected data in DWARF line-program header")
    return _Header(min_length, line_base, line_range, opcode_base, argument_counts, files)


def _entry_path(entry: dict[int, object]) -> str:
    path = entry.get(DW_LNCT_PATH)
    if not isinstance(path, str):
        raise ValueError("DWARF directory or file entry is missing a path string")
    return path


def _read_entries(reader: ByteReader, strings: tuple[bytes, bytes]) -> list[dict[int, object]]:
    """Read a directory or file table: a format description, then the entries."""
    formats = [(reader.uleb(), reader.uleb()) for _ in range(reader.unsigned(1))]
    entries = []
    for _ in range(reader.uleb()):
        entry = {}
        for content, form in formats:
            entry[content] = _read_form(reader, form, strings)
        entries.append(entry)
    return entries


def _read_form(reader: ByteReader, form: int, strings: tuple[bytes, bytes]) -> object:
    """Read one attribute value; strings may live in .debug_line_str or .debug_str."""
    line_str, debug_str = strings
    if form == DW_FORM_STRING:
        return reader.cstring()
    if form in (DW_FORM_LINE_STRP, DW_FORM_STRP):
        table = line_str if form == DW_FORM_LINE_STRP else debug_str
        return ByteReader(table, reader.unsigned(4)).cstring()
    if form == DW_FORM_UDATA:
        return reader.uleb()
    if form in FIXED_SIZE_FORMS:
        return reader.unsigned(FIXED_SIZE_FORMS[form])
    raise ValueError(f"unsupported DWARF form 0x{form:x} in line table header")
