-- 300 rack positions x three light-spot cards scale: the original demo
-- rack capacity of at most eight positions is too small for the
-- triplicate retest run. Keep a sane upper bound while allowing a
-- full workshop rack (the API validates against the same bound).
ALTER TABLE rinse_benches
    DROP CONSTRAINT IF EXISTS rinse_benches_rack_capacity_check;
ALTER TABLE rinse_benches
    ADD CONSTRAINT rinse_benches_rack_capacity_check
    CHECK (rack_capacity BETWEEN 1 AND 100000);

-- The dossier aggregates every card of a position; the foreign-key
-- column on rinse_specimens has no index by default.
CREATE INDEX IF NOT EXISTS rinse_specimens_speckle_id_idx
    ON rinse_specimens (speckle, id);
