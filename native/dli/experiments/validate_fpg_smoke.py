"""Read-only smoke admission; never substitutes for the full rehearsal gate."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return h.hexdigest()


def admit(root):
    checked={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        value,name=line.split(maxsplit=1)
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()) or name in checked or digest(path)!=value:
            raise ValueError('smoke checksum mismatch or unsafe entry')
        checked[name]=value
    def load(name):
        if './'+name not in checked and name not in checked:raise ValueError('unsealed evidence')
        return json.loads((root/name).read_text())
    audit=load('audit.json');four=load('four-arm-2k.json');cli=load('cli-dedrift.json')
    if not audit['pass'] or not four['pass'] or len(four['rows'])!=4:raise ValueError('native smoke gate failed')
    if any(not row['top30_exact'] or row['total_scored']!=row['index_scored']+row['rerank_scored'] for row in four['rows']):raise ValueError('four-arm accounting mismatch')
    if any(audit['workloads'][w]['rows']!=48 or audit['workloads'][w]['coverage_checks']!=24 for w in ('W1','W2')):raise ValueError('stream incomplete')
    if set(cli['gates'])!={'cli_entropy','cli_i'} or any(row['publication']!='published' or row['selected_generation']!=2 for row in cli['gates'].values()):raise ValueError('CLI publication missing')
    if 'generation 3' not in (root/'ccli-publication.log').read_text():raise ValueError('C-CLI publication missing')
    if 'database system is shut down' not in (root/'server.log').read_text():raise ValueError('server stop evidence missing')
    return {'pass':True,'four_arm_checks':4,'stream_requests':96,'stream_coverage_checks':48,
            'cli_publication':'PASS','ccli_publication':'PASS','server_stopped':True,
            'sha256sums_sha256':digest(root/'SHA256SUMS'),'files':checked}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.write_text(json.dumps(admit(a.archive),indent=2,sort_keys=True)+'\n')
