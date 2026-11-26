"""Decision rule for the preregistered, single-writer Shift replay."""

BUFFER_CAPACITY = 5_000
ARITY = 10
THRESHOLD = 8


def publication_decision(census):
    """Return the occupied-target decision before a normal DLI publication.

    Counts are from the active generation. The replay is insert-only and
    serialized, so the publication must validate the predicted level and
    reuse decision against its returned event before accepting a result.
    """
    incoming = census["buffer_live"]
    if incoming < BUFFER_CAPACITY:
        raise ValueError("buffer is below its publication threshold")
    levels = {entry["level"]: entry["buckets"] for entry in census["levels"]}
    level, capacity = 1, BUFFER_CAPACITY * ARITY
    while True:
        buckets = levels.get(level, ())
        counts = [bucket["live"] for bucket in buckets]
        retained = sum(counts)
        if incoming + retained <= capacity:
            break
        incoming += retained
        level += 1
        capacity *= ARITY
    maximum = max(counts, default=0)
    return {
        "generation": census["generation"],
        "target_level": level,
        "occupied": retained > 0,
        "allocated_buckets": len(counts),
        "live_postings": retained,
        "maximum_bucket": maximum,
        "max_over_mean": maximum * len(counts) / retained if retained else None,
        "retrain": level >= 2 and retained > 0 and maximum * len(counts) >= THRESHOLD * retained,
    }
