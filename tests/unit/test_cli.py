"""Check ELF loading, bounded stepping and error reporting through the CLI."""

from pathlib import Path

import pytest

from rvcoh.__main__ import main
from rvcoh.config import Config
from rvcoh.elf_loader import ELFImage
from rvcoh.system import System

SCENARIO = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts"


def test_main_passes_parsed_inputs_to_system(monkeypatch):
    calls = []

    def create_system(config, image):
        assert isinstance(config, Config) and isinstance(image, ELFImage)
        assert config.system.num_cores == 2
        assert image.entry_point == 0 and len(image.segments) == 2
        system = System(config, image)

        def run(steps):
            calls.append(steps)
            return 0

        monkeypatch.setattr(system, "run", run)
        return system

    monkeypatch.setattr("rvcoh.__main__.System", create_system)
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(SCENARIO / "main.elf"),
            "--config",
            str(SCENARIO / "config.yaml"),
            "--steps",
            "64",
        ],
    )
    main()
    assert calls == [64]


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
    assert "Paused after 0 cycles" in output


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
            "1",
        ],
    )
    main()
    output = capsys.readouterr().out
    assert "Hart 0: PC=0x00000004, a0=0x00000000" in output
    assert "Hart 1: PC=0x00000004, a0=0x00000001" in output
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
            "4096",
        ],
    )
    main()
    output = capsys.readouterr()
    assert output.err == ""
    assert "Hart 0: exited, exit_code=0" in output.out
    assert "Hart 1: exited, exit_code=0" in output.out
    assert "[hart 0] My Hart ID: 0" in output.out
    assert "[hart 1] My Hart ID: 1" in output.out
    assert "Program exited: all Harts finished." in output.out
    assert "Paused after" not in output.out


def test_nonzero_hart_exit_is_cli_failure(monkeypatch, capsys, image_with_word):
    def load_failed_case(config, image):
        image = image_with_word(image, image.symbols["results"], 9)
        return System(config, image)

    monkeypatch.setattr("rvcoh.__main__.System", load_failed_case)
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(SCENARIO / "main.elf"),
            "--config",
            str(SCENARIO / "config.yaml"),
            "--steps",
            "4096",
        ],
    )
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    output = capsys.readouterr()
    assert "exit_code=1" in output.out
    assert "non-zero code" in output.err


def test_headless_runs_to_the_end_and_prints_statistics(monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv",
        [
            "rvcoh",
            "run",
            str(SCENARIO / "main.elf"),
            "--config",
            str(SCENARIO / "config.yaml"),
            "--headless",
        ],
    )
    main()
    output = capsys.readouterr().out
    assert "Program exited: all Harts finished." in output
    assert "finished: True" in output
    assert "total.misses: " in output
    assert "cross-checks: all pass" in output
