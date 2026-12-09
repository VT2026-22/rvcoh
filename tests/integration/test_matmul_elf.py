"""Check both the math and the teaching trace of the matrix demo."""

from pathlib import Path

from rvcoh.config import load_config
from rvcoh.elf_loader import ELFLoader
from rvcoh.system import System

CASE = Path(__file__).resolve().parents[2] / "programs/scenarios/matmul"


def test_matmul_matches_golden_result():
    config = load_config(CASE / "config.yaml")
    image = ELFLoader.from_file(CASE / "main.elf").parse()
    timed = System(config, image)
    golden = System(config, image, use_cache=False)

    for system in (timed, golden):
        system.run(1024)
        assert system.finished
        assert [hart.exit_code for hart in system.harts] == [0, 0]
        for symbol, expected in (
            ("matrix_a", [1, 2, 3, 4]),
            ("matrix_b", [5, 6, 7, 8]),
            ("matrix_c", [19, 22, 43, 50]),
        ):
            base = image.symbols[symbol]
            words = [system.debug_read(base + i * 4, 4) for i in range(len(expected))]
            assert words == expected


def test_matmul_shows_replacement_and_output_line_snooping():
    config = load_config(CASE / "config.yaml")
    image = ELFLoader.from_file(CASE / "main.elf").parse()
    system = System(config, image)
    output = image.symbols["matrix_c"]
    line_size = config.l1d.line_size
    output_handoff = False
    replaced_valid_line = False
    while not system.finished:
        before = [live_tags_by_set(cache) for cache in system.caches]
        system.step()
        after = [live_tags_by_set(cache) for cache in system.caches]
        for prev_sets, curr_sets in zip(before, after, strict=True):
            for previous, current in zip(prev_sets, curr_sets, strict=True):
                if len(previous) == len(current) == config.l1d.assoc and previous != current:
                    replaced_valid_line = True
        active = system.bus.active
        if active and output <= active.address < output + line_size and active.supplier is not None:
            output_handoff = True

    assert system.stats.bus.tx_BusRd > 0
    assert replaced_valid_line
    assert output_handoff
    assert system.stats.total("invalidations_received") > 0
    assert system.stats.check_consistency() == []


def live_tags_by_set(cache):
    """Valid tags in every cache set so config changes cannot silently hide evictions."""
    return tuple({line.tag for line in cache_set if line.state != "I"} for cache_set in cache.sets)


def test_matmul_is_race_free_but_the_counter_lights_the_real_warning():
    from ui.app import App

    config = load_config(CASE / "config.yaml")
    matrix = App(config, ELFLoader.from_file(CASE / "main.elf").parse())
    counter = App(config, ELFLoader.from_file(CASE / "race.elf").parse())
    for app in (matrix, counter):
        while not app.system.finished and not app.message:
            app.step()
        assert not app.message

    assert matrix.race_watch.races == []
    assert len(counter.race_watch.races) == 1
    race = counter.race_watch.races[0]
    word = counter.image.symbols["shared_counter"]
    assert race.word == word
    assert race.winner != race.loser
    assert word in counter.display.race_words
    assert counter.system.debug_read(word, 4) == 1  # two increments, one lost
