"""Check per-Hart byte buffering independently of terminal rendering."""

from rvcoh.console import Console


def test_interleaved_harts_keep_independent_lines():
    console = Console()
    console.write(0, b"hel")
    console.write(1, b"other\n")
    console.write(0, b"lo\n\ntail")
    assert console.drain_lines() == [(1, b"other"), (0, b"hello"), (0, b"")]
    assert console.pending == {0: b"tail", 1: b""}
    console.flush(0)
    console.flush(1)
    assert console.drain_lines() == [(0, b"tail")]
    assert console.drain_lines() == []
    assert console.pending == {}


def test_split_utf8_and_binary_bytes_are_preserved():
    console = Console()
    data = "你好".encode()
    console.write(0, data[:1])
    console.write(0, data[1:] + b"\x00\xff\n")
    assert console.drain_lines() == [(0, data + b"\x00\xff")]
