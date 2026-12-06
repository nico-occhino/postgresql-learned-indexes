"""Reuse pinned input paths; explicitly replace the earlier timing scope."""
import json
from pathlib import Path
import runpy
import sys

runpy.run_module('native.dli.experiments.make_fpg_timing_config',run_name='__main__')
path=Path(sys.argv[2])
config=json.loads(path.read_text())
for key in ('projection_only','timing_batches','timing_queries'):
    del config[key]
config.update(diagnostic_only=True,all_validation_queries=True,batches_per_workload=21)
path.write_text(json.dumps(config,indent=2)+'\n')
