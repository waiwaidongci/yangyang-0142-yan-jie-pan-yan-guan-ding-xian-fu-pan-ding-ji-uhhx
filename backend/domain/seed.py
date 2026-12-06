"""Immutable demo fixtures for the north wall and a second-zone rejection."""

WALLS = (("NORTH", "北檐主墙", 3), ("SOUTH", "南侧热身墙", 3))
ROUTES = (
    ("ANCHOR-N", "NORTH", "灰脊基准", "灰色-17 脚点-04"),
    ("BRIDGE", "NORTH", "暮桥", "黑色-71 脚点-31"),
    ("AURORA", "NORTH", "晨隙", "紫色-16 脚点-24"),
    ("ISLAND-A", "NORTH", "断岛甲", "白色-33 脚点-21"),
    ("ISLAND-B", "NORTH", "断岛乙", "黄色-12 脚点-11"),
    ("SOLO", "NORTH", "独梢", "红色-41 脚点-03"),
    ("ANCHOR-S", "SOUTH", "矮桥基准", "蓝色-09 脚点-18"),
)
TESTERS = ("CL-01", "CL-02", "CL-03", "CL-04")
SESSIONS = (
    ("R-BRIDGE-1", "BRIDGE", True, "ANCHOR-N",
     (("CL-01", "harder"), ("CL-02", "harder"), ("CL-03", "harder"), ("CL-04", "easier"))),
    ("R-AURORA-1", "AURORA", False, "BRIDGE", (("CL-01", "harder"), ("CL-02", "harder"))),
    ("R-ISLAND-1", "ISLAND-A", True, "ISLAND-B",
     (("CL-01", "harder"), ("CL-02", "harder"), ("CL-03", "easier"))),
    ("R-SOLO-1", "SOLO", True, "ANCHOR-N", (("CL-01", "harder"),)),
    ("R-SOLO-2", "SOLO", True, "ANCHOR-N", (("CL-01", "easier"),)),
)


def seed(conn):
    for code, name, minimum in WALLS:
        conn.execute(
            "INSERT INTO wall_zones (code, name, minimum_testers) VALUES (%s, %s, %s) "
            "ON CONFLICT (code) DO NOTHING", (code, name, minimum),
        )
    ids = {}
    for code, wall, name, layout in ROUTES:
        conn.execute(
            "INSERT INTO climbing_routes (code, zone_code, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (code) DO NOTHING", (code, wall, name),
        )
        conn.execute(
            "INSERT INTO route_versions (route_code, revision, hold_layout) VALUES (%s, 1, %s) "
            "ON CONFLICT (route_code, revision) DO NOTHING", (code, layout),
        )
        ids[code] = conn.execute(
            "SELECT id FROM route_versions WHERE route_code = %s AND revision = 1", (code,)
        ).fetchone()["id"]
    for wall, anchor, grade in (("NORTH", "ANCHOR-N", 2), ("SOUTH", "ANCHOR-S", 1)):
        conn.execute(
            "UPDATE wall_zones SET anchor_version = %s, anchor_grade = %s "
            "WHERE code = %s AND anchor_version IS NULL", (ids[anchor], grade, wall),
        )
    for tester in TESTERS:
        conn.execute("INSERT INTO blind_testers (code) VALUES (%s) ON CONFLICT DO NOTHING", (tester,))
    for session, target, closed, reference, observations in SESSIONS:
        record = conn.execute(
            "INSERT INTO repeat_rounds (session_code, target_version) VALUES (%s, %s) "
            "ON CONFLICT (session_code) DO NOTHING RETURNING id", (session, ids[target]),
        ).fetchone()
        if record is None:
            continue
        round_id = record["id"]
        for tester, verdict in observations:
            conn.execute(
                "INSERT INTO route_comparisons (round_id, reference_version, tester_code, verdict) "
                "VALUES (%s, %s, %s, %s)", (round_id, ids[reference], tester, verdict),
            )
        if closed:
            conn.execute(
                "UPDATE repeat_rounds SET status = 'closed', closed_at = now() WHERE id = %s", (round_id,),
            )
