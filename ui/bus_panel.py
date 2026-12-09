"""Read-only view of the shared bus and a bounded list of recent selections."""

from collections import deque
from dataclasses import dataclass

from rvcoh.bus import Bus
from rvcoh.snoop_bus import BusRequest, SnoopBus
from ui.theme import DIM_TEXT, HIGHLIGHT, PADDING, SMALL_LINE_HEIGHT, TEXT, draw_panel, draw_text

HISTORY_SIZE = 6


@dataclass(frozen=True)
class Transfer:
    """The fields that stay fixed once the bus selects a request."""

    hart: int
    kind: str
    address: int
    source: str
    selected: int
    ready: int
    victim_write_back: bool

    @classmethod
    def from_request(cls, request: BusRequest) -> "Transfer":
        assert request.selected_cycle is not None
        assert request.ready_cycle is not None and request.bus_tx is not None
        source = "DMEM"
        if request.bus_tx == "BusUpgr":
            source = "none (permission only)"
        elif request.supplier is not None:
            source = f"H{request.supplier} L1 (snoop)"
        return cls(
            request.hart_id,
            request.bus_tx,
            request.address,
            source,
            request.selected_cycle,
            request.ready_cycle,
            request.write_back,
        )


def queued_requests(bus: SnoopBus) -> list[BusRequest]:
    """List pending requests in the order round-robin would consider them next."""
    count = len(bus.queue)
    waiting = []
    for offset in range(1, count + 1):
        hart = (bus.last_selected + offset) % count
        request = bus.queue[hart]
        if request is not None and not request.cancelled:
            waiting.append(request)
    return waiting


class BusPanel:
    """Observe selections at each step, even when several cycles share a frame."""

    def __init__(self) -> None:
        self.recent: deque[Transfer] = deque(maxlen=HISTORY_SIZE)

    def observe(self, bus: SnoopBus | Bus, cycle: int) -> None:
        if not isinstance(bus, SnoopBus):
            return  # The functional model goes directly to DMEM.
        request = bus.active
        if request is not None and request.selected_cycle == cycle:
            if not self.recent or self.recent[0].selected != cycle:
                self.recent.appendleft(Transfer.from_request(request))

    def draw(self, surface, fonts, area, bus: SnoopBus | Bus, cycle: int) -> None:
        draw_panel(surface, area)
        x, top = area.left + PADDING, area.top + PADDING
        draw_text(surface, fonts.title, "BUS", (x, top))
        if not isinstance(bus, SnoopBus):
            draw_text(surface, fonts.small, "Direct DMEM (golden model)", (x, top + 29), DIM_TEXT)
            draw_text(surface, fonts.small, "No cache or snooping", (x, top + 47), DIM_TEXT)
            return
        active = bus.active
        if active is None:
            rows = [("Idle (no active transfer)", DIM_TEXT)]
        else:
            transfer = Transfer.from_request(active)
            rows = [
                (f"{transfer.kind}  H{transfer.hart}  0x{transfer.address:08x}", HIGHLIGHT),
                (f"Data from: {transfer.source}", TEXT),
                (f"Selected {transfer.selected} / ready {transfer.ready}", TEXT),
                (f"Wait: {max(0, transfer.ready - cycle)} cycles", DIM_TEXT),
            ]
            if transfer.victim_write_back:
                rows.append(("Dirty victim written to DMEM", DIM_TEXT))
        self._draw_rows(surface, fonts, x, top + 29, rows)
        waiting = [
            (f"H{request.hart_id}  {request.op:<5}  0x{request.address:08x}", TEXT)
            for request in queued_requests(bus)
        ]
        self._draw_section(surface, fonts, x, top + 132, "Queue / round-robin", waiting)
        recent = [
            (f"{t.selected:>5}  H{t.hart} {t.kind:<7}  0x{t.address:08x}", TEXT)
            for t in self.recent
        ]
        self._draw_section(surface, fonts, x, top + 253, "Recent starts (cycle)", recent)
        notes = [
            ("BusRd     fetch for read", DIM_TEXT),
            ("BusRdX    fetch for write", DIM_TEXT),
            ("BusUpgr   request write permission", DIM_TEXT),
        ]
        self._draw_rows(surface, fonts, x, top + 430, notes)

    @staticmethod
    def _draw_rows(surface, fonts, x, y, rows) -> None:
        for row, (text, color) in enumerate(rows):
            draw_text(surface, fonts.small, text, (x, y + row * SMALL_LINE_HEIGHT), color)

    def _draw_section(self, surface, fonts, x, y, title, rows) -> None:
        draw_text(surface, fonts.text, title, (x, y))
        self._draw_rows(surface, fonts, x, y + 25, rows or [("None", DIM_TEXT)])
