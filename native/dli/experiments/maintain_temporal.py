"""Poll and maintain an owned temporal DLI index using PostgreSQL's environment."""
import argparse
from contextlib import ExitStack, closing
import sys
import time

import psycopg

from native.dli.experiments.run_native300k import compact, write
from native.dli.experiments.unlocked_training import compact_unlocked


def wait_for_write(listener, heap, interval):
    """Wake for our heap while retaining the periodic readiness check."""
    # Close the generator before doing any other work on this connection.
    with closing(listener.notifies(timeout=interval)) as notifications:
        for notice in notifications:
            if notice.payload == heap:
                return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", help="schema-qualified temporal DLI index")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--training-chunk-rows", type=int, default=100_000)
    parser.add_argument("--training-export", choices=("range", "full", "sample"), default="range")
    parser.add_argument("--unlocked-training", action="store_true",
                        help="train outside write-blocking locks and revalidate before publication")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--listen", action="store_true",
                        help="wake on an installed statement trigger, with polling as a backstop")
    args = parser.parse_args()
    if args.interval <= 0 or args.threads < 1 or args.training_chunk_rows < 1:
        parser.error("interval, threads and training chunk rows must be positive")

    if args.unlocked_training and args.training_export == "range":
        parser.error("--unlocked-training requires --training-export full or sample")

    with ExitStack() as stack:
        db = stack.enter_context(psycopg.connect("", autocommit=True))
        listener = None
        if args.listen and not args.once:
            heap = db.execute("SELECT indrelid::text FROM pg_catalog.pg_index WHERE indexrelid=%s::regclass",
                              (args.index,)).fetchone()
            if heap is None:
                parser.error("index must identify a PostgreSQL index")
            listener = stack.enter_context(psycopg.connect("", autocommit=True))
            # LISTEN commits before the initial readiness check, so no write
            # between startup and the first sleep can be missed.
            listener.execute("LISTEN dli_temporal_maintenance")
        # Polling is advisory. An idle worker does not take the maintenance
        # locks. compact() takes fresh locks and rechecks even after races.
        while True:
            status = db.execute("SELECT dli_research.temporal_status(%s::regclass)",
                                (args.index,)).fetchone()[0]
            if status["ready"] and args.unlocked_training:
                event = compact_unlocked(db, sys.stdout, status["generation"], False, args.threads,
                                         args.index, export_mode=args.training_export)
                # Try a fresh export once before backing off to LISTEN/poll.
                if event.get("stale_training_source") and not args.once:
                    status = db.execute("SELECT dli_research.temporal_status(%s::regclass)",
                                        (args.index,)).fetchone()[0]
                    if status["ready"]:
                        compact_unlocked(db, sys.stdout, status["generation"], False, args.threads,
                                         args.index, export_mode=args.training_export)
            elif status["ready"]:
                compact(db, sys.stdout, status["generation"], False, args.threads,
                        args.training_chunk_rows, args.index, export_mode=args.training_export)
            elif args.once:
                write(sys.stdout, {"published":False, **status})
            if args.once:
                return
            if listener is None:
                time.sleep(args.interval)
            else:
                wait_for_write(listener, heap[0], args.interval)


if __name__ == "__main__":
    main()
