"""Queue, calculate and retain leave-one-tester-out grade recommendations."""

from dataclasses import asdict
from uuid import uuid4

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from domain import consensus, directory, evidence_selection, route_inventory
from foundation.jobs import enqueue

ASSESSMENT_JOB = "assess-route-grade"


def lock_trial(conn, version_id):
    target = route_inventory.version(conn, version_id)
    policy = directory.zone(conn, target["zone_code"], lock=True)
    route_inventory.require_trial(route_inventory.version(conn, version_id))
    if policy["anchor_version"] == version_id:
        raise HTTPException(409, "基准线路不参加拟合发行")
    return policy


def request(conn, version_id):
    lock_trial(conn, version_id)
    return {"job_id": enqueue(conn, ASSESSMENT_JOB, {"version_id": version_id}), "version_id": version_id}


def calculate(conn, payload):
    target_id = payload["version_id"]
    policy = lock_trial(conn, target_id)
    rows = evidence_selection.zone_rows(conn, policy)
    evidence = evidence_selection.build(target_id, policy, rows)
    verdict = consensus.evaluate(target_id, policy, rows=rows)
    value = conn.execute(
        "INSERT INTO grade_assessments (id, version_id, evidence_digest, independent_testers, "
        "evidence_pairs, evidence_state, difficulty, proposed_grade, win_probability, "
        "consensus_state, selection_reason, replicate_results) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING *",
        (uuid4(), target_id, evidence.digest, evidence.independent_testers, len(evidence.edges),
         evidence.state, verdict.difficulty, verdict.grade, verdict.probability,
         verdict.state, verdict.reason, Jsonb([asdict(run) for run in verdict.replicates])),
    ).fetchone()
    value["id"] = str(value["id"])
    value["created_at"] = value["created_at"].isoformat()
    return value


def find(conn, assessment_id):
    row = conn.execute("SELECT * FROM grade_assessments WHERE id = %s", (assessment_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "定级评估不存在")
    return row
