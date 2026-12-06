"""Reviewer publication, evidence revalidation and front-desk lookup."""

from fastapi import HTTPException

from domain import consensus, directory, evidence_selection, grade_assessment

REASONS = {
    "no_anchor": "墙区暂无基准",
    "disconnected": "对照图未连接到墙区基准",
    "too_few_testers": "独立复攀者数量不足",
}

QUALIFIED_CONSENSUS = ("unanimous", "adjacent")


def withdraw(conn, plaques, reason):
    """Pull every listed plaque off the front desk and free its version."""
    for plaque in plaques:
        conn.execute(
            "UPDATE grade_plaques SET withdrawn_at = now(), withdraw_reason = %s "
            "WHERE id = %s AND withdrawn_at IS NULL",
            (reason, plaque["id"]),
        )
        conn.execute(
            "UPDATE route_versions SET status = 'trial' "
            "WHERE id = %s AND status = 'published'",
            (plaque["version_id"],),
        )


def revalidate_zone(conn, zone_code, reason):
    """Withdraw plaques whose frozen evidence no longer matches the zone.

    This follows evidence back to every line that borrowed a changed session
    to reach the anchor, not only the route the session targeted.  A version
    with the same evidence digest keeps its plaque; a stale one must be
    re-assessed and re-issued before it can return to the front desk.
    """
    policy = directory.zone(conn, zone_code)
    rows = evidence_selection.zone_rows(conn, policy)
    active = conn.execute(
        "SELECT p.id, p.version_id, a.evidence_digest, r.code AS route_code "
        "FROM grade_plaques p JOIN grade_assessments a ON a.id = p.assessment_id "
        "JOIN route_versions v ON v.id = p.version_id "
        "JOIN climbing_routes r ON r.code = v.route_code "
        "WHERE r.zone_code = %s AND p.withdrawn_at IS NULL",
        (zone_code,),
    ).fetchall()
    stale = []
    for plaque in active:
        version = conn.execute(
            "SELECT status FROM route_versions WHERE id = %s", (plaque["version_id"],)
        ).fetchone()
        if version is None or version["status"] == "retired":
            stale.append(plaque)
            continue
        current = evidence_selection.build(plaque["version_id"], policy, rows)
        if current.digest != plaque["evidence_digest"]:
            stale.append(plaque)
    if stale:
        withdraw(conn, stale, reason)
    return stale


def issue(conn, version_id, assessment_id, reviewer, rationale):
    policy = grade_assessment.lock_trial(conn, version_id)
    assessment = grade_assessment.find(conn, assessment_id)
    if assessment["version_id"] != version_id:
        raise HTTPException(409, "评估属于其他线路版本")
    if assessment["evidence_state"] != "eligible":
        raise HTTPException(409, REASONS[assessment["evidence_state"]])
    if assessment["consensus_state"] not in QUALIFIED_CONSENSUS:
        raise HTTPException(
            409, assessment["selection_reason"] or "留一复算未能稳定给出档位，暂不能挂牌"
        )
    rows = evidence_selection.zone_rows(conn, policy)
    current = evidence_selection.build(version_id, policy, rows)
    if current.digest != assessment["evidence_digest"]:
        raise HTTPException(409, "封存证据发生变化，请重新评估")
    recheck = consensus.evaluate(version_id, policy, rows=rows)
    if recheck.state not in QUALIFIED_CONSENSUS or recheck.grade != assessment["proposed_grade"]:
        raise HTTPException(409, "留一复算结论已变化，请重新评估")
    open_round = conn.execute(
        "SELECT 1 FROM repeat_rounds WHERE target_version = %s AND status = 'open' LIMIT 1", (version_id,),
    ).fetchone()
    if open_round is not None:
        raise HTTPException(409, "请先封存待处理的复攀场次")
    plaque = conn.execute(
        "INSERT INTO grade_plaques (version_id, assessment_id, reviewer_id, rationale) "
        "VALUES (%s, %s, %s, %s) RETURNING *", (version_id, assessment_id, reviewer, rationale),
    ).fetchone()
    conn.execute("UPDATE route_versions SET status = 'published' WHERE id = %s", (version_id,))
    return {
        **plaque,
        "grade": f"V{assessment['proposed_grade']}",
        "status": "published",
        "consensus_state": assessment["consensus_state"],
        "selection_reason": assessment["selection_reason"],
    }


def active_board(conn, zone_code, max_grade=None):
    return conn.execute(
        "SELECT r.zone_code, r.code AS route_code, r.name, v.revision, "
        "'V' || a.proposed_grade AS grade, a.proposed_grade AS grade_value, "
        "a.consensus_state, a.selection_reason, p.issued_at "
        "FROM grade_plaques p JOIN grade_assessments a ON a.id = p.assessment_id "
        "JOIN route_versions v ON v.id = p.version_id JOIN climbing_routes r ON r.code = v.route_code "
        "WHERE v.status = 'published' AND p.withdrawn_at IS NULL "
        "AND (%(zone)s::text IS NULL OR r.zone_code = %(zone)s) "
        "AND (%(max_grade)s::int IS NULL OR a.proposed_grade <= %(max_grade)s) "
        "ORDER BY r.zone_code, r.code",
        {"zone": zone_code, "max_grade": max_grade},
    ).fetchall()
