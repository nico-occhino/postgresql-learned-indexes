# Task 4.3 vector and payload COPY fixture

4 December 2026. The research loader writes one-based point IDs, native halfvec data and both integer payloads through PostgreSQL binary COPY. It indexes source arrays by ID minus one, retains Float16 values, checks dimensions, finite nonzero vectors, unique valid IDs and payload ranges, and leaves commit control to the caller. The caller must separately pin the source hashes, validate membership and run the matching DLI maintenance policy; the loader does not establish those gates.

Three binary-format unit tests passed, including explicit endianness and ID-to-payload mapping, invalid inputs and empty COPY framing. A fresh disposable PostgreSQL 18 instance using the combined research library round-tripped vectors and both payloads; a zero-vector error caused the surrounding transaction to roll back, leaving the previous rows intact. The test-owned server was stopped. No real corpus rows or PBS jobs were used in this fixture.

Run unit tests with the research Python environment: python -m unittest -v tests.test_task43_copy. The integration test tests.test_task43_copy_integration requires TASK43_TEST_DSN pointing to a fresh disposable database and creates a vector extension and table.
