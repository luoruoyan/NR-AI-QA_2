"""Fail-closed, offline access to the curated two-scenario evidence registry."""
import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = ROOT / 'data/replay/final_release'
STATUSES = {'PASS', 'FAIL', 'WARN', 'EXPECTED_DETECTION', 'INCONCLUSIVE',
            'KNOWN_COMPONENT_DISCREPANCY', 'BLOCKED', 'DATA_NOT_AVAILABLE'}


def validate_registry(data):
    if not isinstance(data, dict) or data.get('schema_version') != 1 or data.get('kind') != 'SANITIZED_OFFLINE_EVIDENCE':
        raise ValueError('Invalid registry identity')
    scenarios = data.get('scenarios')
    if not isinstance(scenarios, dict) or set(scenarios) != {'PUSCH', 'LDPC'}:
        raise ValueError('Both scenario records are required')
    for name, record in scenarios.items():
        if not isinstance(record, dict) or not isinstance(record.get('coverage'), dict) or not isinstance(record.get('cases'), list):
            raise ValueError('Missing scenario data')
        for row in record['coverage'].values():
            if not isinstance(row, dict) or type(row.get('target')) is not int or type(row.get('qualified')) is not int:
                raise ValueError('Invalid coverage')
            if not 0 <= row['qualified'] <= row['target']:
                raise ValueError('Invalid coverage denominator')
        for case in record['cases']:
            if not isinstance(case, dict) or not case.get('case_id') or not case.get('run_id') or case.get('status') not in STATUSES:
                raise ValueError('Invalid case state')
    for key in ('environment', 'ai', 'investigations', 'regression', 'sources', 'limitations'):
        if key not in data:
            raise ValueError('Missing ' + key)
    gates = data['regression'].get('quality_gates', {}) if isinstance(data['regression'], dict) else {}
    if (gates.get('current_run') not in {'PASS', 'WARN', 'FAIL', 'BLOCKED', 'DATA_NOT_AVAILABLE'} or
            gates.get('differential') not in {'COMPARABLE_PASS', 'NEW_FAILURE', 'KNOWN_DIFFERENCE', 'INCONCLUSIVE', 'INCOMPARABLE', 'NO_BASELINE', 'DATA_NOT_AVAILABLE'} or
            gates.get('change_qualification') not in {'NOT_ASSESSED', 'SCENARIO_VALIDATED', 'SCENARIO_FAILED', 'REAL_CHANGE_VERIFIED', 'BLOCKED', 'DATA_NOT_AVAILABLE'}):
        raise ValueError('Unknown or missing quality-gate state')
    if re.search(r'\bsk-[A-Za-z0-9._-]{20,}|Bearer\s+[A-Za-z0-9._-]{16,}|-----BEGIN .*PRIVATE KEY-----', json.dumps(data), re.I):
        raise ValueError('Sensitive content')
    return data


def load_registry(root=SNAPSHOT):
    root = Path(root)
    raw = (root / 'snapshot.json').read_bytes()
    expected = (root / 'snapshot.sha256').read_text().strip()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Evidence registry digest mismatch')
    return validate_registry(json.loads(raw))


def unique_cases(rows):
    return len({(r.get('scenario'), r['case_id']) for r in rows})


def workflow_html(nodes):
    """Self-contained animation; controls alter presentation only, never evidence state."""
    items = ''.join('<span class="node">' + html.escape(str(n['label'])) + '<small>' +
                    html.escape(str(n['state'])) + '</small></span>' for n in nodes)
    return '''<!doctype html><html><head><meta charset="utf-8"><style>
body{font:14px system-ui;color:#dce9f4;background:#142438;padding:12px;margin:0}
.flow{display:flex;overflow-x:auto;align-items:center;gap:8px;padding:8px 0}
.node{flex:none;border:1px solid #66839d;border-radius:8px;padding:9px 12px;background:#213c55}
.node+ .node:before{content:'→';color:#83d8e6;margin-right:10px}.node small{display:block;color:#dce9f4;margin-top:4px}
.flow.playing .node+.node:before{display:inline-block;animation:arrow-flow .8s ease-in-out infinite alternate}
@keyframes arrow-flow{from{transform:translateX(-3px);opacity:.5}to{transform:translateX(3px);opacity:1}}
.node.active{outline:3px solid #6de0cf}button,select{margin:4px;padding:5px 10px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;scroll-behavior:auto!important}}
</style></head><body><div role="group" aria-label="Workflow playback">
<button id="play">Play</button><button id="pause">Pause</button><button id="reset">Reset</button>
<button id="step">Step</button><label>Speed <select id="speed"><option value="1600">1×</option><option value="800">2×</option><option value="3000">0.5×</option></select></label></div>
<div class="flow" aria-label="Recorded workflow">''' + items + '''</div><p>Animation highlights recorded steps only; labels are actual states.</p>
<script>const nodes=[...document.querySelectorAll('.node')];const reduced=window.matchMedia('(prefers-reduced-motion: reduce)');let i=0,t=null;
function show(){nodes.forEach((n,j)=>n.classList.toggle('active',j===i));}
function step(){i=(i+1)%nodes.length;show()}function pause(){if(t)clearInterval(t);t=null;document.querySelector('.flow').classList.remove('playing')}
document.getElementById('play').onclick=()=>{pause();if(reduced.matches)return;document.querySelector('.flow').classList.add('playing');t=setInterval(step,+document.getElementById('speed').value)};
document.getElementById('pause').onclick=pause;document.getElementById('reset').onclick=()=>{pause();i=0;show()};
document.getElementById('step').onclick=step;document.getElementById('speed').onchange=()=>{if(t){pause();document.querySelector('.flow').classList.add('playing');t=setInterval(step,+document.getElementById('speed').value)}};if(nodes.length)show();</script></body></html>'''
