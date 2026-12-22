"""Run from the #74 repo root using uv run python PATH/S2c7_Extra.py. Synthetic inputs only."""
import json
import runpy
import sys
import tempfile
from pathlib import Path

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / 'tools')]
from godot_check import reveal_diagnostic
from range_service.eval.utterance_labels import matched_baseline, score_reads


def outcome(fn):
    try:
        return fn()
    except Exception as e:
        return type(e).__name__


def scorer():
    bench = runpy.run_path('tests/test_utterance_labels.py')['_bench']
    rows, reads = bench()
    a0 = matched_baseline(rows, reads)
    result = {'control': score_reads(rows, reads, a0)['verdict']}
    for name, edit in [('event_only', {'event_id': []}), ('run_only', {'run': None}),
                       ('both', {'event_id': [], 'run': None}), ('both_dict', {'event_id': {}, 'run': None})]:
        # Mutate a clear positive so both entry points visit the row.
        changed = rows.copy()
        changed[1] = dict(rows[1], **edit)
        result[name] = {
            'score_reads': outcome(lambda: score_reads(changed, reads, a0)['verdict']),
            'baseline_complete': outcome(lambda: matched_baseline(changed, reads)['complete'])}
    only_one = [dict(r, scene='same') for r in rows]
    malformed = [dict(r, scene=[r['scene']]) for r in rows]
    for name, data in [('one_scene', only_one), ('list_scenes', malformed)]:
        result[name] = outcome(lambda: score_reads(data, reads, matched_baseline(data, reads))['verdict'])
    return result


def diagnostic():
    setup = runpy.run_path('tests/test_reveal_diagnostic.py')['_run']
    with tempfile.TemporaryDirectory() as folder:
        run = setup(Path(folder))
        file = run.run_dir / 'sidecar' / 'decision_records.jsonl'
        row = json.loads(file.read_text(encoding='utf8'))
        def try_action(value, status):
            call = row['model_calls'][0]
            call['outcome'] = status
            call['response_text'] = json.dumps({'actions': [{'action': value}, {'action': 'WAIT'}]})
            file.write_text(json.dumps(row), encoding='utf8')
            return outcome(lambda: [p['action'] for p in reveal_diagnostic(run)['decisions'][0]['proposed']])
        return {'invalid_list': try_action([], 'INVALID_OUTPUT'), 'valid_unknown': try_action('UNKNOWN_NAME', 'VALID'),
                'valid_list': try_action([], 'VALID'), 'valid_dict': try_action({}, 'VALID')}


def boundaries():
    fixture = runpy.run_path('tests/test_cue_at_fire.py')
    tick = fixture['CUE_TICK']
    def judge(actor, side, delta):
        j = fixture['_packets'](0)
        j = [e for e in j if e['actor_id'] != actor or abs(e['tick_id'] - tick) > 12]
        for offset in (-delta if side < 0 else -1, delta if side > 0 else 1):
            j.extend(e for e in fixture['_packets']((tick + offset) % 6)
                     if e['actor_id'] == actor and e['tick_id'] == tick + offset)
        j.append(fixture['_speech']())
        j.sort(key=lambda e:e['tick_id'])
        return fixture['_judge'](j, fixture['_cue'](fixture['_record']()))['status']
    return {actor + '_' + name: {str(n):judge(actor, sign, n) for n in (9, 10)}
            for actor in ('robot_r', 'visitor_x') for name, sign in [('before', -1), ('after', 1)]}


if __name__ == '__main__':
    print(json.dumps({'cue_distance_ticks': boundaries(), 'diagnostic': diagnostic(), 'scorer': scorer()}, indent=2))
