"""Check ELF disassembly output without loading or executing a program."""

from pathlib import Path

import pytest

from rvcoh.__main__ import main, print_disassembly
from rvcoh.elf_loader import PF_X, ELFImage, ELFLoader, ELFSegment

ELF_PATH = Path(__file__).resolve().parents[2] / "programs/scenarios/two_harts/main.elf"


def test_disasm_command_does_not_initialize_or_run_harts(monkeypatch, capsys):
    def unexpected_load(*args):
        pytest.fail("disasm must not load memory or create Harts")

    monkeypatch.setattr("rvcoh.__main__.System", unexpected_load)
    monkeypatch.setattr("sys.argv", ["rvcoh", "disasm", str(ELF_PATH)])
    main()
    output = capsys.readouterr().out
    assert "0x00000000: 00000097  auipc ra, 0x0" in output
    assert "0x00000004: 07c080e7  jalr ra, 124(ra)" in output
    assert "0x0000000c: 00000073  ecall" in output
    image = ELFLoader.from_file(ELF_PATH).parse()
    assert len(output.splitlines()) == sum(
        len(segment.data) // 4 for segment in image.segments if segment.flags & PF_X
    )
    assert "0x80000000:" not in output and "Hart" not in output


def test_listing_handles_unknown_words_tail_bytes_and_ignores_bss(capsys):
    code = bytes.fromhex("ff ff ff ff 13 00 00 00 aa bb cc")
    image = ELFImage(
        16,
        (
            ELFSegment(16, 16, 5, code),
            ELFSegment(64, 4, 5, bytes.fromhex("73 00 00 00")),
            ELFSegment(0x80000000, 4, 6, b"data"),
        ),
        {},
    )
    print_disassembly(image)
    output = capsys.readouterr().out
    assert "0x00000010: ffffffff  .word 0xffffffff # unsupported or invalid instruction" in output
    assert "0x00000014: 00000013  addi zero, zero, 0" in output
    assert ".byte 0xaa" in output and ".byte 0xcc" in output
    assert "0x00000040: 00000073  ecall" in output
    assert "0x0000001b:" not in output and "0x80000000:" not in output


def test_unaligned_prefix_is_displayed_as_bytes(capsys):
    image = ELFImage(4, (ELFSegment(3, 5, 5, bytes.fromhex("aa 73 00 00 00")),), {})
    print_disassembly(image)
    output = capsys.readouterr().out
    assert "0x00000003: aa        .byte 0xaa" in output
    assert "0x00000004: 00000073  ecall" in output


def test_disasm_reports_missing_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["rvcoh", "disasm", str(tmp_path / "missing.elf")])
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    assert "error:" in capsys.readouterr().err
