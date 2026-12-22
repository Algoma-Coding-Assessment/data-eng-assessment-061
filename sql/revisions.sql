-- Every quarter present in both of the two newest releases, whether or not it changed.
-- Quarters that are new in the latest release have nothing to revise and are not listed.
CREATE OR REPLACE VIEW hpi_revisions AS
WITH newest AS (
    SELECT release_date, row_number() OVER (ORDER BY release_date DESC) AS age
    FROM releases
)
SELECT n.state_abbr,
       n.year,
       n.quarter,
       o.index_sa AS old_index_sa,
       n.index_sa AS new_index_sa,
       (n.index_sa / o.index_sa - 1) * 100 AS revision_pct,
       o.release_date AS old_release_date,
       n.release_date AS new_release_date
FROM newest AS latest
JOIN newest AS previous ON latest.age = 1 AND previous.age = 2
JOIN hpi AS n ON n.release_date = latest.release_date
JOIN hpi AS o ON o.release_date = previous.release_date
             AND (o.state_abbr, o.year, o.quarter) = (n.state_abbr, n.year, n.quarter);
