CREATE TABLE blind_testers (
    code text PRIMARY KEY,
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE repeat_rounds (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_code text UNIQUE NOT NULL,
    target_version bigint NOT NULL REFERENCES route_versions(id),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'void')),
    opened_by bigint REFERENCES app_users(id),
    opened_at timestamptz NOT NULL DEFAULT now(),
    closed_at timestamptz,
    CHECK ((status = 'open') = (closed_at IS NULL))
);

CREATE TABLE route_comparisons (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    round_id bigint NOT NULL REFERENCES repeat_rounds(id),
    reference_version bigint NOT NULL REFERENCES route_versions(id),
    tester_code text NOT NULL REFERENCES blind_testers(code),
    verdict text NOT NULL CHECK (verdict IN ('harder', 'easier')),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (round_id, reference_version, tester_code)
);
