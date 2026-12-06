"""Collect eligible comparisons without exposing grades to the intake API."""

from fastapi import HTTPException

from domain import blind_rounds, directory, route_inventory


def record(conn, round_id, reference_id, tester, verdict):
    _, target = blind_rounds.open_for_edit(conn, round_id)
    reference = route_inventory.version(conn, reference_id)
    if reference["zone_code"] != target["zone_code"] or reference["id"] == target["id"]:
        raise HTTPException(409, "只能使用同墙区另一条当前线路作对照")
    if reference["status"] == "retired":
        raise HTTPException(409, "对照线路已经改点")
    directory.require_tester(conn, tester)
    result = conn.execute(
        "INSERT INTO route_comparisons (round_id, reference_version, tester_code, verdict) "
        "VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING *",
        (round_id, reference_id, tester, verdict),
    ).fetchone()
    if result is None:
        raise HTTPException(409, "同一位复攀者已在本场比较过这两条线路")
    return result
