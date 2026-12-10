"""Load and validate the YAML configuration for the simulator.

The YAML file may override selected fields. Missing fields keep the defaults
defined by the dataclasses below. All sizes are stored internally as bytes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_NUM_CORES = 1  # number of Harts
DEFAULT_PROTOCOL = "MSI"  # MESI is available; switching the default replaces D057
DEFAULT_CHECK_INVARIANTS = True  # check coherence invariants every cycle
DEFAULT_SEED = 0  # seed for every random choice the simulator makes
DEFAULT_MAX_CYCLES = None  # no cycle limit unless configured
INSTRUCTION_CYCLES = {  # base cycles per instruction (isa.md ISA-5, D074)
    op: 1
    for op in (
        "LUI AUIPC JAL JALR BEQ BNE BLT BGE BLTU BGEU "
        "LB LH LW LBU LHU SB SH SW ADDI SLTI SLTIU XORI ORI ANDI SLLI SRLI SRAI "
        "ADD SUB SLL SLT SLTU XOR SRL SRA OR AND FENCE ECALL EBREAK "
        "MUL MULH MULHSU MULHU DIV DIVU REM REMU"
    ).split()
}

DEFAULT_IMEM_SIZE = 16 * 1024  # IMEM size in bytes

DEFAULT_DMEM_SIZE = 64 * 1024  # DMEM size in bytes
DEFAULT_DMEM_LATENCY = 20  # DMEM access latency in cycles
DEFAULT_STACK_SIZE = 1024  # stack bytes per Hart

DEFAULT_CACHE_SIZE = 1024  # bytes per L1 cache
DEFAULT_CACHE_LINE_SIZE = 16  # bytes per cache line
DEFAULT_CACHE_ASSOC = 2  # ways per set

DEFAULT_BUS_C2C_LATENCY = 5  # cycles for one cache-to-cache line transfer
DEFAULT_BUS_UPGRADE_LATENCY = 1  # cycles for a BusUpgr (address only, no data)
DEFAULT_BUS_LATENCY_JITTER = 0  # max random extra cycles per bus transfer; 0 = off

_SIZE_WITH_UNIT = re.compile(r"([1-9][0-9]*)(KiB|MiB)")
_POWER_OF_TWO_SIZE = re.compile(r"2\^([0-9]+)")


def parse_size(value: object) -> int:
    """Parse a configured size and return its value in bytes."""
    if not isinstance(value, str):
        raise TypeError("sizes must be strings such as '16KiB' or '2^4'")

    unit_match = _SIZE_WITH_UNIT.fullmatch(value)
    if unit_match:
        number = int(unit_match.group(1))
        scale = 1024 if unit_match.group(2) == "KiB" else 1024 * 1024
        return number * scale

    power_match = _POWER_OF_TWO_SIZE.fullmatch(value)
    if power_match:
        return 1 << int(power_match.group(1))

    raise ValueError(f"invalid size {value!r}; use KiB, MiB, or '2^x'")


def _check_keys(section: str, values: dict[str, object], known: set[str]) -> None:
    unknown = values.keys() - known
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ValueError(f"unknown field in {section}: {names}")


def _require_int(name: str, value: object, minimum: int | None = None) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")


def _require_power_of_two(name: str, value: int) -> None:
    if value <= 0 or value & (value - 1):
        raise ValueError(f"{name} must be a power of two")


@dataclass(frozen=True)
class SystemConfig:
    """Settings shared by all simulated hardware components."""

    num_cores: int = DEFAULT_NUM_CORES
    protocol: str = DEFAULT_PROTOCOL
    check_invariants: bool = DEFAULT_CHECK_INVARIANTS
    seed: int = DEFAULT_SEED
    max_cycles: int | None = DEFAULT_MAX_CYCLES

    @classmethod
    def from_mapping(cls, values: dict[str, object]) -> SystemConfig:
        """Merge one YAML section with the system defaults."""
        _check_keys(
            "system", values, {"num_cores", "protocol", "check_invariants", "seed", "max_cycles"}
        )
        defaults = cls()
        return cls(
            num_cores=values.get("num_cores", defaults.num_cores),
            protocol=values.get("protocol", defaults.protocol),
            check_invariants=values.get("check_invariants", defaults.check_invariants),
            seed=values.get("seed", defaults.seed),
            max_cycles=values.get("max_cycles", defaults.max_cycles),
        )

    def validate(self) -> None:
        """Validate system-wide settings."""
        _require_int("system.num_cores", self.num_cores)
        if not 1 <= self.num_cores <= 256:
            raise ValueError("system.num_cores must be between 1 and 256")
        if self.protocol not in {"MSI", "MESI", "MOESI"}:
            raise ValueError("system.protocol must be MSI, MESI, or MOESI")
        if type(self.check_invariants) is not bool:
            raise TypeError("system.check_invariants must be a boolean")
        _require_int("system.seed", self.seed, 0)
        if self.max_cycles is not None:
            _require_int("system.max_cycles", self.max_cycles, 1)


@dataclass(frozen=True)
class ImemConfig:
    """Configuration of instruction memory."""

    size: int = DEFAULT_IMEM_SIZE

    @classmethod
    def from_mapping(cls, values: dict[str, object]) -> ImemConfig:
        """Merge one YAML section with the instruction-memory defaults."""
        _check_keys("imem", values, {"size"})
        size = parse_size(values["size"]) if "size" in values else cls().size
        return cls(size=size)

    def validate(self) -> None:
        """Validate instruction-memory settings."""
        _require_int("imem.size", self.size, 1)
        _require_power_of_two("imem.size", self.size)


@dataclass(frozen=True)
class DmemConfig:
    """Configuration of data memory and per-hart stacks."""

    size: int = DEFAULT_DMEM_SIZE
    latency: int = DEFAULT_DMEM_LATENCY
    stack_size: int = DEFAULT_STACK_SIZE

    @classmethod
    def from_mapping(cls, values: dict[str, object]) -> DmemConfig:
        """Merge one YAML section with the data-memory defaults."""
        _check_keys("dmem", values, {"size", "latency", "stack_size"})
        defaults = cls()
        size = parse_size(values["size"]) if "size" in values else defaults.size
        stack = parse_size(values["stack_size"]) if "stack_size" in values else defaults.stack_size
        return cls(size=size, latency=values.get("latency", defaults.latency), stack_size=stack)

    def validate(self) -> None:
        """Validate data-memory settings."""
        _require_int("dmem.size", self.size, 1)
        _require_power_of_two("dmem.size", self.size)
        _require_int("dmem.latency", self.latency, 1)
        _require_int("dmem.stack_size", self.stack_size, 1)


@dataclass(frozen=True)
class CacheConfig:
    """Configuration of one cache level."""

    size: int = DEFAULT_CACHE_SIZE
    line_size: int = DEFAULT_CACHE_LINE_SIZE
    assoc: int = DEFAULT_CACHE_ASSOC

    @classmethod
    def from_mapping(cls, values: dict[str, object]) -> CacheConfig:
        """Merge one YAML section with the cache defaults."""
        _check_keys("l1d", values, {"size", "line_size", "assoc"})
        defaults = cls()
        size = parse_size(values["size"]) if "size" in values else defaults.size
        line = parse_size(values["line_size"]) if "line_size" in values else defaults.line_size
        return cls(
            size=size,
            line_size=line,
            assoc=values.get("assoc", defaults.assoc),
        )

    def validate(self) -> None:
        """Validate L1 data-cache settings."""
        _require_int("l1d.size", self.size, 1)
        _require_power_of_two("l1d.size", self.size)
        _require_int("l1d.line_size", self.line_size, 4)
        _require_power_of_two("l1d.line_size", self.line_size)
        _require_int("l1d.assoc", self.assoc, 1)
        _require_power_of_two("l1d.assoc", self.assoc)
        if self.size < self.line_size * self.assoc:
            raise ValueError("l1d.size must hold at least one set")


@dataclass(frozen=True)
class BusConfig:
    """Configuration of the shared data bus."""

    c2c_latency: int = DEFAULT_BUS_C2C_LATENCY
    upgrade_latency: int = DEFAULT_BUS_UPGRADE_LATENCY
    latency_jitter: int = DEFAULT_BUS_LATENCY_JITTER

    @classmethod
    def from_mapping(cls, values: dict[str, object]) -> BusConfig:
        """Merge one YAML section with the bus defaults."""
        _check_keys("bus", values, {"c2c_latency", "upgrade_latency", "latency_jitter"})
        defaults = cls()
        return cls(
            c2c_latency=values.get("c2c_latency", defaults.c2c_latency),
            upgrade_latency=values.get("upgrade_latency", defaults.upgrade_latency),
            latency_jitter=values.get("latency_jitter", defaults.latency_jitter),
        )

    def validate(self) -> None:
        """Validate bus settings."""
        _require_int("bus.c2c_latency", self.c2c_latency, 1)
        _require_int("bus.upgrade_latency", self.upgrade_latency, 1)
        _require_int("bus.latency_jitter", self.latency_jitter, 0)


@dataclass(frozen=True)
class Config:
    """Complete, validated simulator configuration."""

    system: SystemConfig = field(default_factory=SystemConfig)
    imem: ImemConfig = field(default_factory=ImemConfig)
    dmem: DmemConfig = field(default_factory=DmemConfig)
    l1d: CacheConfig = field(default_factory=CacheConfig)
    bus: BusConfig = field(default_factory=BusConfig)

    @classmethod
    def from_mapping(cls, values: dict[str, object]) -> Config:
        """Build a config by merging a mapping with all defaults."""
        _check_keys("config", values, {"system", "imem", "dmem", "l1d", "bus"})
        sections = {}
        for name in ("system", "imem", "dmem", "l1d", "bus"):
            section = values.get(name, {})
            if not isinstance(section, dict):
                raise TypeError(f"{name} must be a mapping")
            sections[name] = section

        config = cls(
            system=SystemConfig.from_mapping(sections["system"]),
            imem=ImemConfig.from_mapping(sections["imem"]),
            dmem=DmemConfig.from_mapping(sections["dmem"]),
            l1d=CacheConfig.from_mapping(sections["l1d"]),
            bus=BusConfig.from_mapping(sections["bus"]),
        )
        config.validate()
        return config

    @classmethod
    def from_yaml(cls, path: str | Path) -> Config:
        """Load, merge, and validate a YAML configuration file."""
        with Path(path).open(encoding="utf-8") as config_file:
            values = yaml.safe_load(config_file) or {}
        if not isinstance(values, dict):
            raise TypeError("the YAML root must be a mapping")
        return cls.from_mapping(values)

    def validate(self) -> None:
        """Run section-level and cross-section validation."""
        self.system.validate()
        self.imem.validate()
        self.dmem.validate()
        self.l1d.validate()
        self.bus.validate()
        if self.dmem.stack_size % self.l1d.line_size:
            raise ValueError("dmem.stack_size must be a multiple of l1d.line_size")


def load_config(path: str | Path) -> Config:
    """Load a simulator configuration from a YAML file."""
    return Config.from_yaml(path)
