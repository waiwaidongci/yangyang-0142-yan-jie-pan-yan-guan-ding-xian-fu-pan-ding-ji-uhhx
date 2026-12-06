"""Reviewer publication and front-desk lookup for current grade plaques."""

from fastapi import HTTPException

from domain import evidence_selection, grade_assessment

REASONS = {
    "no_anchor": "墙区暂无基准",
    "disconnected": "对照图未连接到墙区基准",
    "too_few_testers": "独立复攀者数量不足",
}


def issue(conn, version_id, assessment_id, reviewer, rationale):
    policy = grade_assessment.lock_trial(conn, version_id)
    assessment = grade_assessment.find(conn, assessment_id)
    if assessment["version_id"] != version_id:
        raise HTTPException(409, "评估属于其他线路版本")
    if assessment["evidence_state"] != "eligible":
        raise HTTPException(409, REASONS[assessment["evidence_state"]])
    current = evidence_selection.select(conn, version_id, policy)
    if current.digest != assessment["evidence_digest"]:
        raise HTTPException(409, "封存证据发生变化，请重新评估")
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
    return {**plaque, "grade": f"V{assessment['proposed_grade']}", "status": "published"}


def active_board(conn, zone_code):
    return conn.execute(
        "SELECT r.zone_code, r.code AS route_code, r.name, v.revision, "
        "'V' || a.proposed_grade AS grade, p.issued_at "
        "FROM grade_plaques p JOIN grade_assessments a ON a.id = p.assessment_id "
        "JOIN route_versions v ON v.id = p.version_id JOIN climbing_routes r ON r.code = v.route_code "
        "WHERE v.status = 'published' AND p.withdrawn_at IS NULL "
        "AND (%(zone)s::text IS NULL OR r.zone_code = %(zone)s) ORDER BY r.zone_code, r.code",
        {"zone": zone_code},
    ).fetchall()
