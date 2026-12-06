"""Register routes, issue anchors, and retire obsolete configurations."""

from fastapi import HTTPException

from domain import directory, plaque_registry, route_inventory


def create(conn, zone_code, route_code, name, layout, actor):
    directory.zone(conn, zone_code, lock=True)
    route_inventory.register_route(conn, route_code, zone_code, name)
    return route_inventory.new_version(conn, route_code, 1, layout, actor)


def revise(conn, version_id, layout, actor):
    previous = route_inventory.version(conn, version_id)
    policy = directory.zone(conn, previous["zone_code"], lock=True)
    previous = route_inventory.version(conn, version_id)
    if previous["status"] == "retired":
        raise HTTPException(409, "线路已有更新版本")
    if previous["id"] == policy["anchor_version"]:
        raise HTTPException(409, "现行基准线路不能改点")
    if layout == previous["hold_layout"]:
        raise HTTPException(409, "岩点布局未改变")
    conn.execute("UPDATE route_versions SET status = 'retired' WHERE id = %s", (version_id,))
    conn.execute(
        "UPDATE repeat_rounds SET status = 'void', closed_at = now(), voided_at = now() "
        "WHERE target_version = %s AND status = 'open'", (version_id,),
    )
    conn.execute(
        "UPDATE grade_plaques SET withdrawn_at = now(), withdraw_reason = '线路改点' "
        "WHERE version_id = %s AND withdrawn_at IS NULL",
        (version_id,),
    )
    created = route_inventory.new_version(conn, previous["route_code"], previous["revision"] + 1, layout, actor)
    plaque_registry.revalidate_zone(conn, policy["code"], "线路改点")
    return created


def set_anchor(conn, zone_code, version_id, grade):
    policy = directory.zone(conn, zone_code, lock=True)
    record = route_inventory.version(conn, version_id)
    if record["zone_code"] != zone_code:
        raise HTTPException(409, "基准线路必须属于本墙区")
    if policy["anchor_version"] is not None:
        raise HTTPException(409, "墙区已有生效基准")
    route_inventory.require_trial(record)
    registered = conn.execute(
        "SELECT 1 FROM repeat_rounds WHERE target_version = %s LIMIT 1", (version_id,)
    ).fetchone()
    if registered is not None:
        raise HTTPException(409, "应使用尚未采集试攀记录的线路建立基准")
    return directory.anchor(conn, zone_code, version_id, grade)
