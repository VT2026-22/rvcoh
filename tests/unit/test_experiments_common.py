"""experiments/common.py: config columns, workload parameters and CSV output."""

import csv
import json

import pytest

from experiments.common import config_row, run_sweep, set_param, write_csv, write_results
from rvcoh.config import Config
from rvcoh.elf_loader import PF_X, ELFImage, ELFSegment
from rvcoh.memory import DMEM_BASE

TWO_HARTS = {
    "elf": "programs/scenarios/two_harts/main.elf",
    "config": {"system": {"num_cores": 2, "max_cycles": 10_000}},
}


def test_config_row_has_every_field_with_parsed_sizes():
    row = config_row(Config.from_mapping({"l1d": {"size": "2KiB", "assoc": 4}}))
    assert row["l1d.size"] == 2048
    assert row["l1d.assoc"] == 4
    assert row["system.protocol"] == "MSI"
    assert row["system.max_cycles"] is None
    assert {key.split(".")[0] for key in row} == {"system", "imem", "dmem", "l1d", "bus"}


def make_image(data: bytes, memory_size: int) -> ELFImage:
    segment = ELFSegment(DMEM_BASE, memory_size, 6, data)
    return ELFImage(0, (segment,), {"param_n": DMEM_BASE + 4, "zeroed": DMEM_BASE + 8})


def test_set_param_changes_the_initial_value_only_in_the_copy():
    image = make_image(bytes(range(8)), 12)
    changed = set_param(image, "param_n", 0x12345678)
    assert changed.segments[0].data[4:8] == (0x12345678).to_bytes(4, "little")
    assert changed.segments[0].data[:4] == bytes(range(4))
    assert image.segments[0].data == bytes(range(8))


def test_set_param_rejects_unknown_and_bss_variables():
    image = make_image(bytes(8), 12)
    with pytest.raises(KeyError):
        set_param(image, "param_missing", 1)
    with pytest.raises(ValueError):
        set_param(image, "zeroed", 1)  # its bytes are not in the file


def test_set_param_rejects_symbols_in_executable_segments():
    image = ELFImage(0, (ELFSegment(0, 4, PF_X, bytes(4)),), {"entry": 0})
    with pytest.raises(ValueError, match="writable data"):
        set_param(image, "entry", 1)


def test_sweep_writes_the_met6_files(tmp_path):
    points = [
        {**TWO_HARTS, "labels": {"case": "msi"}},
        {
            **TWO_HARTS,
            "labels": {"variant": "comparison"},
            "config": {"system": {"num_cores": 2, "protocol": "MESI"}},
        },
    ]
    runs, harts, marks = run_sweep(points)
    assert [row["run_id"] for row in runs] == [0, 1]
    assert runs[0]["case"] == "msi"
    assert runs[1]["system.protocol"] == "MESI"
    assert all(row["finished"] and row["cross_check_errors"] == "" for row in runs)
    assert [(h["run_id"], h["hart"]) for h in harts] == [(0, 0), (0, 1), (1, 0), (1, 1)]

    write_results(tmp_path, runs, harts, marks, {"sweep": "test"})
    with (tmp_path / "runs.csv").open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert rows[0]["system.max_cycles"] == "10000"
    assert rows[1]["system.max_cycles"] == ""  # None is an empty cell
    assert [(row["case"], row["variant"]) for row in rows] == [("msi", ""), ("", "comparison")]
    assert (tmp_path / "marks.csv").read_text(encoding="utf-8").startswith("run_id,hart,id")
    assert json.loads((tmp_path / "meta.json").read_text(encoding="utf-8")) == {"sweep": "test"}


def test_csv_columns_are_the_union_of_all_rows(tmp_path):
    path = tmp_path / "runs.csv"
    write_csv(path, [{"run_id": 0, "param.a": 1}, {"run_id": 1, "param.b": 2}])
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert list(rows[0]) == ["run_id", "param.a", "param.b"]
    assert rows[1] == {"run_id": "1", "param.a": "", "param.b": "2"}
