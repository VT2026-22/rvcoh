"""Check moesi.py row by row against the tables in docs/protocols/moesi.md.

The tests read the Markdown tables themselves, so changing one side
without the other makes them fail.
"""

import re
from pathlib import Path

import pytest

from rvcoh.protocols.moesi import MOESI

DOC = Path(__file__).resolve().parents[2] / "docs" / "protocols" / "moesi.md"
STATES = ["I", "S", "E", "O", "M"]
OPS = ["read", "write"]
SNOOPED = ["BusRd", "BusRdX", "BusUpgr"]
YES_NO = {"是": True, "否": False}


def doc_table(section: str) -> list[list[str]]:
    """Return the body rows of the first table under the '## <section>' heading."""
    text = DOC.read_text(encoding="utf-8")
    body = text.split(f"\n## {section}", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in body.splitlines() if line.startswith("|")]
    return [[cell.strip().strip("`") for cell in row.strip("|").split("|")] for row in rows[2:]]


CPU_ROWS = doc_table("2.")
FILL_ROWS = doc_table("3.")
SNOOP_ROWS = doc_table("4.")
EVICT_ROWS = doc_table("5.")


def fill_cases(row: list[str]) -> list[bool]:
    """The `shared` values a fill row stands for: '—' means both."""
    return [False, True] if row[1] == "—" else [YES_NO[row[1]]]


def test_tables_cover_every_combination():
    assert sorted((row[0], row[1]) for row in CPU_ROWS) == sorted(
        (state, op) for state in STATES for op in OPS
    )
    fills = [(row[0], shared) for row in FILL_ROWS for shared in fill_cases(row)]
    assert sorted(fills) == sorted((tx, shared) for tx in SNOOPED for shared in (False, True))
    assert sorted((row[0], row[1]) for row in SNOOP_ROWS) == sorted(
        (state, tx) for state in STATES for tx in SNOOPED
    )
    assert sorted(row[0] for row in EVICT_ROWS) == sorted(STATES)


@pytest.mark.parametrize("row", CPU_ROWS, ids=lambda row: f"{row[0]}-{row[1]}")
def test_cpu_row(row):
    state, op, kind, new_state, bus_tx = row
    if kind == "hit":
        assert MOESI().on_cpu(state, op) == (new_state, None)
    else:
        assert MOESI().on_cpu(state, op) == (None, bus_tx)


@pytest.mark.parametrize("row", FILL_ROWS, ids=lambda row: f"{row[0]}-{row[1]}")
def test_fill_row(row):
    bus_tx, _, new_state = row
    for shared in fill_cases(row):
        assert MOESI().on_fill(bus_tx, shared) == new_state


@pytest.mark.parametrize("row", SNOOP_ROWS, ids=lambda row: f"{row[0]}-{row[1]}")
def test_snoop_row(row):
    state, bus_tx, new_state, supply, write_back, _ = row
    if new_state == "報錯":
        with pytest.raises(ValueError):
            MOESI().on_snoop(state, bus_tx)
    else:
        expected = (new_state, YES_NO[supply], YES_NO[write_back])
        assert MOESI().on_snoop(state, bus_tx) == expected


@pytest.mark.parametrize("row", EVICT_ROWS, ids=lambda row: row[0])
def test_evict_row(row):
    state, write_back = row
    assert MOESI().on_evict(state) is YES_NO[write_back]


def test_state_table_matches_what_the_checker_derives():
    """§1's 'writable' and 'dirty' columns follow from on_cpu and on_evict."""
    for state, _, _, writable, dirty in doc_table("1."):
        _, bus_tx = MOESI().on_cpu(state, "write")
        assert (bus_tx is None) is YES_NO[writable]
        assert MOESI().on_evict(state) is YES_NO[dirty]


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("bus_tx", SNOOPED)
def test_snoop_replies_follow_bus_rules(state, bus_tx):
    """cache_and_bus.md §3.6: only dirty lines supply; never for BusUpgr."""
    protocol = MOESI()
    try:
        _, supply, write_back = protocol.on_snoop(state, bus_tx)
    except ValueError:
        return
    assert not supply or protocol.on_evict(state)
    assert not (supply and bus_tx == "BusUpgr")
    assert not write_back or supply


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("bus_tx", SNOOPED)
def test_snoop_never_raises_a_state(state, bus_tx):
    """A queued request must not turn into a hit while it waits (§3.5)."""
    protocol = MOESI()
    try:
        new_state, _, _ = protocol.on_snoop(state, bus_tx)
    except ValueError:
        return
    for op in OPS:
        was_hit = protocol.on_cpu(state, op)[1] is None
        assert was_hit or protocol.on_cpu(new_state, op)[1] is not None


def test_methods_are_pure_functions():
    protocol = MOESI()
    calls = [
        *[(protocol.on_cpu, (s, op)) for s in STATES for op in OPS],
        *[(protocol.on_fill, (tx, shared)) for tx in SNOOPED for shared in (False, True)],
        *[(protocol.on_snoop, (s, tx)) for s in STATES for tx in ("BusRd", "BusRdX")],
        *[(protocol.on_evict, (s,)) for s in STATES],
    ]
    first = [method(*args) for method, args in calls]
    assert [method(*args) for method, args in calls] == first
    assert vars(protocol) == {}


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("on_cpu", ("X", "read")),
        ("on_cpu", ("E", "fetch")),
        ("on_fill", ("WriteBack", False)),
        ("on_snoop", ("O", "WriteBack")),
        ("on_snoop", ("X", "BusRd")),
        ("on_evict", ("X",)),
    ],
)
def test_unknown_inputs_are_rejected(method, args):
    with pytest.raises(ValueError):
        getattr(MOESI(), method)(*args)


def first_word(cell: str) -> str:
    """'BusRd`（DMEM 供應）' -> 'BusRd'; '—（hit…）' -> '—': drop the explanation."""
    return re.match(r"[A-Za-z]+|—", cell).group()


def test_s5_example_walkthrough():
    """Replay §6 with two caches holding the same line."""
    protocol = MOESI()
    states = ["I", "I"]
    steps = [(0, "write"), (1, "read"), (0, "write"), (1, "read")]
    expected = [row for row in doc_table("6.") if row[1]]  # skip the initial row
    for (hart, op), row in zip(steps, expected, strict=True):
        new_state, bus_tx = protocol.on_cpu(states[hart], op)
        if bus_tx is None:
            assert first_word(row[1]) == "—"
            states[hart] = new_state
        else:
            assert bus_tx == first_word(row[1])
            other = 1 - hart
            shared = states[other] != protocol.INVALID
            states[other], _, _ = protocol.on_snoop(states[other], bus_tx)
            states[hart] = protocol.on_fill(bus_tx, shared)
        assert states == [first_word(row[2]), first_word(row[3])]


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("bus_tx", SNOOPED)
def test_snoops_never_write_back(state, bus_tx):
    """§4: the dirty line only moves between M and O, so writebacks_snoop stays 0."""
    try:
        _, _, write_back = MOESI().on_snoop(state, bus_tx)
    except ValueError:
        return
    assert write_back is False
