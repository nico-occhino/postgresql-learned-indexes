"""Add current CLI/C-CLI to the pinned DLI-best overlay without replacing DLI.

Run only on a disposable already-overlaid pgvector source tree. Caller pins
the CLI source commit/archive and records output hashes in the build manifest.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil

BASE_HEADER = '50b772a6b400bfe8d1842ba1a8e405c249b7a242e91382b7c462b4591d71b1c6'


def once(text, before, after):
    if text.count(before)!=1:
        raise ValueError('unexpected combined-build source anchor')
    return text.replace(before,after,1)


def apply(tree, current):
    src=Path(tree)/'src'
    current=Path(current)
    header=(src/'lmi_router.h').read_bytes()
    if sha256(header).hexdigest()!=BASE_HEADER:
        raise ValueError('not the pinned DLI-best router header')
    text=header.decode()
    cli_header=(current/'native/lmi/fork/lmi_router.h').read_text()
    start=cli_header.index('    /* The CLI-specific decoder represents a CLC1 router')
    end=cli_header.index('    for (int i = 0; i < model->hidden; i++)',start)
    branch=cli_header[start:end]
    text=once(text,'float *hidden = palloc_array(float, model->hidden);','float *hidden = NULL;')
    text=once(text,'    for (int i = 0; i < model->hidden; i++)',branch+'    for (int i = 0; i < model->hidden; i++)')
    vector=(src/'vector.c').read_text()
    vector=once(vector,'#include "vector.h"','#include "vector.h"\n\nextern void CliInit(void);')
    vector=once(vector,'\tIvfflatInit();','\tIvfflatInit();\n\tCliInit();')
    files=list((current/'native/cli/fork').glob('*.c'))+list((current/'native/cli/fork').glob('*.h'))
    if len(files)!=8 or any((src/f.name).exists() for f in files):
        raise ValueError('unexpected or previously applied CLI source set')
    for file in files:
        shutil.copyfile(file,src/file.name)
    (src/'lmi_router.h').write_text(text)
    (src/'vector.c').write_text(vector)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tree',type=Path);p.add_argument('current_source',type=Path)
    args=p.parse_args();apply(args.tree,args.current_source)
