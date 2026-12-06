"""Consensus assessment writes the replication evidence it computed."""

from domain import grade_assessment

A, B, C = 1, 2, 3
POLICY = {"code": "NORTH", "anchor_version": A, "anchor_grade": 2, "minimum_testers": 3}


def rows():
    out = []
    for tester in ("C1", "C2", "C3", "C4"):
        out.append({"target_version": B, "reference_version": A, "tester_code": tester, "verdict": "harder"})
        out.append({"target_version": C, "reference_version": B, "tester_code": tester, "verdict": "harder"})
    return out


class FakeConn:
    def __init__(self):
        self.insert = None

    def execute(self, sql, params=()):
        if sql.strip().startswith("INSERT INTO grade_assessments"):
            self.insert = (sql, params)
            return FakeResult([{
                "id": params[0], "created_at": __import__("datetime").datetime(2026, 1, 1),
                "consensus_state": params[9], "replicate_results": params[11],
            }])
        return FakeResult([])


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


def test_calculate_persists_the_replicates_and_selection(monkeypatch):
    monkeypatch.setattr(grade_assessment, "lock_trial", lambda conn, version_id: POLICY)
    from domain import evidence_selection

    monkeypatch.setattr(evidence_selection, "zone_rows", lambda conn, policy: rows())
    conn = FakeConn()
    value = grade_assessment.calculate(conn, {"version_id": C})

    assert value["consensus_state"] == "unanimous"
    sql, params = conn.insert
    assert "consensus_state" in sql and "replicate_results" in sql and "selection_reason" in sql
    assert params[6] is not None  # difficulty
    assert params[7] is not None  # proposed grade
    assert params[9] == "unanimous"
    replicas = params[11].obj if hasattr(params[11], "obj") else params[11]
    assert len(replicas) == 5  # baseline + four held-out testers
