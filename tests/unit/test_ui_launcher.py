"""Check the launcher's choices and flow without showing the pygame window.

Each test uses its own project root in tmp_path, so build/launcher.json in
the real project is never touched.
"""

import shutil
import tkinter as tk
from pathlib import Path

import pytest

from rvcoh.config import Config
from ui import launcher
from ui.launcher import (
    NO_GCC,
    NO_SCENARIO,
    Launcher,
    build_program,
    find_scenarios,
    load_settings,
    save_settings,
)
from ui.toolchain import GCC_NAME, RUNTIME_DIR

ROOT = Path(__file__).resolve().parents[2]
TWO_HARTS_ELF = ROOT / "programs/scenarios/two_harts/main.elf"
GCC = shutil.which(GCC_NAME)


@pytest.fixture
def project(tmp_path):
    """A project root with one scenario: demo/main.c and a 2-core config."""
    shutil.copytree(ROOT / RUNTIME_DIR, tmp_path / RUNTIME_DIR)
    demo = tmp_path / "programs/scenarios/demo"
    demo.mkdir(parents=True)
    (demo / "main.c").write_text("int main(void) { return 0; }\n")
    (demo / "config.yaml").write_text("system:\n  num_cores: 2\n  protocol: MESI\n")
    return tmp_path


def test_real_scenarios_are_found():
    assert {"two_harts", "hello_harts"} <= set(find_scenarios(ROOT))


def test_settings_round_trip_and_broken_file(tmp_path):
    assert load_settings(tmp_path) == {}
    save_settings(tmp_path, {"gcc": "C:/gcc.exe", "program": "a.c"})
    assert load_settings(tmp_path) == {"gcc": "C:/gcc.exe", "program": "a.c"}
    (tmp_path / "build/launcher.json").write_text("{not json")
    assert load_settings(tmp_path) == {}


def test_elf_is_used_without_compiling(tmp_path):
    result = build_program(TWO_HARTS_ELF, "no_such_gcc.exe", tmp_path)
    assert result.ok and result.elf == TWO_HARTS_ELF


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("missing.elf", "ELF not found"),
        ("missing.c", "C file not found"),
        ("a.txt", "choose a .c or .elf"),
    ],
)
def test_bad_program_choices_are_reported(tmp_path, name, message):
    result = build_program(tmp_path / name, "", tmp_path)
    assert not result.ok and message in result.log


def test_missing_gcc_explains_what_to_do(project):
    source = project / "programs/scenarios/demo/main.c"
    result = build_program(source, str(project / "no_such_gcc.exe"), project)
    assert not result.ok and result.log == NO_GCC


def test_picking_a_scenario_fills_program_and_config(window, project):
    view = Launcher(window, project)
    view.scenario.set("demo")
    view.pick_scenario()
    assert Path(view.program.get()) == project / "programs/scenarios/demo/main.c"
    config = view.form.read()
    assert config.system.num_cores == 2 and config.system.protocol == "MESI"


def test_run_hides_launcher_runs_demo_and_remembers(window, project, monkeypatch):
    shown = []
    window.deiconify()

    def fake_run_window(app, title):
        shown.append((app, title, window.state()))

    monkeypatch.setattr(launcher, "run_window", fake_run_window)
    view = Launcher(window, project)
    view.program.set(str(TWO_HARTS_ELF))
    view.form.show(Config.from_mapping({"system": {"num_cores": 2}}))
    view.run()
    [(app, title, state_while_running)] = shown
    assert len(app.system.harts) == 2 and title == "rvcoh - main.elf"
    assert state_while_running == "withdrawn" and window.state() == "normal"
    settings = load_settings(project)
    assert settings["program"] == str(TWO_HARTS_ELF)
    assert Config.from_mapping(settings["config"]) == app.config
    again = Launcher(tk.Toplevel(window), project)
    assert again.form.read() == app.config and again.scenario.get() == NO_SCENARIO


def test_invalid_config_stops_before_compiling(window, project, monkeypatch):
    monkeypatch.setattr(launcher, "run_window", lambda app, title: pytest.fail("must not run"))
    view = Launcher(window, project)
    view.program.set(str(TWO_HARTS_ELF))
    view.form.variables["dmem.latency"].set("0")
    view.run()
    assert "error: config: dmem.latency must be at least 1" in view.log.get("1.0", "end")


def test_settings_write_failure_still_runs_existing_elf(window, project, monkeypatch):
    shown = []
    monkeypatch.setattr(launcher, "run_window", lambda app, title: shown.append(title))
    (project / "build").touch()
    view = Launcher(window, project)
    view.program.set(str(TWO_HARTS_ELF))
    view.run()
    assert shown == ["rvcoh - main.elf"]
    assert "warning: cannot save launcher settings" in view.log.get("1.0", "end")


def test_yaml_write_failure_is_shown_in_log(window, project, monkeypatch):
    missing = project / "missing" / "config.yaml"
    monkeypatch.setattr(launcher.filedialog, "asksaveasfilename", lambda **kwargs: str(missing))
    view = Launcher(window, project)
    view.save_yaml()
    assert f"error: cannot save {missing}" in view.log.get("1.0", "end")


@pytest.mark.skipif(GCC is None, reason=f"{GCC_NAME} is not on PATH")
def test_compile_error_is_shown_in_red(window, project):
    bad = project / "programs/scenarios/demo/main.c"
    bad.write_text("int main(void) { return x; }\n")
    view = Launcher(window, project)
    view.program.set(str(bad))
    assert not view.compile().ok
    red = view.log.tag_ranges("error")
    pairs = zip(red[::2], red[1::2], strict=True)
    red_text = "".join(view.log.get(start, end) for start, end in pairs)
    assert "undeclared" in red_text and "error: GCC failed" in red_text
    assert "-march=rv32ima" not in red_text  # the command line stays black
