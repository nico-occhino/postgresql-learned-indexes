# Task 4.3 filtered result eligibility — local fixture

The shared-plan G1 helper now includes a separate fail-closed eligibility check. It verifies each returned ID is a unique positive one-based ID, exists in the independently supplied live set, is in range of the pinned payload and satisfies the integer payload threshold. It rejects invalid IDs and does not replace them or conceal underfill. The caller must still verify that the live set and payload match the frozen plan before invoking it; the function alone does not establish ANN recall or SQL plan selection.

Local verification: python3 -m unittest -v tests.test_task43_g1 tests.test_task43_filter_eligibility passed seven tests. They cover boundary ties, underfill, empty populations, one-based payload mapping, deletes, invalid IDs and predicate failures. This is a unit fixture; the check is not yet wired into the 100K rehearsal driver, and no benchmark data were collected.

The guarded verified_filtered_recall entry point checks result eligibility before calculating G1. The end-to-end rehearsal driver still must invoke it with independently verified inputs.
