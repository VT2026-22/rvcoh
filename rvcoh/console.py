"""A simulated stdout device that buffers independent lines for each Hart."""


class Console:
    """Collect raw bytes without performing host terminal I/O."""

    def __init__(self):
        self.pending: dict[int, bytes] = {}  # each Hart's text before its next newline
        self.lines: list[tuple[int, bytes]] = []  # finished lines in the order they completed

    def write(self, hart_id: int, data: bytes) -> None:
        """Combine writes from one Hart and publish complete lines."""
        parts = (self.pending.get(hart_id, b"") + data).split(b"\n")
        self.lines.extend((hart_id, line) for line in parts[:-1])
        self.pending[hart_id] = parts[-1]

    def flush(self, hart_id: int) -> None:
        """Publish a trailing partial line when its Hart exits."""
        tail = self.pending.pop(hart_id, b"")
        if tail:
            self.lines.append((hart_id, tail))

    def drain_lines(self) -> list[tuple[int, bytes]]:
        """Transfer completed lines to the CLI or UI without replaying them."""
        lines = self.lines
        self.lines = []
        return lines
