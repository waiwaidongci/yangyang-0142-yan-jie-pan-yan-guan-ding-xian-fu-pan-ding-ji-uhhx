"""Physical route inventory and its immutable hold layouts."""

from fastapi import HTTPException


def version(conn, version_id):
    record = conn.execute(
        "SELECT v.*, r.name, r.zone_code FROM route_versions v "
        "JOIN climbing_routes r ON r.code = v.route_code WHERE v.id = %s", (version_id,),
    ).fetchone()
    if record is None:
        raise HTTPException(404, "线路版本不存在")
    return record


def versions(conn, zone_code):
    return conn.execute(
        "SELECT v.*, r.name, r.zone_code FROM route_versions v "
        "JOIN climbing_routes r ON r.code = v.route_code WHERE r.zone_code = %s "
        "ORDER BY r.code, v.revision DESC", (zone_code,),
    ).fetchall()


def register_route(conn, code, zone_code, name):
    conn.execute(
        "INSERT INTO climbing_routes (code, zone_code, name) VALUES (%s, %s, %s)",
        (code, zone_code, name),
    )


def new_version(conn, route_code, revision, layout, actor):
    return conn.execute(
        "INSERT INTO route_versions (route_code, revision, hold_layout, updated_by) "
        "VALUES (%s, %s, %s, %s) RETURNING *", (route_code, revision, layout, actor),
    ).fetchone()


def require_trial(record):
    if record["status"] != "trial":
        raise HTTPException(409, "只有当前试攀版本可以执行此操作")
