-- One snapshot per FHFA release, keyed by the date it was retrieved. Safe to run repeatedly.

CREATE TABLE IF NOT EXISTS releases (
    release_date date PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS hpi (
    release_date date NOT NULL REFERENCES releases ON DELETE CASCADE,
    state_abbr   text NOT NULL,
    year         integer NOT NULL,
    quarter      integer NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    index_sa     double precision NOT NULL,
    PRIMARY KEY (release_date, state_abbr, year, quarter)
);

CREATE TABLE IF NOT EXISTS state_year (
    release_date           date NOT NULL REFERENCES releases ON DELETE CASCADE,
    state_abbr             text NOT NULL,
    state_fips             text NOT NULL,
    state_name             text NOT NULL,
    year                   integer NOT NULL,
    hpi_annual_avg         double precision,
    hpi_yoy_pct            double precision,
    units_total            integer NOT NULL,
    units_single_family    integer NOT NULL,
    units_multi_family     integer NOT NULL,
    permit_value_thousands bigint NOT NULL,
    permits_status         text NOT NULL CHECK (permits_status IN ('reported', 'estimated')),
    population             bigint,
    units_per_1k_pop       double precision,
    PRIMARY KEY (release_date, state_abbr, year),
    CHECK (units_total = units_single_family + units_multi_family)
);

-- "As of d" means the newest release dated on or before d. Before the first release: no rows.
CREATE OR REPLACE FUNCTION hpi_as_of(d date)
RETURNS TABLE (state_abbr text, year integer, quarter integer, index_sa double precision)
LANGUAGE sql STABLE AS $$
    SELECT h.state_abbr, h.year, h.quarter, h.index_sa
    FROM hpi AS h
    WHERE h.release_date = (SELECT max(r.release_date) FROM releases AS r WHERE r.release_date <= d)
    ORDER BY h.state_abbr, h.year, h.quarter
$$;

CREATE OR REPLACE FUNCTION state_year_as_of(d date)
RETURNS TABLE (
    state_abbr text, state_fips text, state_name text, year integer,
    hpi_annual_avg double precision, hpi_yoy_pct double precision,
    units_total integer, units_single_family integer, units_multi_family integer,
    permit_value_thousands bigint, permits_status text,
    population bigint, units_per_1k_pop double precision
)
LANGUAGE sql STABLE AS $$
    SELECT s.state_abbr, s.state_fips, s.state_name, s.year,
           s.hpi_annual_avg, s.hpi_yoy_pct,
           s.units_total, s.units_single_family, s.units_multi_family,
           s.permit_value_thousands, s.permits_status,
           s.population, s.units_per_1k_pop
    FROM state_year AS s
    WHERE s.release_date = (SELECT max(r.release_date) FROM releases AS r WHERE r.release_date <= d)
    ORDER BY s.state_abbr, s.year
$$;
