"""Train outside maintenance locks and validate the complete input before publishing."""
import struct
import tempfile
import time

import numpy as np
from psycopg.pq import TransactionStatus

from native.dli.experiments.run_native300k import (
    export_stream, finish_compaction, publish, read_stream, train_export, write,
)


def physical_index(db, index):
    return db.execute(
        "SELECT oid, pg_relation_filenode(oid) FROM pg_catalog.pg_class WHERE oid=%s::regclass",
        (index,),
    ).fetchone()


def source_identity(header, profile, physical):
    return (physical, header, profile["source_generation"], profile["export_sha256"])


def current_source(db, index, retrain):
    header = db.execute("SELECT dli_research.temporal_training_range(%s::regclass,%s,0,0)",
                        (index, retrain), binary=True).fetchone()[0]
    if not header:
        return None
    dimensions, _, _ = struct.unpack(">III", header)
    # Asking for one row minimizes transfer and spooling. The native exporter
    # still hashes every input vector in traversal order under the publish locks.
    data = np.empty((1, dimensions), dtype="<f2")
    profile = read_stream(db, data, index, retrain, [0], [0], header)
    return source_identity(header, profile, physical_index(db, index))


def compact_unlocked(db, events, iteration, retrain, threads, index, *, export_mode, observe=None):
    if export_mode not in ("full", "sample"):
        raise ValueError("unlocked training requires a streaming export")
    if not db.autocommit or db.info.transaction_status != TransactionStatus.IDLE:
        raise ValueError("unlocked training requires an idle autocommit connection")

    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="dli-training-") as temp:
        with db.transaction():
            db.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            export = export_stream(db, index, retrain, iteration, threads, export_mode, temp)
            if export is None:
                # Reuse needs no trainer. Keep it in the original transaction
                # and under the usual native locks.
                wal = db.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
                result = publish(db, index, None, retrain, None, wal)
                commit_started = time.perf_counter()
            else:
                header, _, _, profile = export
                ticket = source_identity(header, profile, physical_index(db, index))
        if export is None:
            event = finish_compaction(result, None, started, commit_started, iteration)
        else:
            if observe:
                observe("after_export_commit")
            model, training = train_export(export, iteration, threads, observe)
            del export
            with db.transaction():
                db.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
                validation_started = time.perf_counter()
                observed = current_source(db, index, retrain)
                validation_seconds = time.perf_counter() - validation_started
                if observed == ticket:
                    # The revalidation call holds the same heap and index
                    # locks through this publish. Reordering, changed vectors,
                    # a new generation or a replacement physical file invalidates the ticket.
                    wal = db.execute("SELECT pg_current_wal_insert_lsn()").fetchone()[0]
                    result = publish(db, index, model, retrain, training, wal)
                    commit_started = time.perf_counter()
            if observed == ticket:
                event = finish_compaction(result, training, started, commit_started, iteration)
            else:
                event = {"published": False, "stale_training_source": True, "iteration": iteration,
                         "training": training, "maintenance_ms": 1000 * (time.perf_counter() - started)}
            event["revalidation_seconds"] = validation_seconds
    event["unlocked_training"] = True
    write(events, event)
    return event
