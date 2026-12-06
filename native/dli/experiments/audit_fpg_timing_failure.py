"""Read-only admission/diagnosis of an incomplete F-PG timing archive.

A passed checksum is integrity evidence, never permission to accept a failed
coverage gate or extrapolate a complete runtime from an incomplete segment.
Only a small derived receipt is written; source run files remain untouched.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def audit(archive, pgvector):
    archive = archive.resolve()
    checked = {}
    for line in (archive / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        path = (archive / name).resolve()
        if not path.is_relative_to(archive) or name in checked or sha(path) != expected:
            raise ValueError('unsafe, duplicate or mismatching archive checksum')
        checked[name] = expected
    def rows(name):
        if './' + name not in checked and name not in checked:
            raise ValueError('unsealed evidence: ' + name)
        return [json.loads(line) for line in (archive / name).read_text().splitlines()]
    coverage = rows('run/W1/coverage.jsonl')
    failed = [row for row in coverage if not row['pass']]
    ledgers = rows('run/W1/batches.jsonl')
    oracles = rows('run/W1/oracle.jsonl')
    config = json.loads((archive / 'config.json').read_text())
    failures = []
    for row in failed:
        key = tuple(row[x] for x in ('workload', 'arm', 'batch', 'set', 'query'))
        oracle = next(o for o in oracles if tuple(o[x] for x in ('workload', 'arm', 'batch', 'set', 'query')) == key)
        ledger = next(l for l in ledgers if l['arm'] == row['arm'] and l['batch'] == row['batch'])
        failures.append({**row, 'live_count': ledger['live_count'],
                         'high_work_knob': config['grids'][row['arm']][-1],
                         'oracle_count': len(oracle['ids'])})
    with tarfile.open(pgvector, 'r:gz') as tar:
        member = next(m for m in tar.getmembers() if m.name.endswith('/src/hnswscan.c'))
        source = tar.extractfile(member).read()
    lines = source.decode().splitlines()
    anchors = [i for i, line in enumerate(lines) if 'previousDistance' in line or 'maxScanTuples' in line or 'maxMemory' in line]
    excerpts = [{'first_line': max(0, i-3)+1, 'source': '\n'.join(lines[max(0,i-3):i+5])} for i in anchors]
    return {'checksums_pass': True, 'archive_manifest_sha256': sha(archive / 'SHA256SUMS'),
            'files_checked': len(checked), 'coverage_checked': len(coverage),
            'coverage_passed': len(coverage)-len(failed), 'failures': failures,
            'measured_rows_before_stop': len(rows('run/W1/rows.jsonl')),
            'completed_arm_batches': rows('run/W1/runtime.jsonl'),
            'complete_timing_projection_available': False,
            'pgvector_archive_sha256': sha(pgvector),
            'hnswscan_sha256': hashlib.sha256(source).hexdigest(),
            'source_excerpts': excerpts,
            'shutdown_recorded': 'database system is shut down' in (archive / 'server.log').read_text(),
            'verdict': 'STOP: high-work candidate coverage failed; no rehearsal or primary acceptance'}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('pgvector_archive', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    a.output.write_text(json.dumps(audit(a.archive, a.pgvector_archive), indent=2, sort_keys=True)+'\n')
