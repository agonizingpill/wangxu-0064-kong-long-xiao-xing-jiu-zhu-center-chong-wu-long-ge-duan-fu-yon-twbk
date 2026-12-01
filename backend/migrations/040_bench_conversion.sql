CREATE TABLE bench_pair_readings (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pair_ref text NOT NULL UNIQUE,
    rail_family text NOT NULL CHECK(rail_family IN ('hook','slide')),
    divider_ref text NOT NULL,
    sanitation_batch text NOT NULL,
    original_mm numeric(7,3) NOT NULL CHECK(original_mm>0),
    replacement_mm numeric(7,3) NOT NULL CHECK(replacement_mm>0),
    recorded_by text NOT NULL REFERENCES users(username)
);
CREATE INDEX pair_readings_family ON bench_pair_readings(rail_family,sanitation_batch);

CREATE TABLE bench_conversions (
    rail_family text PRIMARY KEY CHECK(rail_family IN ('hook','slide')),
    version integer NOT NULL CHECK(version>0),
    status text NOT NULL CHECK(status IN ('enabled','disabled')),
    slope double precision NOT NULL,
    intercept double precision NOT NULL,
    pair_count integer NOT NULL,
    range_min numeric(7,3) NOT NULL,
    range_max numeric(7,3) NOT NULL,
    validation jsonb NOT NULL,
    fitted_by text NOT NULL REFERENCES users(username),
    fitted_at timestamptz NOT NULL DEFAULT now(),
    toggled_by text REFERENCES users(username),
    toggled_at timestamptz
);

CREATE TABLE conversion_rejudgments (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    candidate text NOT NULL REFERENCES divider_candidates(code),
    measurement bigint NOT NULL REFERENCES load_measurements(id),
    rail_family text NOT NULL CHECK(rail_family IN ('hook','slide')),
    conversion_version integer NOT NULL,
    job bigint NOT NULL REFERENCES jobs(id),
    raw_mm numeric(7,3) NOT NULL,
    converted_mm numeric(7,3),
    outcome text NOT NULL CHECK(outcome IN ('within_reference','hold','withheld')),
    report jsonb,
    judged_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(measurement,conversion_version)
);
CREATE INDEX rejudgments_candidate ON conversion_rejudgments(candidate,id DESC);

ALTER TABLE divider_reuse_tags ADD COLUMN rejudgment bigint REFERENCES conversion_rejudgments(id);
