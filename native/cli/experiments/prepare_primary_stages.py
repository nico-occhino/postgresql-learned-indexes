"""Prepare all frozen CLI windows on shared storage. Never submits jobs."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil

PROTOCOL = "docs/research/CLI_PG_REPLICATION_PREREGISTRATION.md"
OPTIONS = "docs/research/CLI_PG_REPLICATION_OPTIONS.json"
SPEC = "8ad6afc0f3180001230fc5c0e040e28c5e2754dc23dd41d6a017a3b0e695de03"
C1 = "9bd7bec3e3677160fd874ebe4507260fb5282be324a6ec3be185eb8fae259642"
CORPUS = "6e1c72378fee6a1018b7c131d9f171e51dd6e167d81e25d62116fb5a229b1df2"
CORPUS_BYTES = 1_000_000 * 768 * 2


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def receipt(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def checksums(root, paths, known=None):
    known = known or {}
    return "".join(f"{known[name] if name in known else digest(root / name)}  {name}\n"
                   for name in sorted(paths))


def copy_plan(origin, target, pin, panels):
    target.mkdir()
    ledger = origin / "plan.json"
    require(digest(ledger) == pin, "frozen plan digest mismatch")
    plan = json.loads(ledger.read_text())
    paths = set()
    for row in plan["batches"]:
        batch = row["index"]
        paths.update(f"batch_{batch:02d}/{tag}.u32" for tag in ("insert", "delete"))
        for panel in panels:
            meta = row["sets"][panel]
            q = meta["queries"]
            paths.update((q, q.removesuffix(".queries.f32") + ".query_ids.u64", meta["gold"]))
    for relative in sorted(paths):
        name = Path(relative)
        require(not name.is_absolute() and ".." not in name.parts, "invalid input path in plan")
        file = target / name
        file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin / name, file)
        require(digest(file) == plan["files"][relative], f"plan payload checksum differs: {relative}")
    shutil.copyfile(ledger, target / "plan.json")
    return {"plan.json": pin, **{name: plan["files"][name] for name in paths}}


def stage(args):
    args.output.mkdir()
    protocol = args.source / PROTOCOL
    protocol_text = protocol.read_text().splitlines()
    require(any(line.startswith("**Status: FROZEN") for line in protocol_text) and
            f"**Selected option: {args.option}.**" in protocol_text, "option is not frozen")
    design_file = args.source / OPTIONS
    design = json.loads(design_file.read_text())
    option = design["options"][args.option]
    workloads = option["workloads"]
    if args.remaining_w3:
        from native.cli.experiments.replication_contract import execution_windows

        require(args.option == "A" and any(line.startswith("## A2. W3 slow-host window partition")
                                           for line in protocol_text), "W3 execution amendment is absent")
        workloads = {"W3": workloads["W3"]}
        w3 = workloads["W3"]
        planned = {arm: execution_windows(design_file, "A", "W3", arm, w3["windows"])[1:]
                   for arm in w3["arms"]}
        expected_jobs = sum(len(w) for w in planned.values())
        expected_hours = sum(h for ranges in planned.values() for _, _, h in ranges)
    else:
        expected_jobs, expected_hours = option["jobs"], option["node_hours"]
    shared = args.output / "shared"
    shared.mkdir()
    corpus = shared / "corpus.f16le"
    with args.corpus.open("rb") as source, corpus.open("xb") as target:
        remaining = CORPUS_BYTES
        while remaining:
            data = source.read(min(remaining, 16 * 1024 * 1024))
            require(data, "source corpus is shorter than the frozen prefix")
            target.write(data)
            remaining -= len(data)
    require(digest(corpus) == CORPUS, "frozen corpus prefix differs")
    (shared / "frozen_protocol.sha256").write_text(checksums(args.source, [PROTOCOL]))
    (shared / "revision.txt").write_text(args.revision + "\n")
    release = json.loads((args.runtime / "release.json").read_text())
    require(release["source_revision"] == args.revision
            and digest(args.runtime / "gates.json") == release["gates_sha256"], "runtime receipt differs")
    for name in ("release.json", "gates.json", "runtime.sif", "runtime.tar.gz"):
        shutil.copyfile(args.runtime / name, shared / name)
    shutil.copyfile(args.source_tar, shared / "source.tar")
    shutil.copyfile(args.source / "native/cli/experiments/run_replication.pbs", shared / "run_replication.pbs")
    shared_hash = {p.name: digest(p) for p in shared.iterdir()}
    jobs = []
    for workload, window_spec in workloads.items():
        plan_dir = shared / f"plan-{workload}"
        plan_hash = copy_plan(args.plans / f"{workload}-{design['seed']}", plan_dir,
                              design["ledgers"][workload], window_spec["panels"])
        for arm in window_spec["arms"]:
            windows = planned[arm] if args.remaining_w3 else window_spec["windows"]
            for first, last, hours in windows:
                require(1 <= hours <= 24, "window request exceeds the freeze limit")
                name = f"{workload.lower()}-{arm.lower()}-{first:02d}-{last:02d}"
                out = args.output / name
                inputs = out / "inputs"
                inputs.mkdir(parents=True)
                for file in ("source.tar", "run_replication.pbs", "revision.txt"):
                    (out / file).hardlink_to(shared / file)
                for file in ("release.json", "gates.json", "runtime.sif", "runtime.tar.gz",
                             "corpus.f16le", "frozen_protocol.sha256"):
                    (inputs / file).hardlink_to(shared / file)
                shutil.copytree(plan_dir, inputs / "plan", copy_function=lambda a, b: Path(b).hardlink_to(a))
                receipt(inputs / "job.json", {"profile": "primary", "workload": workload, "arm": arm,
                        "seed": design["seed"], "option": args.option, "window": [first, last], "b_max": 500,
                        "options_sha256": digest(design_file), "plan_sha256": design["ledgers"][workload],
                        "corpus_sha256": CORPUS, "spec_sha256": SPEC, "c1_sha256": C1})
                receipt(inputs / "selection.json", {"b_max": 500, "commit": (
                        "73ea462f8f213964e7304e5c082bf03423bcbce1" if arm == "C-CLI"
                        else "0665c528e3269b58266e0a7ef947b1597dff43b1")})
                known = {f"inputs/{p.name}": shared_hash[p.name] for p in inputs.iterdir() if p.name in shared_hash}
                known.update({f"inputs/plan/{key}": value for key, value in plan_hash.items()})
                (out / "inputs.sha256").write_text(checksums(
                    out, [*known, "inputs/job.json", "inputs/selection.json"], known))
                (out / "STAGE.sha256").write_text(checksums(
                    out, ["source.tar", "run_replication.pbs", "revision.txt", "inputs.sha256"], shared_hash))
                jobs.append({"stage": name, "workload": workload, "arm": arm, "window": [first, last],
                             "hours": hours, "stage_sha256": digest(out / "STAGE.sha256")})
    require(len(jobs) == expected_jobs and sum(j["hours"] for j in jobs) == expected_hours,
            "stage count or accounting differs")
    receipt(args.output / "jobs.json", {"revision": args.revision, "option": args.option, "jobs": jobs})
    for path in sorted(args.output.rglob("*"), reverse=True):
        path.chmod(path.stat().st_mode & ~0o222)
    args.output.chmod(args.output.stat().st_mode & ~0o222)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "source-tar", "plans", "corpus", "runtime", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--option", choices=("A", "B"), required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--remaining-w3", action="store_true", help="Stage only the amended W3 continuation")
    stage(parser.parse_args())


if __name__ == "__main__":
    main()
