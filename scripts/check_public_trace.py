#!/usr/bin/env python3
"""Conservative structural and limited pattern checks, not a publication approval."""
import json, re, sys
from pathlib import Path

REQUIRED = {'schema_version','trace_id','task_id','experiment_group','code_commit','model','events','evaluation','usage','missing'}
KINDS = {'input','model_output','tool_call','tool_result','state_change','decision','error','evaluation'}
PATTERNS = {
    'credential': r'(?i)(?:sk-[a-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[a-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:api[_-]?key|password|access[_-]?token|authorization)\s*[:=]\s*["\']?[a-z0-9_./+\-=]{16,})',
    'email': r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
    'local_path': r'(?:/Users/|/home/)[A-Za-z0-9_.-]+/',
    'private_ip': r'\b(?:10\.(?:\d{1,3}\.){2}\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|127\.0\.0\.1)\b',
}

def check(path):
    errors = []
    try:
        raw = Path(path).read_text(encoding='utf-8')
        obj = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        return [f'unreadable JSON: {type(e).__name__}']
    for label, pattern in PATTERNS.items():
        if re.search(pattern, raw): errors.append(f'possible {label}; manual review required')
    if not isinstance(obj, dict): return errors + ['root must be object']
    missing = REQUIRED - obj.keys()
    if missing: errors.append('missing fields: ' + ', '.join(sorted(missing)))
    if obj.get('schema_version') != 'retail-trace-v1': errors.append('invalid schema_version')
    if not re.fullmatch(r'[0-9a-f]{40}', str(obj.get('code_commit', ''))): errors.append('invalid code_commit')
    for key in ('trace_id', 'task_id', 'experiment_group', 'model'):
        if not isinstance(obj.get(key), str) or not obj[key].strip(): errors.append(f'invalid {key}')
    if not isinstance(obj.get('missing'), dict): errors.append('missing must be object')
    if not isinstance(obj.get('evaluation'), dict): errors.append('evaluation must be object')
    usage = obj.get('usage')
    for key in ('input_tokens','output_tokens','cost_usd','latency_ms'):
        if not isinstance(usage, dict) or key not in usage: errors.append(f'missing usage.{key}'); continue
        value = usage[key]
        if value is None and (not isinstance(obj.get('missing'), dict) or not obj['missing'].get('usage.' + key)): errors.append(f'null usage.{key} needs reason')
        elif value is not None and (isinstance(value, bool) or not isinstance(value, (int,float)) or value < 0): errors.append(f'invalid usage.{key}')
    events = obj.get('events')
    if not isinstance(events, list) or not events: errors.append('events must be nonempty list')
    else:
        for i, event in enumerate(events, 1):
            if not isinstance(event, dict) or event.get('seq') != i or event.get('kind') not in KINDS or 'content' not in event:
                errors.append(f'invalid event {i}')
    return errors

if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit('usage: check_public_trace.py candidate.json [...]')
    failed = False
    for path in sys.argv[1:]:
        issues = check(path)
        print(f'{path}: ' + ('FAIL: ' + '; '.join(issues) if issues else 'PASS structural/limited pattern checks; human review still required'))
        failed |= bool(issues)
    sys.exit(1 if failed else 0)
