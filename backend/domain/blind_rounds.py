"""Blind repeat-climb session lifecycle."""

from fastapi import HTTPException

from domain import directory, route_inventory


def find_round(conn, round_id):
    row = conn.execute("SELECT * FROM repeat_rounds WHERE id = %s", (round_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "复攀场次不存在")
    return row


def list_rounds(conn, version_id):
    route_inventory.version(conn, version_id)
    return conn.execute(
        "SELECT r.*, (SELECT count(*) FROM route_comparisons c WHERE r.id = c.round_id) AS comparison_count "
        "FROM repeat_rounds r WHERE r.target_version = %s ORDER BY r.id", (version_id,),
    ).fetchall()


def open_round(conn, version_id, code, actor):
    target = route_inventory.version(conn, version_id)
    policy = directory.zone(conn, target["zone_code"], lock=True)
    route_inventory.require_trial(route_inventory.version(conn, version_id))
    if version_id == policy["anchor_version"]:
        raise HTTPException(409, "基准线路只用于盲测对照")
    return conn.execute(
        "INSERT INTO repeat_rounds (session_code, target_version, opened_by) "
        "VALUES (%s, %s, %s) RETURNING *", (code, version_id, actor),
    ).fetchone()


def open_for_edit(conn, round_id):
    record = find_round(conn, round_id)
    target = route_inventory.version(conn, record["target_version"])
    directory.zone(conn, target["zone_code"], lock=True)
    record = find_round(conn, round_id)
    target = route_inventory.version(conn, record["target_version"])
    if record["status"] != "open":
        raise HTTPException(409, "复攀场次已封存或作废")
    route_inventory.require_trial(target)
    return record, target


def close_round(conn, round_id):
    open_for_edit(conn, round_id)
    sample = conn.execute(
        "SELECT 1 FROM route_comparisons WHERE round_id = %s LIMIT 1", (round_id,)
    ).fetchone()
    if sample is None:
        raise HTTPException(409, "空场次不能封存")
    return conn.execute(
        "UPDATE repeat_rounds SET status = 'closed', closed_at = now() WHERE id = %s RETURNING *", (round_id,)
    ).fetchone()
