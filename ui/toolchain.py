"""Turn one C file into an ELF with the xPack RISC-V GCC (docs/platform.md §1).

The launcher calls this before it starts a simulation. The C file is linked
with the runtime (crt0.S, mini_lib.c, link.ld) using the same flags as the
scenario GUIDEs, in one gcc call, so the ELF puts code in IMEM and data in
DMEM exactly like the committed examples.

GCC runs in the project root and gets paths relative to it, and
-fdebug-prefix-map turns the root into ".": the line table then names files
like "programs/scenarios/two_harts/main.c", which the UI reads relative to
the project root (D065). A C file outside the project keeps its absolute
path, which also works on the computer that compiled it.

The ELF goes into build/ (ignored by git), named after the C file.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

GCC_NAME = "riscv-none-elf-gcc"
COMPILE_SECONDS = 60  # a demo program compiles in about a second
RUNTIME_DIR = "programs/runtime"
BUILD_DIR = "build"

# docs/platform.md §1, plus warnings that help students find their mistakes.
TARGET_FLAGS = [
    "-march=rv32ima",
    "-mabi=ilp32",
    "-O1",
    "-g",
    "-ffreestanding",
    "-nostdlib",
    "-msmall-data-limit=0",
    "-mno-relax",
    "-ffunction-sections",
    "-fdata-sections",
    "-Wall",
    "-Wextra",
]


@dataclass(frozen=True)
class CompileResult:
    """What one compile produced: the ELF if it worked, and everything GCC printed."""

    ok: bool
    elf: Path | None
    log: str


def find_gcc(configured: str = "") -> str | None:
    """The GCC to use: the configured path if it exists, else the one on PATH."""
    if configured:
        return configured if Path(configured).is_file() else None
    return shutil.which(GCC_NAME)


def output_path(source: Path, root: Path) -> Path:
    """build/<name>.elf; scenarios are all main.c, so their folder name is used."""
    name = source.parent.name if source.stem == "main" else source.stem
    return root / BUILD_DIR / f"{name}.elf"


def relative_to_root(path: Path, root: Path) -> str:
    """The path as GCC should see it: relative to the root when it is inside."""
    path = path.resolve()
    if path.is_relative_to(root.resolve()):
        return path.relative_to(root.resolve()).as_posix()
    return path.as_posix()


def gcc_command(gcc: str, source: Path, elf: Path, root: Path) -> list[str]:
    """The full gcc command line: runtime first, so _start is at address 0."""
    prefix_maps = [f"-fdebug-prefix-map={root}=.", f"-fdebug-prefix-map={root.as_posix()}=."]
    return [
        gcc,
        *TARGET_FLAGS,
        *prefix_maps,
        "-I",
        RUNTIME_DIR,
        "-Wl,--gc-sections",
        "-T",
        f"{RUNTIME_DIR}/link.ld",
        f"{RUNTIME_DIR}/crt0.S",
        f"{RUNTIME_DIR}/mini_lib.c",
        relative_to_root(source, root),
        "-o",
        relative_to_root(elf, root),
    ]


def compile_c(source: Path, gcc: str, root: Path) -> CompileResult:
    """Compile and link one C file; on failure the log holds GCC's error messages."""
    elf = output_path(source, root)
    command = gcc_command(gcc, source, elf, root)
    shown = " ".join(command)
    try:
        elf.parent.mkdir(exist_ok=True)
    except OSError as error:
        return CompileResult(False, None, f"error: cannot create {elf.parent}: {error}\n")
    try:
        done = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            encoding="utf-8",  # GCC quotes names with UTF-8 characters
            errors="replace",
            timeout=COMPILE_SECONDS,
        )
    except OSError as error:
        return CompileResult(False, None, f"$ {shown}\nerror: cannot run GCC: {error}\n")
    except subprocess.TimeoutExpired:
        return CompileResult(False, None, f"$ {shown}\nerror: GCC took over {COMPILE_SECONDS} s\n")
    log = f"$ {shown}\n{done.stdout}{done.stderr}"
    if done.returncode != 0:
        log += f"error: GCC failed (exit code {done.returncode})\n"
        return CompileResult(False, None, log)
    return CompileResult(True, elf, log + f"OK: {relative_to_root(elf, root)}\n")
