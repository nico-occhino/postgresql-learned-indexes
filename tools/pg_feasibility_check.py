"""Read-only check of the four feasibility paths. Run in $A10 with wave/key/arm/PBS id."""
import hashlib
import json
from pathlib import Path
import sys


def require(ok, label):
    if not ok:
        raise ValueError(label)


def verify(wave, key, arm, job):
    if wave == 'cli':
        path = Path(f'dpg-gate-S2-{arm}-{job}')
    elif wave == 'static':
        path = Path(f'pg-static-{key}-{job}')
    elif wave in ('streams','a9'):
        path = Path(f'pg-pilot-{key}-{arm}-{job}')
    else:
        raise ValueError('unknown feasibility wave')
    files = set()
    for line in (path/'SHA256SUMS').read_text().splitlines():
        sha, name = line.split(maxsplit=1)
        file = Path(name)
        require(not file.is_absolute() and '..' not in file.parts and file not in files, name)
        files.add(file)
        with (path/file).open('rb') as f:
            h = hashlib.sha256()
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
            require(h.hexdigest() == sha, name)
    def read(name):
        require(Path(name) in files, name)
        return (path/name).read_text()
    require(not any(f.name == 'FAILED.json' for f in files), 'failure record')
    if wave == 'cli':
        parity = json.loads(read('parity.log'))
        require(parity['parity'] == 'PASS', parity)
        probes = [json.loads(read(f)) for f in files if f.name.endswith('.probe.json')]
        require(len(probes)==2 and len({p['cpu_model'] for p in probes})==1 and
                all(p['host'].startswith('adan') for p in probes), probes)
        require(len([f for f in files if f.name.endswith('.stopped')])==2, 'server stops')
        for side in ('reference',arm):
            require(json.loads(read(side+'/driver_complete.json'))['complete'], side)
            require(json.loads(read(side+'/gates.json'))['pass'],side)
        return probes[0]['cpu_model']
    require('database system is shut down' in read('server.log'), 'server shutdown')
    if wave == 'static':
        log = read('fixture.log').splitlines()
        require(read('complete').strip()=='PASS','completion')
        require([int(l.split()[1]) for l in log if l.startswith('rebuild ')]==[0,4], 'cadence')
        require([int(l.split()[2]) for l in log if l.startswith('pass '+key+' ')]==list(range(5)), 'answers')
    else:
        pilot = json.loads(read('pilot.json'))
        cfg, counts = pilot['config'], pilot['gates']
        require(pilot['primary'] is False and cfg['arm']==arm and cfg['matched_cleanup'], 'pilot scope')
        require(cfg['set']==('synthetic' if wave=='a9' else 'ids_val' if key.startswith('W3-') else 'val'), 'panel')
        require(counts['accounting']==8*len(cfg['grid']) and counts['membership']==2
                and counts['global_oracle_independent']==8,'gates')
        batches = [json.loads(l) for l in read('batches.jsonl').splitlines()]
        require([b['batch'] for b in batches]==[0,1], 'batches')
        if arm in ('hnsw','ivfflat') and (key.endswith('-W2') or key.startswith(('W4-','W5-'))):
            require(batches[1]['shards'][0]['control_vacuum_s']>=0,'cleanup evidence')
    return 'PASS'


if __name__ == '__main__':
    print(verify(*sys.argv[1:]))
