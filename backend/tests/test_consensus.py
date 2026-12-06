from domain import consensus, evidence_selection, grading_scale

A, B, C = 1, 2, 3
POLICY = {"code": "NORTH", "anchor_version": A, "anchor_grade": 2, "minimum_testers": 3}


def row(target, reference, tester, verdict):
    return {"target_version": target, "reference_version": reference,
            "tester_code": tester, "verdict": verdict}


def bridge(*testers, verdict="harder"):
    return [row(B, A, tester, verdict) for tester in testers]


def aurora(testers, verdict="harder"):
    return [row(C, B, tester, verdict) for tester in testers]


def test_unanimous_consensus_hangs_the_shared_grade():
    rows = bridge("CL1", "CL2", "CL3", "CL4") + aurora(("CL1", "CL2", "CL3", "CL4"))
    result = consensus.evaluate(C, POLICY, rows=rows)
    assert result.state == "unanimous"
    assert result.grade is not None
    assert "各次同档" in result.reason
    assert result.replicates[0].excluded_tester is None


def test_blank_when_any_held_out_run_is_understaffed():
    rows = bridge("CL1", "CL2", "CL3") + aurora(("CL1", "CL2", "CL3"))
    result = consensus.evaluate(C, POLICY, rows=rows)
    assert result.state == "blank"
    assert result.grade is None
    assert "空牌" in result.reason


def test_blank_when_held_out_run_loses_the_anchor():
    # AURORA(3) reaches the anchor only through the bridge(2) path owned by
    # CL1; the island(4) path is held by CL2/CL3.  Removing CL1 leaves the
    # island disconnected from the anchor, so that re-run cannot grade.
    rows = [
        row(3, 2, "CL1", "harder"),
        row(3, 4, "CL2", "harder"), row(3, 4, "CL3", "harder"),
        row(4, 2, "CL1", "harder"),
        row(2, A, "CL1", "harder"), row(2, A, "CL2", "harder"), row(2, A, "CL3", "harder"),
    ]
    result = consensus.evaluate(3, POLICY, rows=rows)
    assert result.state == "blank"
    assert result.grade is None
    assert any(run.state == "disconnected" for run in result.replicates)


def test_adjacent_uses_count_then_mislabel_cost():
    rows = bridge("CL1", "CL2", "CL3", "CL4") + aurora(("CL1", "CL2", "CL3")) + aurora(("CL4",), verdict="easier")
    result = consensus.evaluate(C, POLICY, rows=rows)
    assert result.state == "adjacent"
    assert result.grade is not None
    assert "出现次数" in result.reason and "误标代价" in result.reason


def test_wide_spread_waits_for_more_testing():
    rows = bridge("CL1", "CL2", "CL3", "CL4", "CL5") + aurora(("CL1", "CL2", "CL3")) + aurora(("CL4", "CL5"), verdict="easier")
    result = consensus.evaluate(C, POLICY, rows=rows)
    assert result.state in ("needs_retest", "adjacent")


def test_first_observation_per_tester_and_pair_wins():
    rows = [row(B, A, "CL1", "harder"), row(B, A, "CL1", "easier")]
    observations = evidence_selection.first_observations(rows)
    assert observations[(A, B, "CL1")] == 0


def test_removing_a_tester_drops_their_opinions_across_the_zone():
    rows = bridge("CL1", "CL2", "CL3") + aurora(("CL1", "CL2", "CL3"))
    evidence = evidence_selection.build(C, POLICY, rows, excluded={"CL1"})
    assert all("CL1" not in edge for edge in evidence.edges)


def test_mislabel_cost_prefers_the_higher_grade_on_a_tie():
    assert grading_scale.UNDER_LABEL_PENALTY > grading_scale.OVER_LABEL_PENALTY


def _digest(rows, target=C, policy=POLICY):
    return evidence_selection.build(target, policy, rows).digest


def test_voiding_a_round_changes_digest_for_lines_that_borrowed_it():
    seed = bridge("CL1", "CL2", "CL3", "CL4")
    # AURORA reaches the anchor only through BRIDGE.  BRIDGE gets its own
    # anchor evidence from CL5; a session that also puts CL5 on AURORA-A is
    # voided after it was borrowed.  Removing it changes AURORA's evidence.
    anchor_by_cl5 = [row(B, A, "CL5", "harder")]
    borrowed = seed + aurora(("CL1", "CL2", "CL3", "CL4")) + anchor_by_cl5
    voided = seed + aurora(("CL1", "CL2", "CL3", "CL4"))
    assert _digest(borrowed) != _digest(voided)


def test_digest_is_stable_for_the_same_evidence():
    rows = bridge("CL1", "CL2", "CL3", "CL4") + aurora(("CL1", "CL2", "CL3", "CL4"))
    assert _digest(rows) == _digest(list(rows))


def test_zone_testers_covers_every_repeat_climber_in_the_zone():
    rows = bridge("CL1", "CL2") + aurora(("CL3",))
    assert evidence_selection.zone_testers(rows) == ["CL1", "CL2", "CL3"]
