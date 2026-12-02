import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('trace_publication', Path(__file__).resolve().parents[1] / 'scripts/trace_publication.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def encode(rows):
    return ''.join(json.dumps(row) + '\n' for row in rows).encode()


def test_whitelist_association_and_no_private_values():
    raw = encode([{'type':'session', 'sessionId':'session-secret', 'cwd':'/Users/person/path'},
                  {'type':'text', 'text':'person@example.com at 123 Main St'},
                  {'type':'tool_call', 'callId':'id-secret', 'tool':'secret-tool', 'input':{'name':'Alice'}},
                  {'type':'tool_result', 'callId':'id-secret', 'result':'confidential'},
                  {'type':'final', 'text':'secret reply'}])
    out = module.extract(raw)
    encoded = json.dumps(out)
    assert len(out['events']) == 5
    assert out['events'][2]['call_index'] == out['events'][3]['call_index'] == 1
    for secret in ('person@example.com', 'Alice', 'secret-tool', 'confidential', 'id-secret', '/Users/'):
        assert secret not in encoded
    assert out['review_status'] == 'quarantined'


def test_unknown_and_orphan_fail_closed():
    for rows in ([{'type':'unrecognized', 'text':'anything'}],
                 [{'type':'tool_result','callId':'unknown'}]):
        try:
            module.extract(encode(rows))
        except ValueError:
            pass
        else:
            raise AssertionError('unsafe input accepted')


def test_incremental_and_tamper_rebuild(tmp_path):
    inp = tmp_path/'input.jsonl'; inp.write_bytes(encode([{'type':'text','text':'private'}]))
    out = tmp_path/'quarantine'
    assert module.process([inp], out)['processed'] == 1
    assert module.process([inp], out)['unchanged'] == 1
    output = next(p for p in out.iterdir() if p.name != 'manifest.json')
    output.write_text('tampered')
    assert module.process([inp], out)['processed'] == 1
    assert 'private' not in output.read_text()


def test_invalid_input_does_not_block_other_inputs(tmp_path):
    good = tmp_path/'good'; good.write_bytes(encode([{'type':'text','text':'safe'}]))
    bad = tmp_path/'bad'; bad.write_text('{')
    result = module.process([bad, good], tmp_path/'q')
    assert result['failed'] == 1 and result['processed'] == 1
