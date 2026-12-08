"""Check the Hart panel: instruction text, changed registers and the C source pane."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from pathlib import Path  # noqa: E402

import pygame  # noqa: E402
import pytest  # noqa: E402

from rvcoh.config import Config  # noqa: E402
from rvcoh.debug_line import SourceLine  # noqa: E402
from rvcoh.elf_loader import ELFImage, ELFLoader, ELFSegment  # noqa: E402
from ui.app import App  # noqa: E402
from ui.cache_panel import CachePanel  # noqa: E402
from ui.core_panel import CorePanel, SourceFiles, current_instruction  # noqa: E402
from ui.layout import make_layout  # noqa: E402
from ui.theme import CURRENT_LINE, PADDING, SMALL_LINE_HEIGHT, WINDOW_SIZE, Fonts  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WITH_DEBUG = ROOT / "tests/fixtures/debug_line/main.elf"  # built with -g
WITHOUT_DEBUG = ROOT / "tests/fixtures/debug_line/main_nodebug.elf"  # -g info stripped
ADDI_X5_1 = 0x00100293


@pytest.fixture(scope="module")
def fonts():
    pygame.font.init()
    yield Fonts()
    pygame.font.quit()


def app_for(elf, cores=1, root=ROOT):
    config = Config.from_mapping({"system": {"num_cores": cores}})
    return App(config, ELFLoader.from_file(elf).parse(), source_root=root)


def make_app(words):
    code = b"".join(word.to_bytes(4, "little") for word in words)
    image = ELFImage(0, (ELFSegment(0, len(code), 5, code),), {})
    return App(Config(), image, source_root=ROOT)


def current_line_pixels(app, fonts, cores):
    """How much of the 'current C line' bar the detailed panel shows."""
    surface = pygame.Surface(WINDOW_SIZE)
    app.draw(surface, fonts)
    _, rect = make_layout(cores, app.selected).detailed[0]
    region = surface.subsurface(rect)
    return sum(
        region.get_at((x, y))[:3] == CURRENT_LINE
        for x in range(0, rect.width, 4)
        for y in range(0, rect.height, 2)
    )


# ---- Instruction and registers ----------------------------------------------


def test_current_instruction_is_disassembled():
    app = make_app([ADDI_X5_1])
    assert current_instruction(app.system.harts[0]) == "addi t0, zero, 1"


@pytest.mark.parametrize("pc", [4, 1 << 20])  # an all-zero word, then outside IMEM
def test_invalid_instruction_is_described(pc):
    app = make_app([ADDI_X5_1, 0])
    app.system.harts[0].pc = pc
    assert current_instruction(app.system.harts[0]) == "(not a valid instruction)"


def test_misaligned_pc_is_invalid_even_if_the_bytes_decode():
    app = make_app([ADDI_X5_1 << 8, 0])
    hart = app.system.harts[0]
    hart.pc = 1
    assert current_instruction(hart) == "(not a valid instruction)"


def test_previous_registers_mark_what_one_cycle_changed():
    app = make_app([ADDI_X5_1, ADDI_X5_1])
    hart = app.system.harts[0]
    assert app.previous_regs[0] == hart.regs
    app.step()
    assert app.previous_regs[0][5] == 0 and hart.read_reg(5) == 1
    app.step()  # same value again: nothing changed this cycle
    assert app.previous_regs[0][5] == 1


def test_back_and_reset_keep_previous_registers_consistent():
    app = make_app([ADDI_X5_1, 0x00200313])  # addi t0, zero, 1; addi t1, zero, 2
    app.step()
    app.step()
    app.back()  # cycle 1 again: the change into cycle 1 is t0
    assert app.previous_regs[0][5] == 0 and app.system.harts[0].read_reg(5) == 1
    app.reset()
    assert app.previous_regs[0] == app.system.harts[0].regs


# ---- C source (D065) ---------------------------------------------------------


def test_source_line_comes_from_the_line_table():
    app = app_for(WITH_DEBUG)
    hart = app.system.harts[0]
    hart.pc = 0x14
    assert app.core_panel.source_line(hart) == SourceLine("tests/fixtures/debug_line/main.c", 15)


@pytest.mark.parametrize(("current", "first"), [(1, 1), (8, 7), (15, 13)])
def test_source_uses_available_rows_and_keeps_current_line_visible(
    current, first, fonts, monkeypatch
):
    app = make_app([ADDI_X5_1])
    panel = app.core_panel
    monkeypatch.setattr(panel, "source_line", lambda _hart: SourceLine("example.c", current))
    monkeypatch.setattr(panel.sources, "lines", lambda _path: ["int x;"] * 15)
    rendered = []
    monkeypatch.setattr("ui.core_panel.draw_text", lambda _s, _f, text, *_: rendered.append(text))
    surface = pygame.Surface(WINDOW_SIZE)
    rect = pygame.Rect(0, 0, 400, 4 * SMALL_LINE_HEIGHT + PADDING)
    panel._draw_source(surface, fonts, rect, 0, app.system.harts[0])
    assert [int(line[1:].split()[0]) for line in rendered[1:]] == list(range(first, first + 3))
    assert any(line.startswith(f">{current:4} ") for line in rendered[1:])


def test_elf_without_debug_info_has_no_source_line():
    app = app_for(WITHOUT_DEBUG, cores=2)
    assert app.core_panel.source_line(app.system.harts[0]) is None


def test_source_files_are_read_once_and_missing_files_give_none(tmp_path):
    (tmp_path / "a.c").write_text("int x;\n\tx = 1;\n", encoding="utf-8")
    sources = SourceFiles(tmp_path)
    assert sources.lines("a.c") == ["int x;", "    x = 1;"]
    (tmp_path / "a.c").unlink()
    assert sources.lines("a.c") == ["int x;", "    x = 1;"]  # cached
    assert sources.lines("missing.c") is None


@pytest.mark.parametrize(
    "has_table, where, reason",
    [
        (False, None, "compile with -g"),
        (True, None, "no line for this pc"),
        (True, SourceLine("gone.c", 3), "cannot read gone.c"),
    ],
)
def test_missing_source_is_explained(has_table, where, reason):
    image = ELFLoader.from_file(WITH_DEBUG).parse()
    table = image.line_table if has_table else None
    panel = CorePanel(table, SourceFiles(ROOT), CachePanel({}, 0, 0))
    assert reason in panel._no_source_reason(where)


@pytest.mark.parametrize("cores", [1, 2, 3, 4])
def test_current_c_line_is_highlighted_when_source_is_available(cores, fonts):
    app = app_for(WITH_DEBUG, cores=cores)
    for _ in range(6):
        app.step()
    assert current_line_pixels(app, fonts, cores) > 0


@pytest.mark.parametrize(
    "elf, root", [(WITHOUT_DEBUG, ROOT), (WITH_DEBUG, ROOT / "no_such_directory")]
)
def test_no_highlight_without_source(elf, root, fonts):
    app = app_for(elf, cores=2, root=root)
    app.step()
    assert current_line_pixels(app, fonts, 2) == 0


def test_source_line_outside_the_file_is_explained(tmp_path, fonts, monkeypatch):
    app = app_for(WITH_DEBUG, root=tmp_path)
    hart = app.system.harts[0]
    hart.pc = 0x14
    source = tmp_path / "tests/fixtures/debug_line/main.c"
    source.parent.mkdir(parents=True)
    source.write_text("int main(void) { return 0; }\n", encoding="utf-8")
    drawn = []
    monkeypatch.setattr("ui.core_panel.draw_text", lambda _s, _f, text, *_: drawn.append(text))
    app.draw(pygame.Surface(WINDOW_SIZE), fonts)
    assert "C source: line outside file" in drawn


def test_drawing_preserves_the_callers_clip(fonts):
    app = app_for(WITH_DEBUG, cores=3)
    surface = pygame.Surface(WINDOW_SIZE)
    clip = pygame.Rect(10, 10, 100, 100)
    surface.set_clip(clip)
    app.draw(surface, fonts)
    assert surface.get_clip() == clip
