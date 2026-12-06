"""Wall-zone policy and independent tester roster."""

from fastapi import HTTPException


def zone(conn, code, lock=False):
    statement = "SELECT * FROM wall_zones WHERE code = %s"
    found = conn.execute(statement + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if found is None:
        raise HTTPException(404, "墙区不存在")
    return found


def zones(conn):
    return conn.execute("SELECT * FROM wall_zones ORDER BY code").fetchall()


def add_zone(conn, code, name, minimum_testers):
    return conn.execute(
        "INSERT INTO wall_zones (code, name, minimum_testers) VALUES (%s, %s, %s) RETURNING *",
        (code, name, minimum_testers),
    ).fetchone()


def anchor(conn, zone_code, version_id, grade):
    return conn.execute(
        "UPDATE wall_zones SET anchor_version = %s, anchor_grade = %s WHERE code = %s RETURNING *",
        (version_id, grade, zone_code),
    ).fetchone()


def require_tester(conn, code):
    exists = conn.execute("SELECT active FROM blind_testers WHERE code = %s", (code,)).fetchone()
    if exists is None or not exists["active"]:
        raise HTTPException(422, "复攀者未登记或已经停用")


def register_tester(conn, code):
    return conn.execute(
        "INSERT INTO blind_testers (code) VALUES (%s) RETURNING code, active", (code,)
    ).fetchone()


def testers(conn):
    return conn.execute("SELECT code, active FROM blind_testers ORDER BY code").fetchall()
