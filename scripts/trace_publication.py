#!/usr/bin/env python3
"""Offline, fail-closed metadata extraction. Output is quarantined, never publication approval.

Only a narrow structural allowlist is emitted. Free text and tool arguments/results
are withheld, even after regex checks: generic entity/secret detection is incomplete.
No network, model calls, source mutations, or automatic publication are performed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

VERSION = 'retail-quarantine-v2'
TYPES = {'session', 'status', 'text', 'tool_call', 'tool_result', 'final'}
PHASES = {'turn_start', 'turn_end', 'step_start', 'step_end'}
STATUSES = {'completed', 'failed', 'error', 'cancelled'}
TOOLS = {'mcp__retail__get_order_details', 'mcp__retail__return_delivered_order_items',
         'list_mcp_resources', 'list_mcp_resource_templates'}
USAGE_FIELDS = {'inputTokens', 'outputTokens', 'totalTokens', 'cacheReadTokens'}
MAX_BYTES = 20 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, text):
    fd, tmp = tempfile.mkstemp(prefix='.trace-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def extract(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError('input exceeds size limit')
    events = []
    calls = {}
    missing_results = 0
    for line in raw.decode('utf-8').splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if not isinstance(event, dict) or event.get('type') not in TYPES:
            raise ValueError('unknown event or invalid object')
        typ = event['type']
        entry = {'seq': len(events) + 1, 'type': typ}
        if typ == 'status':
            phase = event.get('phase')
            if phase in PHASES:
                entry['phase'] = phase
            for field in ('turn', 'step'):
                val = event.get(field)
                if type(val) is int and 0 <= val <= 100000:
                    entry[field] = val
        if typ == 'status' and isinstance(event.get('usage'), dict):
            usage = {k: v for k, v in event['usage'].items()
                     if k in USAGE_FIELDS and type(v) is int and 0 <= v <= 10**9}
            if usage:
                entry['usage'] = usage
        if typ in ('tool_call', 'tool_result'):
            call = event.get('callId')
            if not isinstance(call, str) or not call or len(call) > 1024:
                raise ValueError('missing or invalid call association')
            if typ == 'tool_call':
                if call in calls:
                    raise ValueError('duplicate tool call id')
                calls[call] = len(calls) + 1
                if event.get('tool') in TOOLS:
                    entry['tool'] = event['tool']
            elif call not in calls:
                raise ValueError('orphan tool result')
            entry['call_index'] = calls[call]
            if typ == 'tool_result' and event.get('status') in STATUSES:
                entry['status'] = event['status']
        events.append(entry)
    if not events:
        raise ValueError('empty trace')
    # Exact type sequence and call mapping retained; content and causal detail withheld.
    return {'schema': VERSION, 'review_status': 'quarantined', 'events': events,
            'limitations': ['all free text, unlisted tool names, arguments and results withheld',
                            'task and split, model, code version, usage, state and evaluation unverified',
                            'privacy, redistribution license and human review pending',
                            'not sufficient for full causal attribution']}


def process(inputs, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    manifest_path = outdir / 'manifest.json'
    try:
        previous = json.loads(manifest_path.read_text())
        if previous.get('schema') != VERSION or not isinstance(previous.get('items'), dict):
            previous = {'schema': VERSION, 'items': {}}
    except (OSError, ValueError, AttributeError):
        previous = {'schema': VERSION, 'items': {}}
    results = {'processed': 0, 'unchanged': 0, 'failed': 0, 'events': 0}
    for p in inputs:
        try:
            path = Path(p).resolve(strict=True)
            if not path.is_file() or outdir.resolve() in path.parents:
                raise ValueError('invalid input or output directory overlaps input')
            raw = path.read_bytes()
            key = digest(raw)
            target = outdir / (key + '.json')
            prev = previous['items'].get(key, {})
            if target.is_file() and prev.get('output_sha256') == digest(target.read_bytes()):
                results['unchanged'] += 1
                results['events'] += prev['events']
                continue
            item = extract(raw)
            payload = (json.dumps(item, ensure_ascii=True, sort_keys=True) + '\n').encode()
            atomic_write(target, payload.decode())
            previous['items'][key] = {'events': len(item['events']), 'output_sha256': digest(payload),
                                      'status': 'quarantined'}
            results['processed'] += 1
            results['events'] += len(item['events'])
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError, TypeError, KeyError):
            # Do not print file contents, names, or exceptions that might contain secrets.
            results['failed'] += 1
    atomic_write(manifest_path, json.dumps(previous, sort_keys=True, indent=2) + '\n')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='local quarantine directory, outside public repository')
    parser.add_argument('inputs', nargs='+', help='JSONL event files')
    args = parser.parse_args()
    output = Path(args.output).resolve()
    repo = Path(__file__).resolve().parent.parent
    if output == repo or repo in output.parents:
        parser.error('quarantine must be outside the repository')
    result = process(args.inputs, output)
    print(json.dumps(result, sort_keys=True))
    return int(result['failed'] > 0)


if __name__ == '__main__':
    raise SystemExit(main())
