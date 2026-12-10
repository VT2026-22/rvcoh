"""Read a static RISC-V ELF32 image and place its segments in IMEM and DMEM.

An ELF compiled with -g also carries a DWARF line table; the loader hands it
to rvcoh/debug_line.py so the UI can show which C line each Hart is on.
"""

from dataclasses import dataclass
from pathlib import Path
from struct import Struct

from rvcoh.debug_line import LineTable
from rvcoh.memory import DataMemory, InstructionMemory

ELF_HEADER = Struct("<16sHHIIIIIHHHHHH")  # ELF32 file header
PROGRAM_HEADER = Struct("<IIIIIIII")  # PT_LOAD address and size
SECTION_HEADER = Struct("<IIIIIIIIII")  # used to find the symbol table
SYMBOL = Struct("<IIIBBH")  # ELF32 symbol entry
ELF_MACHINE_RISCV = 243  # ELF machine number of RISC-V
PT_LOAD = 1  # segment to load into memory
PF_X = 1  # segment is executable
PF_W = 2  # segment is writable
SHT_SYMTAB = 2  # static symbol table
SHT_STRTAB = 3  # string table of symbol names
DEBUG_SECTIONS = (".debug_line", ".debug_line_str", ".debug_str")  # sections the C line table needs
ADDRESS_LIMIT = 1 << 32  # end of the RV32 address space


@dataclass(frozen=True)
class ELFSegment:
    """One PT_LOAD segment, including its initialized binary bytes."""

    address: int  # p_vaddr, the absolute address given by the ELF
    memory_size: int  # p_memsz, including the part to zero
    flags: int  # p_flags: read, write, execute
    data: bytes  # p_filesz raw bytes, without the ELF header

    @property
    def end_address(self) -> int:
        return self.address + self.memory_size


@dataclass(frozen=True)
class ELFImage:
    """Parsed program metadata and binary payloads, independent of a Hart."""

    entry_point: int  # PC when a Hart is reset
    segments: tuple[ELFSegment, ...]  # code and data to load
    symbols: dict[str, int]  # defined symbol names and addresses; may be empty
    line_table: LineTable | None = None  # address -> C source line; None without -g

    def load_into(self, imem: InstructionMemory, dmem: DataMemory, *, stack_bytes: int) -> None:
        """Validate every destination before copying bytes and zero-filling BSS."""
        self._validate_memory(imem, dmem)
        self._validate_stack(dmem, stack_bytes)
        for segment in self.segments:
            if not segment.memory_size:
                continue
            memory = imem if segment.flags & PF_X else dmem
            payload = segment.data + bytes(segment.memory_size - len(segment.data))
            memory.write_bytes(segment.address, payload)

    def _validate_stack(self, dmem: DataMemory, stack_bytes: int) -> None:
        """Keep all DMEM segments below the stacks reserved at the top of DMEM."""
        if not 0 <= stack_bytes <= dmem.size:
            raise ValueError(f"reserved stacks require {stack_bytes} bytes; DMEM has {dmem.size}")
        stack_bottom = dmem.end_address - stack_bytes
        for segment in self.segments:
            if segment.memory_size and not segment.flags & PF_X:
                if segment.end_address > stack_bottom:
                    raise ValueError(
                        f"ELF data overlaps reserved stacks: data end=0x{segment.end_address:08x}, "
                        f"stack bottom=0x{stack_bottom:08x}"
                    )

    def _validate_memory(self, imem: InstructionMemory, dmem: DataMemory) -> None:
        for segment in self.segments:
            if not segment.memory_size:
                continue
            memory = imem if segment.flags & PF_X else dmem
            if (
                not memory.base_address
                <= segment.address
                < segment.end_address
                <= memory.end_address
            ):
                name = "IMEM" if segment.flags & PF_X else "DMEM"
                raise ValueError(f"ELF segment outside {name}: 0x{segment.address:08x}")
            if segment.flags & PF_X and segment.flags & PF_W:
                raise ValueError("writable executable ELF segments are not supported")


class ELFLoader:
    """Parse ELF headers without executing instructions or changing memory."""

    def __init__(self, data: bytes):
        self.data = data

    @classmethod
    def from_file(cls, path: str | Path) -> "ELFLoader":
        return cls(Path(path).read_bytes())

    def parse(self) -> ELFImage:
        header = self._read_header()
        entry, phoff, shoff = header[4:7]
        segments = self._read_segments(phoff, header[10])
        self._validate_segments(entry, segments)
        symbols = self._read_symbols(shoff, header[11], header[12])
        line_table = self._read_line_table(shoff, header[12], header[13])
        return ELFImage(entry, tuple(segments), symbols, line_table)

    def _read(self, offset: int, size: int) -> bytes:
        if offset < 0 or offset + size > len(self.data):
            raise ValueError(f"truncated ELF data at file offset 0x{offset:x}")
        return self.data[offset : offset + size]

    def _read_header(self) -> tuple:
        header = ELF_HEADER.unpack(self._read(0, ELF_HEADER.size))
        ident, kind, machine, version = header[:4]
        if ident[:4] != b"\x7fELF":
            raise ValueError("invalid ELF magic")
        if ident[4:7] != bytes((1, 1, 1)):
            raise ValueError("expected ELF32 little-endian version 1")
        if kind != 2 or machine != ELF_MACHINE_RISCV or version != 1:
            raise ValueError("expected a RISC-V executable ELF (ET_EXEC)")
        if header[7] != 0:
            raise ValueError("unsupported RISC-V ELF flags; expected ILP32 without RVC")
        if header[8] != ELF_HEADER.size or header[9] != PROGRAM_HEADER.size:
            raise ValueError("invalid ELF header or program header size")
        if header[5] < ELF_HEADER.size or not 0 < header[10] < 0xFFFF:
            raise ValueError("missing or unsupported ELF program header table")
        return header

    def _read_segments(self, offset: int, count: int) -> list[ELFSegment]:
        table = self._read(offset, count * PROGRAM_HEADER.size)
        segments = []
        for fields in PROGRAM_HEADER.iter_unpack(table):
            kind, start, address, _, file_size, memory_size, flags, align = fields
            if kind in (2, 3, 7):
                raise ValueError("dynamic linking, interpreters and TLS are not supported")
            if kind != PT_LOAD:
                continue
            if file_size > memory_size or address + memory_size > ADDRESS_LIMIT:
                raise ValueError("invalid ELF segment size")
            if align > 1 and (align & (align - 1) or address % align != start % align):
                raise ValueError("invalid ELF segment alignment")
            segments.append(ELFSegment(address, memory_size, flags, self._read(start, file_size)))
        return segments

    def _validate_segments(self, entry: int, segments: list[ELFSegment]) -> None:
        occupied = sorted((s for s in segments if s.memory_size), key=lambda s: s.address)
        for previous, current in zip(occupied, occupied[1:], strict=False):
            if previous.end_address > current.address:
                raise ValueError("overlapping ELF load segments")
        if entry % 4 or not any(
            s.flags & PF_X and s.address <= entry and entry + 4 <= s.address + len(s.data)
            for s in segments
        ):
            raise ValueError(
                "ELF entry point must reference an aligned instruction in executable data"
            )

    def _read_symbols(self, offset: int, entry_size: int, count: int) -> dict[str, int]:
        if offset == 0 and count == 0:
            return {}  # a stripped ELF may have no sections or symbols
        if offset < ELF_HEADER.size or entry_size != SECTION_HEADER.size or count == 0:
            raise ValueError("invalid or unsupported ELF section header table")
        sections = list(SECTION_HEADER.iter_unpack(self._read(offset, count * entry_size)))
        symbols = {}
        for section in sections:
            if section[1] != SHT_SYMTAB:
                continue
            symbols.update(self._symbol_table(section, sections))
        return symbols

    def _symbol_table(self, section: tuple, sections: list[tuple]) -> dict[str, int]:
        _, _, _, _, offset, size, link, _, _, entry_size = section
        if entry_size != SYMBOL.size or size % entry_size or link >= len(sections):
            raise ValueError("invalid ELF symbol table")
        strings = sections[link]
        if strings[1] != SHT_STRTAB:
            raise ValueError("ELF symbol table must link to a string table")
        names = self._read(strings[4], strings[5])
        symbols = {}
        for name_offset, value, _, info, _, index in SYMBOL.iter_unpack(self._read(offset, size)):
            if index == 0 or not name_offset or info & 15 in (3, 4):
                continue  # skip undefined, unnamed, section and file symbols
            end = names.find(b"\0", name_offset)
            if end < 0:
                raise ValueError("invalid ELF symbol name")
            name = names[name_offset:end].decode("utf-8")
            if info >> 4 != 0 or name not in symbols:
                symbols[name] = value
        return symbols

    def _read_line_table(self, offset: int, count: int, names_index: int) -> LineTable | None:
        """Build the C line table from .debug_line; None when the ELF has no -g info."""
        if count == 0 or names_index == 0:
            return None
        if names_index >= count:
            raise ValueError("invalid ELF section name table index")
        sections = list(SECTION_HEADER.iter_unpack(self._read(offset, count * SECTION_HEADER.size)))
        names = self._read(sections[names_index][4], sections[names_index][5])
        found = {}
        for section in sections:
            end = names.find(b"\0", section[0])
            if end < 0:
                raise ValueError("invalid ELF section name")
            name = names[section[0] : end].decode("utf-8", errors="replace")
            if name in DEBUG_SECTIONS:
                found[name] = self._read(section[4], section[5])
        if ".debug_line" not in found:
            return None
        return LineTable.from_sections(
            found[".debug_line"], found.get(".debug_line_str", b""), found.get(".debug_str", b"")
        )
