"""Check ELF path forwarding through the emulator CLI stub."""

import pytest

from rvcoh.__main__ import main


@pytest.mark.parametrize("absolute", [False, True], ids=["relative", "absolute"])
def test_run_receives_absolute_elf_path(tmp_path, monkeypatch, capsys, absolute):
    elf_path = tmp_path / "case with spaces" / "main.elf"
    argument = elf_path if absolute else elf_path.relative_to(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", str(argument)])

    main()

    output = capsys.readouterr().out
    assert f"[stub] ELF path: {elf_path}" in output
    assert "ELF loading and Hart execution are not implemented." in output
