"""Exercise runtime string output and stack-backed putchar through a real ELF."""

from dataclasses import replace
from pathlib import Path

import pytest

from rvcoh.__main__ import main, run_and_print_output
from rvcoh.config import load_config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System

CASE_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/hello_harts"
EXPECTED = [
    (0, b"Hello from Hart 0"),
    (1, b"Hello from Hart 1"),
    (0, b"OK"),
    (1, b"OK"),
    (0, b"done"),
    (1, b"done"),
]


@pytest.mark.parametrize("latency", [1, 3, 20])
def test_print_elf_exits_and_preserves_output_across_run_calls(latency, capsys):
    config = load_config(CASE_PATH / "config.yaml")
    config = replace(config, dmem=replace(config.dmem, latency=latency))
    system = System(config, ELFLoader.from_file(CASE_PATH / "main.elf").parse())
    lines = []
    for _ in range(4096):
        system.run(1)
        lines.extend(system.console.drain_lines())
        if system.finished:
            break
    assert system.finished and not system.failed
    assert [hart.exit_code for hart in system.harts] == [0, 0]
    assert lines == EXPECTED
    assert system.console.pending == {}
    assert not system.bus.pending and not system.dmem.pending
    assert capsys.readouterr().out == ""  # core 不直接 print
    if latency == 20:
        assert system.cycle == 880


def test_cli_prints_tagged_lines_once(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(CASE_PATH / "main.elf"),
            "--config",
            str(CASE_PATH / "config.yaml"),
            "--steps",
            "4096",
        ],
    )
    main()
    output = capsys.readouterr()
    lines = [line for line in output.out.splitlines() if line.startswith("[hart ")]
    assert lines == [f"[hart {hart_id}] {data.decode()}" for hart_id, data in EXPECTED]
    assert "Program exited: all Harts finished." in output.out
    assert output.err == ""


def test_cli_preserves_completed_output_on_error(monkeypatch, capsys):
    config = load_config(CASE_PATH / "config.yaml")
    system = System(config, ELFLoader.from_file(CASE_PATH / "main.elf").parse())

    def fail(steps):
        system.console.write(0, b"before error\nunfinished")
        raise ValueError("bad instruction")

    monkeypatch.setattr(system, "run", fail)
    with pytest.raises(ValueError, match="bad instruction"):
        run_and_print_output(system, 10)
    assert capsys.readouterr().out == "[hart 0] before error\n"
    assert system.console.pending == {0: b"unfinished"}
    assert system.console.lines == []
