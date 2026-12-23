"""SPEECH-0: speech that takes time (offline only; D-206, docs/gates/G5_CT0A_SPEECH0.md).

Four things are kept apart, and only the third ever reaches a listener:

1. the speaker's **private plan** (``source.Plan``): the words, when each would be said, the pauses;
2. the host's **executed speech** (``source.Mouth``): the sound that was really made, with holds and cuts;
3. one observer's **received evidence** (``ears.Ears`` makes the packets, ``ears.Heard`` reads them);
4. the evaluator's **annotations** (fixtures and scores in ``range_service/eval``).

Nothing here is connected to the live world, a prompt or a model.
"""
