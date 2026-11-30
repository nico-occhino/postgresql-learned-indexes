CREATE EXTENSION vector;
CREATE EXTENSION cli VERSION '0.1';
-- Represents the existing selector row of an already dropped index.
INSERT INTO cli_research.generations VALUES (4294967294, 0, 0, 4294967294, 1, 1);
ALTER EXTENSION cli UPDATE TO '0.2';

DO $$
BEGIN
    IF (SELECT extversion FROM pg_extension WHERE extname = 'cli') <> '0.2'
        OR EXISTS (SELECT FROM cli_research.generations)
        OR NOT EXISTS (SELECT FROM pg_event_trigger
                       WHERE evtname = 'cli_cleanup_dropped_selectors') THEN
        RAISE EXCEPTION 'CLI upgrade did not clean legacy selectors and install the event trigger';
    END IF;
END
$$;
