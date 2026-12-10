"""The MOESI coherence protocol: Modified, Owned, Exclusive, Shared, Invalid.

Each L1 cache line is in one of five states:

- M (Modified): only this cache has the line, and it has been written;
  DMEM is stale.
- O (Owned): this cache is responsible for a dirty line that other caches
  may also hold in S. It supplies the data when others read; DMEM stays
  stale until the O line is evicted.
- E (Exclusive): only this cache has the line, and it equals DMEM. A write
  turns it into M without using the bus.
- S (Shared): one or more caches have a clean copy of the latest data.
- I (Invalid): this cache does not hold the line.

Compared with MESI, the only change is O: when another cache reads a line
in M, MESI writes it back to DMEM; MOESI keeps it dirty in O instead.

This class only answers questions; it never stores anything. The cache and
the bus call its four methods and apply the answers. Every branch below is
one row of the tables in docs/protocols/moesi.md, in the same order.
"""


class MOESI:
    """State-transition rules of MOESI, one method per kind of event."""

    INVALID = "I"  # state of an empty or invalidated line

    def on_cpu(self, state: str, op: str) -> tuple[str | None, str | None]:
        """My Hart reads or writes.

        Returns (new_state, None) on a hit, or (None, bus_tx) when the
        access must go to the bus first.
        """
        if op not in ("read", "write"):
            raise ValueError(f"unknown CPU operation {op!r}")
        if state == "I" and op == "read":
            return None, "BusRd"
        if state == "I" and op == "write":
            return None, "BusRdX"
        if state == "S" and op == "read":
            return "S", None
        if state == "S" and op == "write":
            return None, "BusUpgr"  # data is already up to date; ask for ownership only
        if state == "E" and op == "read":
            return "E", None
        if state == "E" and op == "write":
            return "M", None  # nobody else has the line: no bus transaction needed
        if state == "O" and op == "read":
            return "O", None
        if state == "O" and op == "write":
            return None, "BusUpgr"  # others may hold S: invalidate them first
        if state == "M":
            return "M", None
        raise ValueError(f"unknown MOESI state {state!r}")

    def on_fill(self, bus_tx: str, shared: bool) -> str:
        """My own transaction was selected: the new state of my line.

        `shared` is True when another cache held the line before the snoop.
        """
        if bus_tx == "BusRd" and not shared:
            return "E"
        if bus_tx == "BusRd":
            return "S"
        if bus_tx in ("BusRdX", "BusUpgr"):
            return "M"
        raise ValueError(f"{bus_tx!r} does not fill a line")

    def on_snoop(self, state: str, bus_tx: str) -> tuple[str, bool, bool]:
        """Another cache's transaction was selected.

        Returns (new_state, supply_data, write_back). MOESI never writes
        back on a snoop: the dirty line only moves between M and O.
        """
        if bus_tx not in ("BusRd", "BusRdX", "BusUpgr"):
            raise ValueError(f"{bus_tx!r} is not snooped")
        if state == "I":
            return "I", False, False
        if state == "S" and bus_tx == "BusRd":
            return "S", False, False
        if state == "S":
            return "I", False, False  # BusRdX or BusUpgr: someone else will write
        if state == "E" and bus_tx == "BusRd":
            return "S", False, False  # clean: DMEM supplies the data
        if state == "E" and bus_tx == "BusRdX":
            return "I", False, False  # clean: nothing to write back
        if state == "E":
            raise ValueError("BusUpgr while this cache holds E: another cache had S or O")
        if state == "O" and bus_tx == "BusRd":
            return "O", True, False  # one more reader; DMEM stays stale
        if state == "O" and bus_tx == "BusRdX":
            return "I", True, False  # supply; the new M owner keeps it dirty
        if state == "O":
            return "I", False, False  # BusUpgr: the sender's S copy is already up to date
        if state == "M" and bus_tx == "BusRd":
            return "O", True, False  # supply without writing back (MESI writes back)
        if state == "M" and bus_tx == "BusRdX":
            return "I", True, False  # supply; the new owner keeps it dirty
        if state == "M":
            raise ValueError("BusUpgr while this cache holds M: another cache had S")
        raise ValueError(f"unknown MOESI state {state!r}")

    def on_evict(self, state: str) -> bool:
        """My line is being replaced: must it be written back to DMEM?"""
        if state in ("M", "O"):
            return True
        if state in ("E", "S", "I"):
            return False
        raise ValueError(f"unknown MOESI state {state!r}")
