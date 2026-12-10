"""Cache-coherence-targeted integration verification for `rvcoh`.

Goes beyond component unit tests by verifying end-to-end multi-core MSI/MESI
coherence across three pillars (zero modifications to `rvcoh/` core):

1. Classic multi-core litmus tests under thrashing caches and bus jitter:
   - MP (Message Passing): no stale data read after observing the flag.
   - CoRR (Coherence of Read-Read): monotonic reads even across dirty evictions.
   - SB (Store Buffering): no forbidden (0, 0) outcome under sequential consistency.
2. Adversarial 4-core random coherence stress (ruby_random_test-style):
   4 Harts issuing randomized mixed-width (lb/sb/lh/sh/lw/sw) loads and stores
   to 6 hot shared cache lines on tiny thrashing L1s (32B 1-way, 64B 2-way) with
   random bus jitter, checking SWMR and Shadow Scoreboard invariants every cycle.
3. Fault-injection negative controls (mutation sanity proof):
   Intentionally injects 3 classic coherence bugs (missed BusUpgr invalidation,
   dropped dirty write-back on eviction, missed M->S downgrade on BusRd) to prove
   `rvcoh.checker.Checker` catches real violations on the exact violating cycle.

Run via pytest:
    pytest tests/integration/test_coherence_verification.py -v

Or run directly to print the full quantitative summary report:
    python tests/integration/test_coherence_verification.py
"""

from __future__ import annotations

import importlib.util
import random
import time

import pytest

import rvcoh.system as system_module
from rvcoh.checker import CoherenceViolation
from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE
from rvcoh.protocols.mesi import MESI
from rvcoh.protocols.msi import MSI
from rvcoh.system import System

LITMUS_GEOMETRIES = ((32, 16, 1), (64, 16, 2), (256, 16, 2))
STRESS_GEOMETRIES = ((32, 16, 1), (64, 16, 2))
SEEDS = tuple(range(20))
# MOESI arrives with M5.4 (#43); until this branch is rebased onto it, skip MOESI.
HAS_MOESI = importlib.util.find_spec("rvcoh.protocols.moesi") is not None
NEEDS_MOESI = pytest.mark.skipif(not HAS_MOESI, reason="MOESI is added by M5.4 (#43)")
STRESS_PROTOCOLS = ("MSI", "MESI", pytest.param("MOESI", marks=NEEDS_MOESI))


# ---- Minimal RV32I encoders (self-contained, no external GCC required) -------


def _mask(value: int, bits: int) -> int:
    return value & ((1 << bits) - 1)


def _enc_i(imm: int, rs1: int, funct3: int, rd: int, opcode: int) -> int:
    return (_mask(imm, 12) << 20) | (rs1 << 15) | (funct3 << 12) | (rd << 7) | opcode


def _enc_s(imm: int, rs2: int, rs1: int, funct3: int) -> int:
    im = _mask(imm, 12)
    return (
        ((im >> 5) << 25) | (rs2 << 20) | (rs1 << 15) | (funct3 << 12) | ((im & 0x1F) << 7) | 0x23
    )


def _enc_b(imm: int, rs2: int, rs1: int, funct3: int) -> int:
    im = _mask(imm, 13)
    b12 = (im >> 12) & 1
    b11 = (im >> 11) & 1
    b10_5 = (im >> 5) & 0x3F
    b4_1 = (im >> 1) & 0xF
    return (
        (b12 << 31)
        | (b10_5 << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (funct3 << 12)
        | (b4_1 << 8)
        | (b11 << 7)
        | 0x63
    )


def _enc_j(imm: int, rd: int) -> int:
    im = _mask(imm, 21)
    b20 = (im >> 20) & 1
    b10_1 = (im >> 1) & 0x3FF
    b11 = (im >> 11) & 1
    b19_12 = (im >> 12) & 0xFF
    return (b20 << 31) | (b10_1 << 21) | (b11 << 20) | (b19_12 << 12) | (rd << 7) | 0x6F


def _addi(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x0, rd, 0x13)


def _lb(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x0, rd, 0x03)


def _lh(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x1, rd, 0x03)


def _lw(rd: int, rs1: int, imm: int) -> int:
    return _enc_i(imm, rs1, 0x2, rd, 0x03)


def _sb(rs2: int, rs1: int, imm: int) -> int:
    return _enc_s(imm, rs2, rs1, 0x0)


def _sh(rs2: int, rs1: int, imm: int) -> int:
    return _enc_s(imm, rs2, rs1, 0x1)


def _sw(rs2: int, rs1: int, imm: int) -> int:
    return _enc_s(imm, rs2, rs1, 0x2)


def _beq(rs1: int, rs2: int, offset: int) -> int:
    return _enc_b(offset, rs2, rs1, 0x0)


def _blt(rs1: int, rs2: int, offset: int) -> int:
    return _enc_b(offset, rs2, rs1, 0x4)


def _jal(rd: int, offset: int) -> int:
    return _enc_j(offset, rd)


def _exit_seq() -> list[int]:
    return [_addi(17, 0, 93), _addi(10, 0, 0), 0x00000073]


def _pow2_str(size_bytes: int) -> str:
    return f"2^{size_bytes.bit_length() - 1}"


def _build_system(
    protocol: str,
    hart_programs: list[list[int]],
    l1_size: int,
    line_size: int,
    assoc: int,
    jitter: int,
    seed: int,
    *,
    dmem_latency: int = 6,
    c2c_latency: int = 3,
    upgrade_latency: int = 1,
    max_cycles: int = 80_000,
    custom_protocol: object | None = None,
) -> System:
    """Pack per-Hart RV32I programs into IMEM and point each Hart's x1 at DMEM_BASE."""
    offsets: list[int] = []
    words: list[int] = []
    for prog in hart_programs:
        offsets.append(len(words) * 4)
        words.extend(prog)
    code = b"".join(word.to_bytes(4, "little") for word in words)
    imem_size = 1 << max(10, (len(code) + 64).bit_length())

    config = Config.from_mapping(
        {
            "system": {
                "num_cores": len(hart_programs),
                "protocol": protocol,
                "check_invariants": True,
                "seed": seed,
                "max_cycles": max_cycles,
            },
            "imem": {"size": _pow2_str(imem_size)},
            "dmem": {"size": "4KiB", "stack_size": "2^8", "latency": dmem_latency},
            "l1d": {
                "size": _pow2_str(l1_size),
                "line_size": _pow2_str(line_size),
                "assoc": assoc,
            },
            "bus": {
                "c2c_latency": c2c_latency,
                "upgrade_latency": upgrade_latency,
                "latency_jitter": jitter,
            },
        }
    )
    image = ELFImage(0, (ELFSegment(0, len(code), 5, code),), {})

    if custom_protocol is not None:
        orig_make_protocol = system_module.make_protocol
        system_module.make_protocol = lambda _name: custom_protocol
        try:
            system = System(config, image, use_cache=True)
        finally:
            system_module.make_protocol = orig_make_protocol
    else:
        system = System(config, image, use_cache=True)

    for hart_id, hart in enumerate(system.harts):
        hart.pc = offsets[hart_id]
        hart.write_reg(1, DMEM_BASE)
    return system


# ---- Pillar 1: Classic Multi-Core Litmus Tests (MP, CoRR, SB) ---------------


def _make_mp_programs(rounds: int = 12) -> list[list[int]]:
    """MP: Hart 0 writes data then flag; Hart 1 spins on flag then verifies data."""
    h0 = [_addi(2, 0, 1)]
    h1 = [_addi(6, 0, 0)]  # x6 = forbidden outcome count
    for k in range(rounds):
        data_off = k * 32
        flag_off = k * 32 + 16
        val = 100 + k
        h0.extend([_addi(3, 0, val), _sw(3, 1, data_off), _sw(2, 1, flag_off)])
        h1.extend(
            [
                _lw(4, 1, flag_off),
                _beq(4, 0, -4),
                _lw(5, 1, data_off),
                _addi(3, 0, val),
                _beq(5, 3, 8),
                _addi(6, 6, 1),
            ]
        )
    h0.extend(_exit_seq())
    h1.extend(_exit_seq())
    return [h0, h1]


def _make_corr_programs() -> list[list[int]]:
    """CoRR: Hart 0 writes 1..20 with dirty-eviction thrashing; Hart 1 checks monotonic reads."""
    h0 = [
        _addi(2, 0, 1),
        _addi(3, 0, 20),
        _sw(2, 1, 0),
        _sw(2, 1, 64),
        _sw(2, 1, 128),
        _addi(2, 2, 1),
        _blt(3, 2, 8),
        _jal(0, -20),
        _addi(4, 0, 1),
        _sw(4, 1, 16),
        *_exit_seq(),
    ]
    h1 = [
        _addi(5, 0, 0),  # prev
        _addi(6, 0, 0),  # regressions
        _lw(7, 1, 0),
        _blt(7, 5, 8),
        _jal(0, 8),
        _addi(6, 6, 1),
        _addi(5, 7, 0),
        _lw(8, 1, 16),
        _beq(8, 0, -24),
        *_exit_seq(),
    ]
    return [h0, h1]


def _make_sb_programs(pairs: int = 16) -> list[list[int]]:
    """SB: 16 independent (X_k, Y_k) pairs testing SC against forbidden (r0=0, r1=0)."""
    h0 = [_addi(2, 0, 1)]
    h1 = [_addi(2, 0, 1)]
    for k in range(pairs):
        xk = 64 + k * 32
        yk = 64 + k * 32 + 16
        h0.extend([_sw(2, 1, xk), _lw(5, 1, yk), _sw(5, 1, 1024 + k * 4)])
        h1.extend([_sw(2, 1, yk), _lw(5, 1, xk), _sw(5, 1, 1280 + k * 4)])
    h0.extend(_exit_seq())
    h1.extend(_exit_seq())
    return [h0, h1]


@pytest.mark.parametrize("protocol", ("MSI", "MESI"))
@pytest.mark.parametrize("geometry", LITMUS_GEOMETRIES)
def test_litmus_message_passing(protocol: str, geometry: tuple[int, int, int]) -> None:
    """Message Passing: 0 stale reads across 20 jittered seeds per protocol & geometry."""
    progs = _make_mp_programs(rounds=12)
    l1_size, line_size, assoc = geometry
    for seed in SEEDS:
        system = _build_system(protocol, progs, l1_size, line_size, assoc, jitter=4, seed=seed)
        system.run(20_000)
        assert system.finished and not system.failed
        assert system.harts[1].read_reg(6) == 0
        assert system.stats.check_consistency() == []


@pytest.mark.parametrize("protocol", ("MSI", "MESI"))
@pytest.mark.parametrize("geometry", LITMUS_GEOMETRIES)
def test_litmus_corr_under_eviction(protocol: str, geometry: tuple[int, int, int]) -> None:
    """CoRR: Hart 1 never regresses to an older value even under dirty evictions."""
    progs = _make_corr_programs()
    l1_size, line_size, assoc = geometry
    for seed in SEEDS:
        system = _build_system(protocol, progs, l1_size, line_size, assoc, jitter=4, seed=seed)
        system.run(30_000)
        assert system.finished and not system.failed
        assert system.harts[1].read_reg(6) == 0
        assert system.stats.check_consistency() == []


@pytest.mark.parametrize("protocol", ("MSI", "MESI"))
@pytest.mark.parametrize("geometry", LITMUS_GEOMETRIES)
def test_litmus_store_buffering_sc(protocol: str, geometry: tuple[int, int, int]) -> None:
    """Store Buffering: 0 forbidden (r0=0, r1=0) pairs across 16 pairs x 20 jitter seeds."""
    pairs = 16
    progs = _make_sb_programs(pairs=pairs)
    l1_size, line_size, assoc = geometry
    for seed in SEEDS:
        system = _build_system(protocol, progs, l1_size, line_size, assoc, jitter=4, seed=seed)
        system.run(25_000)
        assert system.finished and not system.failed
        for k in range(pairs):
            r0 = system.debug_read(DMEM_BASE + 1024 + k * 4, 4)
            r1 = system.debug_read(DMEM_BASE + 1280 + k * 4, 4)
            assert not (r0 == 0 and r1 == 0)
        assert system.stats.check_consistency() == []


# ---- Pillar 2: Adversarial 4-Core Random Coherence Stress / Fuzzing ---------


def _gen_random_mem_stream(
    rng: random.Random, hart_id: int, n_ops: int = 120, hot_lines: int = 6
) -> list[int]:
    """Generate mixed-width (lb/sb/lh/sh/lw/sw) RV32I memory traffic on a small hot pool."""
    prog = [
        _addi(reg, 0, ((hart_id + 1) * 37 + idx * 19) & 0x3FF)
        for idx, reg in enumerate((2, 3, 4, 5))
    ]
    for step_i in range(n_ops):
        line_idx = rng.randrange(hot_lines)
        kind = rng.choice(("lw", "sw", "sw", "lh", "sh", "lb", "sb"))
        if kind in ("lw", "sw"):
            off = line_idx * 16 + rng.choice((0, 4, 8, 12))
        elif kind in ("lh", "sh"):
            off = line_idx * 16 + rng.choice((0, 2, 4, 6, 8, 10, 12, 14))
        else:
            off = line_idx * 16 + rng.randrange(16)

        if kind == "lw":
            prog.append(_lw(6, 1, off))
        elif kind == "lh":
            prog.append(_lh(6, 1, off))
        elif kind == "lb":
            prog.append(_lb(6, 1, off))
        else:
            vreg = rng.choice((2, 3, 4, 5))
            prog.append(_addi(vreg, vreg, (step_i % 13) + 1))
            if kind == "sw":
                prog.append(_sw(vreg, 1, off))
            elif kind == "sh":
                prog.append(_sh(vreg, 1, off))
            else:
                prog.append(_sb(vreg, 1, off))
    prog.extend(_exit_seq())
    return prog


@pytest.mark.parametrize("protocol", STRESS_PROTOCOLS)
@pytest.mark.parametrize("geometry", STRESS_GEOMETRIES)
def test_adversarial_four_core_random_stress(protocol: str, geometry: tuple[int, int, int]) -> None:
    """4 Harts hammering 6 shared lines on tiny thrashing L1s with bus jitter -> 0 violations."""
    l1_size, line_size, assoc = geometry
    total_c2c = 0
    total_evicts = 0
    for seed in SEEDS:
        rng = random.Random(1000 * seed + l1_size + (0 if protocol == "MSI" else 500))
        progs = [_gen_random_mem_stream(rng, hid, n_ops=120, hot_lines=6) for hid in range(4)]
        system = _build_system(protocol, progs, l1_size, line_size, assoc, jitter=4, seed=seed)
        system.run(80_000)
        assert system.finished and not system.failed
        assert system.stats.check_consistency() == []
        total_c2c += system.stats.bus.c2c_transfers
        total_evicts += sum(h.writebacks_evict for h in system.stats.harts)

    # Confirm the stress workload actually exercised C2C transfers and dirty evictions.
    assert total_c2c > 100
    assert total_evicts > 100


def _owner_with_sharers(system: System) -> bool:
    """Some line is O in one cache and S in at least two others (needs 3+ cores)."""
    holders: dict[int, list[str]] = {}
    for cache in system.caches:
        for index, cache_set in enumerate(cache.sets):
            for line in cache_set:
                if line.state != "I":
                    holders.setdefault(cache.line_address(line.tag, index), []).append(line.state)
    return any(states.count("O") == 1 and states.count("S") >= 2 for states in holders.values())


@NEEDS_MOESI
@pytest.mark.parametrize("geometry", (*STRESS_GEOMETRIES, (128, 16, 4)))
def test_moesi_four_core_stress_shares_owned_lines(geometry: tuple[int, int, int]) -> None:
    """MOESI's key case, one O plus several S copies, only happens with 3+ cores.

    The 2-core programs used elsewhere never reach it, so check here that the
    stress workload does, that the checker stays quiet, and that MOESI never
    writes back on a snoop.
    """
    l1_size, line_size, assoc = geometry
    owner_with_sharers_cycles = 0
    for seed in SEEDS:
        rng = random.Random(7919 * seed + l1_size)
        progs = [_gen_random_mem_stream(rng, hid, n_ops=150, hot_lines=6) for hid in range(4)]
        system = _build_system("MOESI", progs, l1_size, line_size, assoc, jitter=4, seed=seed)
        while not system.finished and system.cycle < 80_000:
            system.step()  # the checker runs inside every step
            owner_with_sharers_cycles += _owner_with_sharers(system)
        assert system.finished and not system.failed
        assert system.stats.check_consistency() == []
        assert system.stats.total("writebacks_snoop") == 0
    assert owner_with_sharers_cycles > 0


# ---- Pillar 3: Fault-Injection Negative Controls (Mutation Sanity Proof) ----


class _MutantNoInvOnBusUpgr(MSI):
    """Injected Bug 1: Peer leaves S line valid instead of invalidating on BusUpgr."""

    def on_snoop(self, state: str, bus_tx: str):
        if state == "S" and bus_tx == "BusUpgr":
            return "S", False, False
        return super().on_snoop(state, bus_tx)


class _MutantDropDirtyWriteback(MESI):
    """Injected Bug 2: Evicting a dirty M line silently skips write-back to DMEM."""

    def on_evict(self, state: str) -> bool:
        return False


class _MutantNoDowngradeOnBusRd(MSI):
    """Injected Bug 3: Dirty owner M forgets to downgrade to S on peer BusRd."""

    def on_snoop(self, state: str, bus_tx: str):
        if state == "M" and bus_tx == "BusRd":
            return "M", True, True
        return super().on_snoop(state, bus_tx)


def _fault_injection_programs() -> list[list[int]]:
    rng = random.Random(42)
    return [_gen_random_mem_stream(rng, hid, n_ops=120, hot_lines=6) for hid in range(4)]


@pytest.mark.parametrize(
    ("protocol", "mutant_cls", "expected_fragment"),
    [
        ("MSI", _MutantNoInvOnBusUpgr, "Single-Writer violated"),
        ("MESI", _MutantDropDirtyWriteback, "last write was"),
        ("MSI", _MutantNoDowngradeOnBusRd, "Single-Writer violated"),
    ],
)
def test_fault_injection_catches_coherence_bugs(
    protocol: str, mutant_cls: type, expected_fragment: str
) -> None:
    """Prove Checker is not a no-op: each injected protocol bug raises CoherenceViolation."""
    system = _build_system(
        protocol,
        _fault_injection_programs(),
        l1_size=32,
        line_size=16,
        assoc=1,
        jitter=2,
        seed=42,
        custom_protocol=mutant_cls(),
    )
    with pytest.raises(CoherenceViolation, match=expected_fragment):
        system.run(20_000)


# ---- Standalone Quantitative Summary Runner ---------------------------------


def _run_summary_report() -> None:
    t0 = time.perf_counter()

    # Pillar 1
    mp_trials = corr_reads = sb_trials = 0
    mp_progs = _make_mp_programs(rounds=12)
    corr_progs = _make_corr_programs()
    sb_progs = _make_sb_programs(pairs=16)
    for proto in ("MSI", "MESI"):
        for sz, ls, assoc in LITMUS_GEOMETRIES:
            for seed in SEEDS:
                s_mp = _build_system(proto, mp_progs, sz, ls, assoc, jitter=4, seed=seed)
                s_mp.run(20_000)
                assert s_mp.finished and s_mp.harts[1].read_reg(6) == 0
                mp_trials += 12

                s_cr = _build_system(proto, corr_progs, sz, ls, assoc, jitter=4, seed=seed)
                s_cr.run(30_000)
                assert s_cr.finished and s_cr.harts[1].read_reg(6) == 0
                corr_reads += s_cr.stats.harts[1].loads

                s_sb = _build_system(proto, sb_progs, sz, ls, assoc, jitter=4, seed=seed)
                s_sb.run(25_000)
                assert s_sb.finished
                for k in range(16):
                    r0 = s_sb.debug_read(DMEM_BASE + 1024 + k * 4, 4)
                    r1 = s_sb.debug_read(DMEM_BASE + 1280 + k * 4, 4)
                    assert not (r0 == 0 and r1 == 0)
                    sb_trials += 1

    # Pillar 2
    cycles = loads = stores = rd = rdx = upgr = wb = c2c = inv = evict = 0
    for proto in ("MSI", "MESI"):
        for sz, ls, assoc in STRESS_GEOMETRIES:
            for seed in SEEDS:
                rng = random.Random(1000 * seed + sz + (0 if proto == "MSI" else 500))
                progs = [_gen_random_mem_stream(rng, hid) for hid in range(4)]
                s = _build_system(proto, progs, sz, ls, assoc, jitter=4, seed=seed)
                s.run(80_000)
                assert s.finished and not s.failed and s.stats.check_consistency() == []
                cycles += s.cycle
                loads += sum(h.loads for h in s.stats.harts)
                stores += sum(h.stores for h in s.stats.harts)
                evict += sum(h.writebacks_evict for h in s.stats.harts)
                rd += s.stats.bus.tx_BusRd
                rdx += s.stats.bus.tx_BusRdX
                upgr += s.stats.bus.tx_BusUpgr
                wb += s.stats.bus.tx_WriteBack
                c2c += s.stats.bus.c2c_transfers
                inv += s.stats.bus.invalidations_caused

    # Pillar 3
    fault_logs: list[str] = []
    for label, proto, mutant in (
        ("Mutant-1 (Missed BusUpgr Inv, MSI)", "MSI", _MutantNoInvOnBusUpgr()),
        ("Mutant-2 (Dropped Dirty WB, MESI)", "MESI", _MutantDropDirtyWriteback()),
        ("Mutant-3 (Missed M->S Downgrade, MSI)", "MSI", _MutantNoDowngradeOnBusRd()),
    ):
        s = _build_system(
            proto,
            _fault_injection_programs(),
            l1_size=32,
            line_size=16,
            assoc=1,
            jitter=2,
            seed=42,
            custom_protocol=mutant,
        )
        try:
            s.run(20_000)
        except CoherenceViolation as exc:
            fault_logs.append(f"  - [CAUGHT @ cyc {s.cycle}] {label}: {exc}")
        else:
            raise AssertionError(f"{label} was NOT caught by Checker!")

    elapsed = time.perf_counter() - t0
    print(f"=== RVCOH Cache Coherence Verification ({elapsed:.2f}s) ===")
    print(
        f"[Litmus] MP={mp_trials} trials | CoRR={corr_reads:,} reads | "
        f"SB={sb_trials} trials -> 0 forbidden"
    )
    print(
        f"[4-Core Stress] 80 runs | {cycles:,} cycles | {loads:,} loads + {stores:,} stores | "
        f"BusRd={rd:,} BusRdX={rdx:,} BusUpgr={upgr:,} WB={wb:,} C2C={c2c:,} Inv={inv:,} "
        f"DirtyEvict={evict:,} -> 0 SWMR/Data-Value violations"
    )
    print("[Fault Injection] 3/3 caught:")
    for line in fault_logs:
        print(line)


if __name__ == "__main__":
    _run_summary_report()
