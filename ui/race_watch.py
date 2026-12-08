"""Spot "lost updates", the race in an unlocked counter++ (D068). Not hardware.

A lost update on one 32-bit word looks like this:

    Hart A loads  counter         (reads 5)
    Hart B stores counter         (writes 6)
    Hart A stores counter         (writes 6 too: B's increment is lost)

So when a Hart stores to a word, it is a lost update if another Hart
stored to the same word after this Hart last loaded it. Only this pattern
is reported: two Harts merely sharing a word, or false sharing of a line,
is not a race.

The UI calls observe() after every cycle with what each Hart looked like
before the cycle. A load or store retired when the Hart's pc moved on; its
address is rs1 + imm, read from the registers before the cycle (only the
retiring instruction itself could have changed them).
"""

from dataclasses import dataclass

from rvcoh.decoder import decode

WORD_MASK = ~3  # loads and stores of 1, 2 or 4 bytes all count for their 32-bit word
LOADS = {"LB", "LBU", "LH", "LHU", "LW"}
STORES = {"SB", "SH", "SW"}


@dataclass(frozen=True)
class Race:
    """One lost update."""

    number: int  # 1 for the first race since reset
    cycle: int
    word: int  # address of the 32-bit word
    winner: int  # the Hart whose late store overwrote ...
    loser: int  # ... this Hart's store, which is now lost


@dataclass(frozen=True)
class Before:
    """What a Hart looked like before a cycle: enough to rebuild its access."""

    pc: int
    regs: tuple[int, ...]


class RaceWatch:
    """Remembers recent loads and stores per word and reports lost updates."""

    def __init__(self):
        self.last_load: dict[tuple[int, int], tuple[int, int]] = {}  # (hart, word) -> time
        self.last_store: dict[int, tuple[tuple[int, int], int]] = {}  # word -> (time, hart)
        self.races: list[Race] = []
        self.marked_words: set[int] = set()  # words whose value is the result of a race

    def observe(self, cycle: int, before: list[Before], harts) -> list[Race]:
        """Check the accesses that retired in `cycle`; return the races they caused."""
        found = []
        for hart, was in zip(harts, before, strict=True):
            access = retired_access(hart, was)
            if access is None:
                continue
            op, word = access
            time = (cycle, hart.hart_id)  # Harts retire in id order within a cycle
            if op in LOADS:
                self.last_load[(hart.hart_id, word)] = time
                continue
            race = self._store(time, hart.hart_id, word)
            if race is not None:
                found.append(race)
        return found

    def _store(self, time: tuple[int, int], hart_id: int, word: int) -> Race | None:
        """Record a store; report it if it overwrites another Hart's newer store."""
        loaded = self.last_load.get((hart_id, word))
        previous = self.last_store.get(word)
        self.last_store[word] = (time, hart_id)
        self.marked_words.discard(word)  # a new value: the old mark no longer applies
        if loaded is None or previous is None:
            return None
        stored_at, other = previous
        if other == hart_id or not loaded < stored_at:
            return None
        race = Race(len(self.races) + 1, time[0], word, hart_id, other)
        self.races.append(race)
        self.marked_words.add(word)
        return race


def retired_access(hart, was: Before) -> tuple[str, int] | None:
    """(op, word address) if the Hart retired a load or store in this cycle."""
    if hart.pc == was.pc:
        return None  # still waiting, or not a memory instruction that moves on
    try:
        instruction = decode(hart.imem.read(was.pc, 4))
    except (ValueError, IndexError):
        return None
    if instruction.op not in LOADS and instruction.op not in STORES:
        return None
    address = (was.regs[instruction.rs1] + instruction.imm) & 0xFFFFFFFF
    return instruction.op, address & WORD_MASK
