"""Check ELF loading, bounded stepping and error reporting through the CLI."""

from pathlib import Path

import pytest

from rvcoh.__main__ import load_program, main

SCENARIO = Path(__file__).resolve().parents[2] / "programs/scenarios/simple_memory"


@pytest.mark.parametrize("absolute", [False, True], ids=["relative", "absolute"])
def test_run_receives_absolute_elf_path(tmp_path, monkeypatch, capsys, absolute):
    elf_path = tmp_path / "case with spaces" / "main.elf"
    elf_path.parent.mkdir()
    elf_path.write_bytes((SCENARIO / "main.elf").read_bytes())
    argument = elf_path if absolute else elf_path.relative_to(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", str(argument)])

    main()

    output = capsys.readouterr().out
    assert f"ELF path: {elf_path}" in output
    assert "Loaded 2 segments; entry=0x00000000" in output
    assert "Hart 0: PC=0x00000000" in output
    assert "Hart 1:" not in output
    assert "Paused after 0 rounds" in output


def test_config_and_bounded_execution(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(SCENARIO / "main.elf"),
            "--config",
            str(SCENARIO / "config.yaml"),
            "--steps",
            "17",
        ],
    )
    main()
    output = capsys.readouterr().out
    assert "Hart 0: PC=0x0000000c, a0=0x00000000" in output
    assert "Hart 1:" not in output
    assert "not program exit" in output


@pytest.mark.parametrize("steps", ["-1", "invalid"])
def test_invalid_steps(monkeypatch, steps):
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", "unused.elf", "--steps", steps])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2


def test_missing_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", str(tmp_path / "missing.elf")])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    assert "error:" in capsys.readouterr().err


def test_malformed_yaml_reports_error(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "bad.yaml"
    config_path.write_text("system: [", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["rvcoh", "run", "unused.elf", "--config", str(config_path)])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    assert "error:" in capsys.readouterr().err


def test_ecall_exits_successfully(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(SCENARIO / "main.elf"),
            "--config",
            str(SCENARIO / "config.yaml"),
            "--steps",
            "18",
        ],
    )
    main()
    output = capsys.readouterr()
    assert output.err == ""
    assert "Hart 0: exited, exit_code=0" in output.out
    assert "Program exited: all Harts finished." in output.out
    assert "Paused after" not in output.out


def test_nonzero_hart_exit_is_cli_failure(monkeypatch, capsys):
    def load_failed_case(path, config):
        image, harts = load_program(path, config)
        harts[0].dmem.write(image.symbols["result"], 9, 4)
        return image, harts

    monkeypatch.setattr("rvcoh.__main__.load_program", load_failed_case)
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(SCENARIO / "main.elf"),
            "--steps",
            "64",
        ],
    )
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    output = capsys.readouterr()
    assert "exit_code=1" in output.out
    assert "non-zero code" in output.err
