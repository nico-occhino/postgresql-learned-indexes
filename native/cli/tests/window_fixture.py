"""Rehearse all CLI arms on a checksum-pinned W1 validation prefix."""

import argparse
import json
from pathlib import Path
import shutil

import psycopg
from psycopg import sql

from native.cli.experiments.analyze_primary import rows_for_windows
from native.cli.experiments.replication_contract import (
    C1_SHA256, Inputs, SPEC_SHA256, emit, pinned_file, read_json, sha_file,
)
from native.cli.experiments.run_primary import run
from native.cli.experiments.validate_primary import validate
from native.cli.trainer import configure_runtime

PLAN_SHA256 = "985cd223cd12bc2445d03dcc8c19fcb7ece6d53efcec0f3c483d318f50674afb"
WINDOWS = ((0, 2), (0, 0), (1, 2))
ARMS = ("CLI", "CLI-I", "C-CLI")
QUERY_COUNT = 2


def write_json(path, value):
    with path.open("x") as stream:
        emit(stream, value)


def prepare(plan_root, corpus, output):
    source = read_json(pinned_file(plan_root, "plan.json", PLAN_SHA256))
    assert source["scenario"] == "insert_only" and source["seed"] == 20261202
    plan = output / "common/plan"
    plan.mkdir(parents=True)
    prefix = source["batches"][:3]
    rows = prefix[-1]["live_count"]
    with corpus.open("rb") as src, (output / "common/corpus.f16le").open("xb") as dst:
        for _ in range(rows):
            row = src.read(768 * 2)
            assert len(row) == 768 * 2
            dst.write(row)
    for name, width in (("val.queries.f32", 768 * 4), ("val.query_ids.u64", 8)):
        with pinned_file(plan_root, name, source["files"][name]).open("rb") as stream:
            (plan / name).write_bytes(stream.read(QUERY_COUNT * width))
    for row in prefix:
        batch = row["index"]
        relative = f"batch_{batch:02d}"
        (plan / relative).mkdir()
        for tag in ("insert.u32", "delete.u32"):
            name = f"{relative}/{tag}"
            shutil.copyfile(pinned_file(plan_root, name, source["files"][name]), plan / name)
        gold = row["sets"]["val"]["gold"]
        with pinned_file(plan_root, gold, source["files"][gold]).open("rb") as stream:
            (plan / gold).write_bytes(stream.read(QUERY_COUNT * 30 * 8))
        row["sets"] = {"val": {"queries": "val.queries.f32", "gold": gold, "n": QUERY_COUNT}}
    hashes = {str(path.relative_to(plan)): sha_file(path) for path in sorted(plan.rglob("*")) if path.is_file()}
    write_json(plan / "plan.json", {"scenario": "insert_only", "seed": 20261202,
                                   "rows": rows, "batches": prefix, "files": hashes})
    plan_sha, corpus_sha = sha_file(plan / "plan.json"), sha_file(output / "common/corpus.f16le")
    for arm in ARMS:
        for first, last in WINDOWS:
            inputs = output / "inputs" / f"{arm}-{first}-{last}"
            shutil.copytree(output / "common", inputs, copy_function=lambda a, b: Path(b).hardlink_to(a))
            write_json(inputs / "selection.json", {"b_max": 500})
            write_json(inputs / "job.json",
                       {"profile": "fixture", "workload": "W1", "arm": arm, "seed": 20261202,
                        "spec_sha256": SPEC_SHA256, "c1_sha256": C1_SHA256, "b_max": 500, "k": 30,
                        "dimensions": 768, "grid": [1000], "exhaustive": 2_000_000, "panels": ["val"],
                        "audit": 1, "window": [first, last], "plan_sha256": plan_sha, "corpus_sha256": corpus_sha})


def run_window(socket, staged_inputs, output):
    inputs = Inputs(staged_inputs, fixture=True)
    name = output.name.lower().replace("-", "_")
    with psycopg.connect(host=str(socket), dbname="postgres", autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    runtime = configure_runtime(1)
    output.mkdir()
    with psycopg.connect(host=str(socket), dbname=name) as conn:
        def capture(connection, batch):
            if batch == inputs.first:
                connection.execute("CREATE FUNCTION cli_fixture_generation(regclass) RETURNS text "
                                   "AS '$libdir/vector', 'cli_fixture_generation' LANGUAGE C STRICT")
            value, = connection.execute("SELECT cli_fixture_generation('cli_primary_idx')").fetchone()
            (output / f"generation_{batch:02d}.txt").write_text(value, encoding="ascii")

        run(conn, inputs, output, runtime, fixture_state=capture)
    receipt = validate(inputs, output)
    write_json(output / "validation.json", receipt)
    print(f"{name} {receipt['counts']}", flush=True)


def compare(stages, outputs):
    result = {"source_plan_sha256": PLAN_SHA256, "arms": {}}
    for arm in ARMS:
        paths = [outputs / f"{arm}-{a}-{b}" for a, b in WINDOWS]
        inputs = Inputs(stages / paths[0].name / "inputs", fixture=True)
        hashes = {}
        for (first, _), window in zip(WINDOWS[1:], paths[1:]):
            name = f"generation_{first:02d}.txt"
            assert (window / name).read_bytes() == (paths[0] / name).read_bytes()
            hashes[str(first)] = sha_file(window / name)

        def comparable(rows):
            fields = ("batch", "panel", "query_id", "position", "budget", "returned", "distances", "counters")
            return [tuple(row[k] for k in fields) for row in rows]

        assert comparable(rows_for_windows(inputs, list(reversed(paths[1:])))) == comparable(
            rows_for_windows(inputs, paths[:1]))
        for bad in (paths[1:2], [paths[1], paths[1], paths[2]]):
            try:
                rows_for_windows(inputs, bad)
            except ValueError as error:
                assert "coverage" in str(error)
            else:
                raise AssertionError("archive assembly accepted missing or duplicate coverage")
        result["arms"][arm] = {"first_batch_native_state_sha256": hashes, "duplicate_and_missing_rejected": True,
                               "counts": [read_json(p / "validation.json")["counts"] for p in paths]}
    write_json(outputs / "window_fixture.json", result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    for action, names in (("prepare", ("plan", "corpus", "output")), ("run", ("socket", "inputs", "output")),
                          ("compare", ("stages", "outputs"))):
        c = sub.add_parser(action)
        for name in names:
            c.add_argument("--" + name, type=Path, required=True)
    a = vars(p.parse_args())
    action = a.pop("action")
    {"prepare": prepare, "run": run_window, "compare": compare}[action](*a.values())


if __name__ == "__main__":
    main()
