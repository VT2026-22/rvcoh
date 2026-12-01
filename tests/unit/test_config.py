"""Check the config fields that control seeded bus latency jitter."""

import dataclasses

import pytest

from rvcoh.config import Config


def test_seed_and_jitter_default_to_reproducible_and_off():
    config = Config()
    assert config.system.seed == 0
    assert config.bus.latency_jitter == 0


def test_yaml_mapping_overrides_seed_and_jitter():
    config = Config.from_mapping({"system": {"seed": 42}, "bus": {"latency_jitter": 8}})
    assert config.system.seed == 42
    assert config.bus.latency_jitter == 8
    assert config.dmem.latency == Config().dmem.latency


def test_experiments_can_replace_seed():
    config = Config.from_mapping({"bus": {"latency_jitter": 4}})
    system = dataclasses.replace(config.system, seed=9)
    changed = dataclasses.replace(config, system=system)
    changed.validate()
    assert changed.system.seed == 9 and changed.bus.latency_jitter == 4


@pytest.mark.parametrize(
    ("values", "error"),
    [
        ({"system": {"seed": -1}}, ValueError),
        ({"system": {"seed": "7"}}, TypeError),
        ({"system": {"seed": True}}, TypeError),
        ({"bus": {"latency_jitter": -1}}, ValueError),
        ({"bus": {"latency_jitter": 2.5}}, TypeError),
        ({"bus": {"jitter": 3}}, ValueError),
        ({"bus": 3}, TypeError),
    ],
)
def test_bad_seed_or_jitter_is_rejected(values, error):
    with pytest.raises(error):
        Config.from_mapping(values)
