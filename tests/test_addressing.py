"""G5a A7 (D-149): whom a focal agent answered, against the journal's true addressees. Measures only."""

from __future__ import annotations

from range_service.agents.policy_demo import ME_LINE
from range_service.eval.addressing import addressing_report


def said(t: int, by: str, text: str, to: str | None) -> dict:
    return {"kind": "SPEECH_EMITTED", "sim_time_ms": t,
            "payload": {"avatar_id": by, "addressee_id": to, "text": text, "channel": "LOCAL", "event_id": f"evt_{t}"}}


def test_a_bid_answered_late_or_never_is_missed():
    j = [said(1000, "x", "Where is the demo?", "r"), said(2000, "r", "On the platform.", "x"),
         said(20000, "y", "Excuse me?", "r"), said(29000, "r", "Yes?", "y"),           # 9 s later: missed
         said(40000, "x", "Hello everyone!", None)]                                    # to anyone: not a bid
    rep = addressing_report(j, "r")
    assert rep["bids"] == 2 and rep["missed_bids"] == 1 and rep["missed"] == [{"at_ms": 20000, "from": "y"}]


def test_answering_a_line_to_someone_else_is_a_wrong_recipient_reply():
    j = [said(1000, "x", "Y, look at this!", "y"), said(2500, "r", "Yes, how can I help?", "x"),
         said(9000, "x", "Over here!", None), said(10000, "r", "Coming!", "x")]          # to anyone: fine
    rep = addressing_report(j, "r")
    assert rep["wrong_recipient"] == 1
    assert rep["answered_a_line_not_for_it"] == [{"at_ms": 2500, "to": "x", "their_line_was_to": "y"}]


def test_me_checks_are_split_by_whether_the_line_was_for_it():
    j = [said(1000, "x", "Is it open?", "r"), said(1500, "r", ME_LINE, "x"),
         said(5000, "y", "Is it open?", "x"), said(5500, "r", ME_LINE, "y")]
    assert addressing_report(j, "r")["me_checks"] == {"when_it_was_for_it": 1, "when_it_was_not": 1}


def test_a_second_greeting_to_the_same_person_is_a_regreeting():
    j = [said(1000, "r", "Hello! How can I help?", "x"), said(20000, "r", "Hi there!", "x"),
         said(21000, "r", "Hello! How can I help?", "y"), said(22000, "r", "Thanks for waiting.", "x")]
    rep = addressing_report(j, "r")
    assert rep["greetings"] == 3 and rep["regreetings"] == 1
    assert rep["regreeted"] == [{"at_ms": 20000, "to": "x", "first_at_ms": 1000}]
