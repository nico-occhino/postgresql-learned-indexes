"""Synthetic W2 windows through both command-line entry points."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Sensitivity(unittest.TestCase):
    def test_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp)
            for i, arm in enumerate(("dli_best", "ivfflat", "hnsw")):
                prefix = "fpg-sens-vacuum" if i else "fpg-primary"
                ledger = a / ("fpg-sens-vacuum-submissions.tsv" if i else "fpg-primary-test-submissions.tsv")
                for s in ("1", "0.3", "0.1", "0.03", "0.01"):
                    name = "test_ind_" + s
                    with ledger.open("a") as f:
                        print(100+i, "W2", arm, name, 0, 20, 12 if i else "-", sep="\t", file=f)
                    d = a / f"{prefix}-W2-{arm}-{name}-b0-20-{100+i}"
                    w = d / "run/W2"
                    w.mkdir(parents=True)
                    (d / "run/driver_complete.json").write_text("{}")
                    (w / "batches.jsonl").write_text("".join(
                        json.dumps(dict(batch=b, arm=arm, workload="W2", control_vacuum_s=1)) + "\n"
                        for b in range(1, 21)))
                    with (w / "runtime.jsonl").open("w") as log, (w / "rows.jsonl").open("w") as rows:
                        for b in range(21):
                            print(json.dumps(dict(batch=b)), file=log)
                            for k in (1, 2):
                                print(json.dumps(dict(arm=arm, workload="W2", batch=b, query=0, set=name, budget=k, k_eff=30,
                                                      recall30_g1=15*k, scored_total=100*k*(i+1),
                                                      elapsed_ns=1000*k*(i+1))), file=rows)
                    (d / "SHA256SUMS").write_text("".join(
                        hashlib.sha256(p.read_bytes()).hexdigest() + "  " + str(p.relative_to(d)) + "\n"
                        for p in sorted(w.iterdir())))
            with (a / "fpg-primary-test-submissions.tsv").open("a") as f:
                print("999\tW2\thnsw\ttest_ind_1\t0\t20\t-", file=f)
            make = [sys.executable, "-IB", ROOT / "tools/task43_make_inputs.py", "fpg-sens", a]
            subprocess.run(make + [a / "inputs"], check=True)
            cmd = [sys.executable, "-IB", "-c",
                   "import sys; sys.path.insert(0,sys.argv.pop(1)); import analyze_task43 as m; "
                   "m.SENS_N=1; m.SENS_GRIDS=dict.fromkeys(m.SENS_GRIDS,{1,2}); m.main()",
                   ROOT / "native/dli/experiments"]
            def analyze(mode):
                return subprocess.run(cmd + [mode, "--root", a.parent, "--inputs", a / "inputs",
                                             "--resamples", "10", "--output", a / mode], capture_output=True)
            for mode in ("fpg-sens",):
                result = analyze(mode)
                self.assertEqual(result.returncode, 0, result.stderr)
            actual = json.loads((a / "fpg-sens").read_text())["comparisons"]
            self.assertIn(b"cannot enter confirmatory", analyze("fpg").stderr)
            sys.path.insert(0, str(ROOT / "native/dli/experiments"))
            import analyze_task43 as model
            inputs = json.loads((a / "inputs").read_text())
            expected = [r for r in model.fpg(inputs, a.parent, 10)["comparisons"]
                        if r["workload"] == "W2" and r["Y"] in ("ivfflat", "hnsw")]
            for r in expected:
                r.pop("decision_before_bound_rule", None)
                r["decision"] = "descriptive"
            self.assertEqual(len(actual), 20)
            self.assertEqual(actual, expected)
            original = (a / "inputs").read_bytes()
            for field, value, error in [("dir", "fpg-primary-W2-hnsw-b0", b"incorrect sensitivity"),
                                        ("sha256sums_sha256", "bad", b"untrusted checksum")]:
                altered = json.loads(original)
                altered["runs"][-1][field] = value
                (a / "inputs").write_text(json.dumps(altered))
                self.assertIn(error, analyze("fpg-sens").stderr)
            (a / "inputs").write_bytes(original)
            for filename, change, error in [
                    ("rows.jsonl", lambda x: x[2:], b"missing sensitivity cells"),
                    ("rows.jsonl", lambda x: x+x[:1], b"duplicate F-PG"),
                    ("rows.jsonl", lambda x: x[1:], b"missing budget or query"),
                    ("batches.jsonl", lambda x: x[1:], b"control VACUUM")]:
                path = w / filename
                raw = path.read_bytes()
                sums = (d / "SHA256SUMS").read_bytes()
                path.write_bytes(b"".join(change(raw.splitlines(True))))
                (d / "SHA256SUMS").write_bytes(sums.replace(hashlib.sha256(raw).hexdigest().encode(),
                                                          hashlib.sha256(path.read_bytes()).hexdigest().encode()))
                altered = json.loads(original)
                altered["runs"][-1]["sha256sums_sha256"] = hashlib.sha256((d / "SHA256SUMS").read_bytes()).hexdigest()
                (a / "inputs").write_text(json.dumps(altered))
                self.assertIn(error, analyze("fpg-sens").stderr)
                path.write_bytes(raw)
                (d / "SHA256SUMS").write_bytes(sums)
            (a / "inputs").write_bytes(original)
            (d / "run/FAILED.json").write_text("{}")
            self.assertNotEqual(subprocess.run(make + [a / "bad"], capture_output=True).returncode, 0)
            (d / "run/FAILED.json").unlink()
            (w / "rows.jsonl").write_text("")
            self.assertIn(b"checksum mismatch", analyze("fpg-sens").stderr)

    def test_ranges(self):
        from task43_make_inputs import fpg_coverage
        for parts in (["0:400", "401:1000"], ["0:999"], ["0:501", "500:1000"]):
            runs = [dict(workload="W2", arm="hnsw", sets=["test_ind_1"], batches="0:21", queries=q)
                    for q in parts]
            self.assertTrue(fpg_coverage(runs, panel_size=1000)["problems"])
