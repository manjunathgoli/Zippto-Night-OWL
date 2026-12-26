-- Raw-row checks for the two data-quality questions that run before cleaning.
-- Run from the project root after extracting the assignment files into data/raw/.

-- Q10: extra rows removed by deduplicating on order_id (raw rows minus unique IDs).
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true);

-- Q11: rows whose timestamp was supplied in UTC. The source convention is
-- legacy_pos + a trailing Z; app timestamps are naive IST.
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE source_system = 'legacy_pos' AND ends_with(created_at, 'Z')
    ) AS utc_rows,
    COUNT(*) FILTER (
        WHERE source_system = 'legacy_pos' AND NOT ends_with(created_at, 'Z')
    ) AS legacy_pos_without_utc_suffix,
    COUNT(*) FILTER (
        WHERE source_system <> 'legacy_pos' AND ends_with(created_at, 'Z')
    ) AS non_legacy_with_utc_suffix
FROM read_csv_auto('data/raw/orders.csv', all_varchar = true);
