CREATE TABLE grade_assessments (
    id uuid PRIMARY KEY,
    version_id bigint NOT NULL REFERENCES route_versions(id),
    evidence_digest text NOT NULL CHECK (length(evidence_digest) = 64),
    independent_testers integer NOT NULL CHECK (independent_testers >= 0),
    evidence_pairs integer NOT NULL CHECK (evidence_pairs >= 0),
    evidence_state text NOT NULL CHECK (evidence_state IN ('eligible', 'no_anchor', 'disconnected', 'too_few_testers')),
    difficulty double precision,
    proposed_grade integer CHECK (proposed_grade BETWEEN 0 AND 12),
    win_probability double precision CHECK (win_probability BETWEEN 0 AND 1),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, version_id),
    CHECK ((evidence_state = 'eligible') = (proposed_grade IS NOT NULL)),
    CHECK ((difficulty IS NULL) = (proposed_grade IS NULL)),
    CHECK ((win_probability IS NULL) = (proposed_grade IS NULL))
);

CREATE TABLE grade_plaques (
    version_id bigint PRIMARY KEY REFERENCES route_versions(id),
    assessment_id uuid UNIQUE NOT NULL,
    reviewer_id bigint NOT NULL REFERENCES app_users(id),
    rationale text NOT NULL CHECK (length(trim(rationale)) >= 5),
    issued_at timestamptz NOT NULL DEFAULT now(),
    withdrawn_at timestamptz,
    FOREIGN KEY (assessment_id, version_id) REFERENCES grade_assessments(id, version_id)
);
