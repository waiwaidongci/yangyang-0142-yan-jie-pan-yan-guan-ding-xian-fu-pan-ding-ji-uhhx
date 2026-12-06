"""Withdrawal propagation for voided sessions and hold changes."""

from domain import plaque_registry, evidence_selection

A, B, C = 1, 2, 3
POLICY = {"code": "NORTH", "anchor_version": A, "anchor_grade": 2, "minimum_testers": 3}


def row(target, reference, tester, verdict):
    return {"target_version": target, "reference_version": reference,
            "tester_code": tester, "verdict": verdict}


class FakeConn:
    """Minimal connection stubbing just the queries revalidate_zone uses."""

    def __init__(self, plaques, rows):
        self.plaques = plaques
        self.rows = rows
        self.statements = []
        self.current_digest = {}

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if sql.strip().startswith("SELECT * FROM wall_zones"):
            return Result([POLICY])
        if "FROM grade_plaques p" in sql and "evidence_digest" in sql:
            return Result([p for p in self.plaques
                           if p["zone_code"] == params[0] and p["withdrawn_at"] is None])
        if "SELECT status FROM route_versions" in sql:
            return Result([{"status": "published"}])
        if sql.strip().startswith("UPDATE grade_plaques"):
            return Result([])
        if sql.strip().startswith("UPDATE route_versions"):
            return Result([])
        return Result([])


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


def test_plaque_loses_front_desk_when_its_digest_goes_stale(monkeypatch):
    live = [row(B, A, "CL1", "harder"), row(C, B, "CL1", "harder")]
    stale_digest = evidence_selection.build(C, POLICY, live).digest
    changed = live + [row(C, B, "CL2", "harder")]

    def fake_rows(conn, policy):
        return changed

    monkeypatch.setattr(evidence_selection, "zone_rows", fake_rows)

    conn = FakeConn(
        plaques=[{"id": 1, "version_id": C, "evidence_digest": stale_digest,
                  "route_code": "AURORA", "zone_code": "NORTH", "withdrawn_at": None}],
        rows=changed,
    )
    withdrawn = plaque_registry.revalidate_zone(conn, "NORTH", "晚到复攀场次作废")
    assert [p["version_id"] for p in withdrawn] == [C]
    assert any("withdrawn_at = now()" in sql for sql, _ in conn.statements)


def test_matching_digest_keeps_the_plaque(monkeypatch):
    rows = [row(B, A, "CL1", "harder"), row(C, B, "CL1", "harder")]
    monkeypatch.setattr(evidence_selection, "zone_rows", lambda conn, policy: rows)
    conn = FakeConn(
        plaques=[{"id": 1, "version_id": C, "evidence_digest": evidence_selection.build(C, POLICY, rows).digest,
                  "route_code": "AURORA", "zone_code": "NORTH", "withdrawn_at": None}],
        rows=rows,
    )
    assert plaque_registry.revalidate_zone(conn, "NORTH", "x") == []
