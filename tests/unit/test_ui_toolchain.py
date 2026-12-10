"""Check how the launcher calls GCC; the real compiles skip when GCC is missing."""

import shutil
from pathlib import Path

import pytest

from rvcoh.config import Config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System
from ui.toolchain import (
    GCC_NAME,
    RUNTIME_DIR,
    compile_c,
    find_gcc,
    gcc_command,
    output_path,
    relative_to_root,
)

ROOT = Path(__file__).resolve().parents[2]
GCC = shutil.which(GCC_NAME)
needs_gcc = pytest.mark.skipif(GCC is None, reason=f"{GCC_NAME} is not on PATH")

PROGRAM = """#include "rvcoh.h"
int answer = 0;
int main(int hart_id, int num_harts) {
    if (hart_id == 0)
        answer = 6 * 7 + num_harts;
    return 0;
}
"""


@pytest.fixture
def project(tmp_path):
    """A small project root with the runtime, like the real one."""
    shutil.copytree(ROOT / RUNTIME_DIR, tmp_path / RUNTIME_DIR)
    return tmp_path


def test_command_links_runtime_first_with_relative_paths(project):
    source = project / "programs/scenarios/demo/main.c"
    elf = output_path(source, project)
    command = gcc_command("gcc", source, elf, project)
    inputs = [arg for arg in command if arg.endswith((".S", ".c"))]
    assert inputs == [
        f"{RUNTIME_DIR}/crt0.S",
        f"{RUNTIME_DIR}/mini_lib.c",
        "programs/scenarios/demo/main.c",
    ]
    assert command[command.index("-o") + 1] == "build/demo.elf"
    assert f"-fdebug-prefix-map={project}=." in command
    assert f"-fdebug-prefix-map={project.as_posix()}=." in command
    assert {"-march=rv32ima", "-mabi=ilp32", "-O1", "-g"} <= set(command)


def test_output_name_uses_the_folder_for_main_c(project):
    assert output_path(project / "a/two_harts/main.c", project) == project / "build/two_harts.elf"
    assert output_path(project / "a/counter.c", project) == project / "build/counter.elf"


def test_file_outside_the_root_keeps_its_absolute_path(project, tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere") / "x.c"
    assert relative_to_root(outside, project) == outside.resolve().as_posix()


def test_find_gcc_uses_only_an_existing_configured_path(tmp_path):
    fake = tmp_path / "gcc.exe"
    assert find_gcc(str(fake)) is None
    fake.write_bytes(b"")
    assert find_gcc(str(fake)) == str(fake)
    assert find_gcc("") == shutil.which(GCC_NAME)


def test_missing_gcc_is_reported_not_raised(project):
    source = project / "main.c"
    source.write_text(PROGRAM)
    result = compile_c(source, str(project / "no_such_gcc.exe"), project)
    assert not result.ok and result.elf is None
    assert "cannot run GCC" in result.log


def test_build_path_conflict_is_reported(project):
    (project / "build").touch()
    result = compile_c(project / "main.c", GCC_NAME, project)
    assert not result.ok and result.elf is None
    assert "cannot create" in result.log


@needs_gcc
@pytest.mark.parametrize("num_cores", [1, 2])
def test_compiled_program_runs_and_names_relative_sources(project, num_cores):
    source = project / "programs/demo/main.c"
    source.parent.mkdir(parents=True)
    source.write_text(PROGRAM)
    result = compile_c(source, GCC, project)
    assert result.ok, result.log
    image = ELFLoader.from_file(result.elf).parse()
    paths = {line.path for line in image.line_table.lines if line is not None}
    assert "programs/demo/main.c" in paths
    assert all((project / path).is_file() for path in paths)
    system = System(Config.from_mapping({"system": {"num_cores": num_cores}}), image)
    assert system.run(20000) < 20000
    assert system.finished and not system.failed
    assert system.debug_read(image.symbols["answer"], 4) == 42 + num_cores


@needs_gcc
def test_compile_error_returns_gcc_message(project):
    source = project / "bad.c"
    source.write_text("int main(void) { int x = 1 return x; }\n")
    result = compile_c(source, GCC, project)
    assert not result.ok and result.elf is None
    assert "bad.c:1:" in result.log and "error" in result.log
    assert "GCC failed" in result.log
