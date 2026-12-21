"""VIS-0's replay fixtures (D-194, proposed; nothing is drawn yet). The S2c4 review's pose controls supplement the
recorded case: they must agree with it, and their derived display angles must follow from their own samples."""

import json
from pathlib import Path

FIX = Path(__file__).resolve().parent / "fixtures" / "vis"


def _load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def test_the_pose_controls_agree_with_the_recorded_case():
    case, pose = _load("vis0_recorded_case.json"), _load("vis0_pose_controls.json")
    assert case["source"] == pose["source"]
    (echo,) = [o for o in case["observed"] if o["t_ms"] == 11400 and o["lane"] == "ECHO input"]
    arc = pose["arc"]
    assert (arc["sample_ms"], arc["bearing_rad"], arc["range_m"], arc["validity"], arc["expires_ms"]) == (
        echo["t_ms"], echo["bearing_rad"], echo["range_m"], echo["validity"], echo["expires_ms"])
    assert arc["range_m"] is None                        # never the stale visual track's 3.4166 m
    (end,) = [o for o in case["observed"] if o["lane"] == "ECHO end"]
    assert pose["end"]["sample_ms"] == end["t_ms"]
    (last,) = [p for p in pose["proposals"] if p["cut_ms"] == 13700]
    assert last["onsets_ms"] == []                       # the empty proposal set
    times = [s["sample_ms"] for s in pose["samples"]]
    assert times == sorted(times) and {11400, 11600, 11900, 12000, 12300} <= set(times)


def test_a_head_turn_leaves_the_sampled_bearing_and_only_body_yaw_moves_the_body_up_view():
    pose = _load("vis0_pose_controls.json")
    at = {s["sample_ms"]: s for s in pose["samples"]}
    d = pose["derived_display_controls"]
    eps = d["epsilon_rad"]
    # 11.4 -> 11.6 s: the head turns, the body does not.
    assert at[11400]["body_yaw_rad"] == at[11600]["body_yaw_rad"]
    assert at[11400]["head_yaw_rad"] != at[11600]["head_yaw_rad"]
    world = at[pose["arc"]["sample_ms"]]["body_yaw_rad"] + pose["arc"]["bearing_rad"]
    assert abs(world - d["sampled_world_yaw_rad"]) <= eps
    for row in d["body_up_ray_only"]:
        expected = d["sampled_world_yaw_rad"] - at[row["at_ms"]]["body_yaw_rad"]     # head yaw never enters
        assert abs(row["angle_rad"] - expected) <= eps, row
    assert d["expired_check_ms"] > pose["arc"]["expires_ms"]
