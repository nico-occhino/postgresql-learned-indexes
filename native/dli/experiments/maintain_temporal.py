"""Poll and maintain an owned temporal DLI index using PostgreSQL's environment."""
import argparse
import sys
import time

import psycopg

from native.dli.experiments.run_native300k import compact, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", help="schema-qualified temporal DLI index")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--training-chunk-rows", type=int, default=100_000)
    parser.add_argument("--training-export", choices=("range", "full", "sample"), default="range")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.interval <= 0 or args.threads < 1 or args.training_chunk_rows < 1:
        parser.error("interval, threads and training chunk rows must be positive")

    with psycopg.connect("", autocommit=True) as db:
        # Polling is advisory. An idle worker does not take the maintenance
        # locks. compact() takes fresh locks and rechecks even after races.
        while True:
            status = db.execute("SELECT dli_research.temporal_status(%s::regclass)",
                                (args.index,)).fetchone()[0]
            if status["ready"]:
                compact(db, sys.stdout, status["generation"], False, args.threads,
                        args.training_chunk_rows, args.index, export_mode=args.training_export)
            elif args.once:
                write(sys.stdout, {"published":False, **status})
            if args.once:
                return
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
