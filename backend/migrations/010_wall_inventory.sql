CREATE TABLE wall_zones (
    code text PRIMARY KEY,
    name text NOT NULL,
    minimum_testers integer NOT NULL CHECK (minimum_testers BETWEEN 3 AND 12),
    anchor_grade integer CHECK (anchor_grade BETWEEN 0 AND 12),
    anchor_version bigint,
    CHECK ((anchor_version IS NULL) = (anchor_grade IS NULL))
);

CREATE TABLE climbing_routes (
    code text PRIMARY KEY,
    zone_code text NOT NULL REFERENCES wall_zones(code),
    name text NOT NULL
);

CREATE TABLE route_versions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    route_code text NOT NULL REFERENCES climbing_routes(code),
    revision integer NOT NULL CHECK (revision > 0),
    hold_layout text NOT NULL CHECK (length(trim(hold_layout)) > 0),
    status text NOT NULL DEFAULT 'trial' CHECK (status IN ('trial', 'published', 'retired')),
    updated_by bigint REFERENCES app_users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (route_code, revision)
);

CREATE UNIQUE INDEX one_current_route_version
    ON route_versions (route_code) WHERE status <> 'retired';

ALTER TABLE wall_zones
    ADD FOREIGN KEY (anchor_version) REFERENCES route_versions(id);
