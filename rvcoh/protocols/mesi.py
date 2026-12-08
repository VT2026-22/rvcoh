"""The MESI coherence protocol: Modified, Exclusive, Shared, Invalid.

Each L1 cache line is in one of four states:

- M (Modified): only this cache has the line, and it has been written;
  DMEM is stale.
- E (Exclusive): only this cache has the line, and it equals DMEM. A write
  turns it into M without using the bus.
- S (Shared): one or more caches have a clean copy, equal to DMEM.
- I (Invalid): this cache does not hold the line.

This class only answers questions; it never stores anything. The cache and
the bus call its four methods and apply the answers. Every branch below is
one row of the tables in docs/protocols/mesi.md, in the same order.
"""


class MESI:
    """State-transition rules of MESI, one method per kind of event."""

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
        if state == "M":
            return "M", None
        raise ValueError(f"unknown MESI state {state!r}")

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

        Returns (new_state, supply_data, write_back).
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
            raise ValueError("BusUpgr while this cache holds E: another cache had S")
        if state == "M" and bus_tx == "BusRd":
            return "S", True, True  # supply the data and update DMEM
        if state == "M" and bus_tx == "BusRdX":
            return "I", True, False  # supply the data; the new owner keeps it dirty
        if state == "M":
            raise ValueError("BusUpgr while this cache holds M: another cache had S")
        raise ValueError(f"unknown MESI state {state!r}")

    def on_evict(self, state: str) -> bool:
        """My line is being replaced: must it be written back to DMEM?"""
        if state == "M":
            return True
        if state in ("E", "S", "I"):
            return False
        raise ValueError(f"unknown MESI state {state!r}")
