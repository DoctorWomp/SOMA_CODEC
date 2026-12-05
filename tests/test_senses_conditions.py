"""G5a (D-137, D-142, D-143): the run conditions that pick the senses arm, HAZE and re-association.
With main's defaults nothing goes to Godot, so a default run's journal is main's, byte for byte."""

from __future__ import annotations

import pytest

from range_service.eval.runner import RunError, RunOptions, check_options, condition_tag, world_conditions

from .agent_helpers import CONFIGS

SB04 = CONFIGS.items["scenarios"]["SB04_POLITE_BID"]
SB12 = CONFIGS.items["scenarios"]["SB12_HUMAN_VISITOR"]


def opts(**kw) -> RunOptions:
    return RunOptions(kw.pop("scenario", "SB04_POLITE_BID"), "godot", **kw)


def test_main_defaults_send_nothing_and_name_nothing():
    assert world_conditions(opts(), SB04) == {}
    assert condition_tag(opts()) == ""


def test_a0_applies_to_the_focal_agents_npcs_only_when_named():
    assert world_conditions(opts(senses="A0"), SB04) == {"senses": {"robot_r": "A0"}}
    both = world_conditions(opts(senses="A0", npc_senses="A0"), SB04)["senses"]
    assert both == {"robot_r": "A0", "visitor_x": "A0", "visitor_y": "A0"}
    # A person (HUMAN_INPUT) has no agent and no arm.
    assert "visitor_x" not in world_conditions(opts(scenario="SB12_HUMAN_VISITOR", npc_senses="A0"), SB12)["senses"]


def test_haze_is_resolved_from_the_scenario_for_the_focal_agents_by_default():
    out = world_conditions(opts(senses="A0", haze=["echo", "occluded_x"]), SB04)
    assert out["haze"] == [{"kind": "self_echo", "delay_ms": 300, "drop_db": 12, "name": "echo", "observers": ["robot_r"]},
                           {"kind": "occluded_speaker", "speakers": ["visitor_x"], "name": "occluded_x",
                            "observers": ["robot_r"]}]
    assert world_conditions(opts(tracks="REASSOCIATE"), SB04) == {"tracks": "REASSOCIATE"}


def test_run_folder_names_carry_the_conditions_within_the_id_limit():
    assert condition_tag(opts(senses="A0")) == "_a0"
    assert condition_tag(opts(senses="A0", npc_senses="A0", tracks="REASSOCIATE")) == "_a0_npca0_reassoc"
    assert condition_tag(opts(haze=["echo"])) == "_haze-echo"
    six = ["dropout", "late", "swap", "occluded_x", "echo", "turn_blur"]
    assert condition_tag(opts(senses="A0", haze=six)) == "_a0_haze6"


@pytest.mark.parametrize("bad,message", [
    ({"senses": "A1"}, "--senses"),
    ({"tracks": "KEEP"}, "--tracks"),
    ({"haze": ["fog"]}, "no haze condition"),
    ({"haze": ["echo", "echo"]}, "each condition once"),
])
def test_bad_conditions_are_refused_before_a_run(bad, message):
    with pytest.raises(RunError, match=message):
        check_options(opts(**bad), CONFIGS)
