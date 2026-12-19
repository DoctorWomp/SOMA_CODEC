"""PRISM preparation: evaluator truth per heard line (who it was for), from the journal, with no words."""

from range_service.eval.utterance_labels import label_counts, utterance_labels


def _line(n, speaker, addressee, delivered, t=1000):
    eid = f"evt_{n:06d}"
    return [{"kind": "SPEECH_EMITTED", "sim_time_ms": t, "actor_id": speaker,
             "payload": {"avatar_id": speaker, "addressee_id": addressee, "event_id": eid, "text": "words",
                         "modality": "SIMULATED_TEXT_SPEECH"}},
            {"kind": "COMMS_EVENT", "sim_time_ms": t + 10, "actor_id": speaker,
             "payload": {"channel": "LOCAL", "source_event_id": eid, "delivered_to": delivered}}]


def test_lines_heard_by_the_observer_are_labelled_by_their_true_addressee():
    j = (_line(1, "visitor_x", "robot_r", ["robot_r"]) + _line(2, "visitor_y", "visitor_z", ["robot_r", "visitor_z"])
         + _line(3, "visitor_y", None, ["robot_r", "visitor_x"]) + _line(4, "visitor_y", "visitor_z", ["visitor_z"])
         + _line(5, "robot_r", "visitor_x", ["visitor_x"]))
    rows = utterance_labels(j)
    assert [r["label"] for r in rows] == ["TO_ME", "TO_OTHER", "NOT_A_BID"]      # 4 not heard, 5 its own
    assert label_counts(rows) == {"TO_ME": 1, "TO_OTHER": 1, "NOT_A_BID": 1}
    assert all("words" not in str(r) for r in rows)
