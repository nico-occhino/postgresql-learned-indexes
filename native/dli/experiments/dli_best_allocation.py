"""Replay the proportional budget from raw planner inputs and independent censuses."""
from itertools import groupby
import math

from native.dli.experiments.temporal_quality import traced


def proportional_control(budget, inputs, census):
    if budget <= 0:
        raise ValueError("budget must be positive")
    buffer, records = inputs
    if buffer != census["buffer_slots"]:
        raise ValueError("buffer slot accounting differs from the independent census")
    selected = [[0, 0, buffer]] if buffer else []
    scored = census["buffer_live"]
    levels = {row["level"]: row["buckets"] for row in census["levels"]}
    live = {level: sum(r["live"] for r in buckets) for level, buckets in levels.items()}
    total = sum(live.values())
    seen = []
    for level, entries in groupby(records, key=lambda r: r[0]):
        seen.append(level)
        rows = list(entries)
        expected = levels[level]
        quota = max(1, budget * live[level] // total) if total else 1
        if len(rows) != len(expected):
            raise ValueError("native bucket count differs from the census")
        for rank, (_, ordinal, slots, population, logit) in enumerate(rows):
            if (ordinal != rank or expected[rank]["bucket"] != rank or expected[rank]["slots"] != slots
                    or population != live[level] or not math.isfinite(logit)):
                raise ValueError("native populations or bucket identity differ from the census")
        # Match the numeric softmax boundary as well as the tie rule.
        maximum = max(row[4] for row in rows)
        weights = [math.exp(row[4] - maximum) for row in rows]
        denominator = 0.0
        for weight in weights:
            denominator += weight
        ordering = sorted(range(len(rows)), key=lambda i: (-weights[i] / denominator, i))
        bought = 0
        for i in ordering:
            slots = rows[i][2]
            if bought >= quota:
                break
            if slots:
                selected.append([level, i, slots])
                scored += expected[i]["live"]
                bought += slots
    if seen != sorted(levels):
        raise ValueError("native routing levels differ from the census")
    return selected, scored


def compare_native(db, sql, params, budget, census):
    """Require identical bucket work without using the native selector in the control."""
    import json

    messages = {}
    prefixes = ("Temporal DLI proportional inputs: ", "Temporal DLI buckets: generation=")

    def capture(diag):
        message = diag.message_primary or ""
        for prefix in prefixes:
            if message.startswith(prefix):
                if prefix in messages:
                    raise ValueError("duplicate routing evidence")
                messages[prefix] = message[len(prefix):]

    db.add_notice_handler(capture)
    try:
        db.execute("SET LOCAL dli.temporal_trace_buckets=on")
        result, (slots, scored, _) = traced(db, sql, params)
        db.execute("SET LOCAL dli.temporal_trace_buckets=off")
    finally:
        db.remove_notice_handler(capture)
    if set(messages) != set(prefixes):
        raise ValueError("missing routing evidence from the native index")
    generation, selection = messages[prefixes[1]].split(" ", maxsplit=1)
    if int(generation) != census["generation"]:
        raise ValueError("routing evidence and census disagree on generation")
    inputs = json.loads(messages[prefixes[0]])
    expected, expected_scored = proportional_control(budget, inputs, census)
    if (json.loads(selection) != expected or scored != expected_scored
            or slots != sum(row[2] for row in expected)):
        raise ValueError("native and offline proportional work disagree")
    return result, {"scored": scored, "slots": slots, "buckets": expected}, inputs
