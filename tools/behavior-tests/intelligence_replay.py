"""Replay Dogpile intelligence selection, focus and scrolling on a mounted viewer.

Synthetic live inventories exercise the profile independently of the scenario
loader. The comparison uses the recorded row ordinals, counts and highlights.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from fast import create_snapshot, parse_output
from ui.headless import gse_literal

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]


def run(runtime):
    record = TOOLS / 'ui/observations/smac-gog-classic-hotseat-dogpile-intelligence.json'
    trace = json.loads(record.read_text())['observations'][0]['output']['trace']
    steps = []
    technology = 0
    base = 0
    names = []
    for row in trace:
        name = row['id']
        locations = row['locations']
        rows = locations.get('technologies', [])
        for item in rows:
            if item['label'] not in names:
                names.append(item['label'])
        step = dict(id=name)
        if name in ('the-hand-of-god-selected', 'righteous-sentence-selected'):
            base = 3 if name.startswith('the-hand') else 2
            step.update(action='base', row=base)
        elif name == 'nonlinear-mathematics-selected':
            technology = 8
            step.update(action='tech', row=8)
        elif name.startswith('wheel-'):
            reset = name == 'wheel-restored-top'
            step.update(action='wheel', delta=1 if reset else -1, count=40 if reset else 4)
        elif name == 'profile-closed':
            step.update(action='close')
        else:
            key = 'END' if name == 'tech-end' else 'HOME' if name == 'tech-home' else 'DOWN'
            step.update(action='key', key=key)
        if rows:
            step.update(first=names.index(rows[0]['label']), technology=technology, base=base,
                        count_visible=len(rows), highlight=[i for i, t in enumerate(rows) if t['selected']])
        steps.append(step)
    snapshot = create_snapshot(ROOT)
    script = 'GLSMAC_data/tests/intelligence_replay.gls.js'
    snapshot[script] = 'const steps = ' + gse_literal(steps) + ';\n' + (TOOLS / 'ui/_intelligence_replay.gls.js').read_text()
    with tempfile.TemporaryDirectory(prefix='intelligence-') as tmp:
        path = Path(tmp) / 'snapshot.json'
        path.write_text(json.dumps(snapshot))
        request = dict(script=script, runtime=str(runtime.resolve()), snapshot=str(path), prefix=tmp)
        p = subprocess.run(['node', str(TOOLS / 'gse-worker.cjs')], input=json.dumps(request),
                           text=True, capture_output=True, timeout=180)
    output = p.stdout + p.stderr
    if p.returncode or 'All tests passed.' not in output:
        raise RuntimeError(output[-6000:])
    print(f"PASS Dogpile intelligence profile, {len(steps)} checkpoints, {parse_output(output)['assertions']} assertions")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/wasm/bin/GLSMAC.js')
    run(parser.parse_args().runtime)
