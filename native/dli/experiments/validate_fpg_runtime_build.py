"""Read-only admission of a completed cluster build, before native smoke."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re


def digest(path):
    h=sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()


def admit(root):
    checked={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        wanted,name=line.split(maxsplit=1)
        path=(root/name).resolve()
        if not path.is_relative_to(root.resolve()) or name in checked or digest(path)!=wanted:
            raise ValueError('invalid build archive checksum entry')
        checked[name]=wanted
    required={'runtime.tar.gz','binaries.sha256','glibc-requirements.txt','build-environment.txt',
              'configure.log','postgresql-build.log','postgresql-install.log','extensions-build.log','extensions-install.log'}
    if not required.issubset(checked): raise ValueError('build receipt incomplete')
    env=(root/'build-environment.txt').read_text()
    if 'glibc 2.43' not in env or 'PostgreSQL) 18.6' not in env:
        raise ValueError('unexpected runtime version')
    binaries={}
    for line in (root/'binaries.sha256').read_text().splitlines():
        value,name=line.split(maxsplit=1)
        if name in binaries or not name.startswith('runtime/') or '..' in Path(name).parts:
            raise ValueError('invalid runtime file receipt')
        binaries[name]=value
    names=['runtime/lib/postgresql/'+name+'.so' for name in ('vector','lmi','task43_counter')]
    if not all(name in binaries for name in names+['runtime/bin/postgres','runtime/bin/pg_config']):
        raise ValueError('missing runtime component')
    requirements={}
    name=None
    for line in (root/'glibc-requirements.txt').read_text().splitlines():
        if line.startswith('runtime/'):
            name=line;requirements[name]=set()
        elif name:
            requirements[name].update(re.findall(r'GLIBC_([0-9]+(?:\.[0-9]+)+)',line))
    return {'build_archive_pass':True,'native_smoke_pending':True,'files':checked,
            'native_libraries_sha256':{name:binaries[name] for name in names},
            'binary_count':len(binaries),'sha256sums_sha256':digest(root/'SHA256SUMS'),
            'required_glibc':{name:sorted(values,key=lambda v:tuple(map(int,v.split('.')))) for name,values in requirements.items()}}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();a.output.write_text(json.dumps(admit(a.archive),indent=2,sort_keys=True)+'\n')
