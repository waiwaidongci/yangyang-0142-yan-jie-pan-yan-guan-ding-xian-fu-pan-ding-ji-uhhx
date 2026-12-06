-- Leave-one-tester-out consensus can leave an assessment without a grade even
-- when the full evidence set is otherwise usable.  Keep the full-evidence
-- state in evidence_state and record the robustness outcome separately.
--
-- Migration 030 tied proposed_grade directly to evidence_state = 'eligible'.
-- A "blank" consensus is eligible yet has no grade, so replace that single
-- constraint with one keyed on consensus_state.  The difficulty / probability
-- constraints already key off proposed_grade and stay valid.
DO $$
DECLARE
    legacy_constraint text;
BEGIN
    SELECT conname INTO legacy_constraint
    FROM pg_constraint
    WHERE conrelid = 'grade_assessments'::regclass
      AND contype = 'c'
      AND pg_get_constraintdef(oid) LIKE '%evidence_state%'
      AND pg_get_constraintdef(oid) LIKE '%proposed_grade IS NOT NULL%';
    IF legacy_constraint IS NOT NULL THEN
        EXECUTE format('ALTER TABLE grade_assessments DROP CONSTRAINT %I', legacy_constraint);
    END IF;
END $$;

ALTER TABLE grade_assessments
    ADD COLUMN consensus_state text,
    ADD COLUMN replicate_results jsonb NOT NULL DEFAULT '[]'::jsonb,
    ADD COLUMN selection_reason text;

-- Legacy assessments predate the replication.  One that already produced a
-- grade is treated as a single-tier result; the rest stay unavailable.
UPDATE grade_assessments
SET consensus_state = CASE WHEN proposed_grade IS NOT NULL THEN 'unanimous' ELSE 'unavailable' END
WHERE consensus_state IS NULL;

ALTER TABLE grade_assessments ALTER COLUMN consensus_state SET NOT NULL;
ALTER TABLE grade_assessments
    ADD CONSTRAINT grade_assessments_consensus_state_check
    CHECK (consensus_state IN ('unanimous', 'adjacent', 'blank', 'needs_retest', 'unavailable')),
    ADD CONSTRAINT grade_assessments_consensus_grade_check
    CHECK ((consensus_state IN ('unanimous', 'adjacent')) = (proposed_grade IS NOT NULL));

-- Withdrawn plaques stay as an audit trail, so re-issuing after a fresh
-- qualified assessment adds a row instead of overwriting the old one.
CREATE SEQUENCE IF NOT EXISTS grade_plaques_id_seq;
ALTER TABLE grade_plaques DROP CONSTRAINT grade_plaques_pkey;
ALTER TABLE grade_plaques ALTER COLUMN version_id SET NOT NULL;
ALTER TABLE grade_plaques ADD COLUMN id bigint;
UPDATE grade_plaques SET id = nextval('grade_plaques_id_seq');
ALTER TABLE grade_plaques ALTER COLUMN id SET DEFAULT nextval('grade_plaques_id_seq');
ALTER TABLE grade_plaques ALTER COLUMN id SET NOT NULL;
ALTER TABLE grade_plaques ADD CONSTRAINT grade_plaques_id_pkey PRIMARY KEY (id);
ALTER SEQUENCE grade_plaques_id_seq OWNED BY grade_plaques.id;
ALTER TABLE grade_plaques ADD COLUMN withdraw_reason text;
CREATE UNIQUE INDEX one_active_plaque_per_version
    ON grade_plaques (version_id) WHERE withdrawn_at IS NULL;

-- Voided rounds keep their sealing timestamp and gain the invalidation time
-- so the late-arrival audit trail is preserved.
ALTER TABLE repeat_rounds ADD COLUMN voided_at timestamptz;
