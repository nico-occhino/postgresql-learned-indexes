"""Frozen R3 job windows shared by replay and archive validation."""

WINDOWS = {
    "shift": ((0, 4), (5, 9), (10, 14), (15, 19)),
    "insert_only": ((0, 5), (6, 10), (11, 14), (15, 17), (18, 19), (20, 20)),
    "constant_r": ((0, 6), (7, 13), (14, 20)),
}
ARMS = {
    "shift": ("e1", "e1r"),
    "insert_only": ("e1", "ivfflat", "hnsw", "hnsw_m4"),
    "constant_r": ("e1",),
}


def panel_pair(scenario, panel):
    allowed = ("mq", "ids", "ood") if scenario == "shift" else ("test",)
    if panel not in allowed:
        raise ValueError(f"invalid primary panel {scenario}/{panel}")
    return panel, (f"{panel}_val" if scenario == "shift" else "val")


def validate_scope(plan, arms, snapshots, window, panel):
    scenario = plan["scenario"]
    panels = panel_pair(scenario, panel)
    if (plan["rows"] != 1_000_000 or plan["seed"] != 20261121
            or tuple(arms) != ARMS[scenario] or tuple(window) not in WINDOWS[scenario]
            or snapshots != window[1] + 1
            or len(plan["batches"]) != WINDOWS[scenario][-1][-1] + 1):
        raise ValueError("primary window must match the frozen 1M design")
    for batch in plan["batches"]:
        if tuple(batch["sets"][name]["n"] for name in panels) != (1000, 32):
            raise ValueError("primary query cohort counts differ from the freeze")
    return panels
