"""Leave-one-tester-out consensus for evidence-qualified grade recommendations.

The plaque assessment recomputes the target route once for the full evidence
set and once for every repeat climber removed from the whole wall zone.  A
recomputation that cannot reach the anchor or has too few independent testers
cannot support a plaque, so any such run leaves the assessment blank until
more testing clears every re-run.  With every run valid, the run grades decide:

* every run agrees          -> display that grade (``unanimous``);
* two adjacent grades       -> choose one by occurrence count and mislabel
                               cost, with a written reason (``adjacent``);
* a wider spread            -> wait for more testing (``needs_retest``).

The full-evidence set is the gate: if it is not usable the recommendation is
``unavailable`` and the usual evidence-state reason applies.
"""

from dataclasses import asdict, dataclass

from domain import bradley_terry, evidence_selection, grading_scale

STATE_REASONS = {
    "no_anchor": "墙区暂无基准",
    "disconnected": "对照图未连接到墙区基准",
    "too_few_testers": "独立复攀者数量不足",
}

STATE_LABELS = {
    "too_few_testers": "独立人数不足",
    "disconnected": "未连上墙区基准",
    "no_anchor": "墙区暂无基准",
}


@dataclass(frozen=True)
class Replicate:
    """One recomputation, either the full evidence set or a held-out tester."""

    excluded_tester: str | None
    state: str
    independent_testers: int
    grade: int | None
    difficulty: float | None
    probability: float | None


@dataclass(frozen=True)
class Consensus:
    state: str
    grade: int | None
    difficulty: float | None
    probability: float | None
    reason: str
    replicates: tuple[Replicate, ...]

    def payload(self):
        return {
            "consensus_state": self.state,
            "selection_reason": self.reason,
            "replicate_results": [asdict(replicate) for replicate in self.replicates],
        }


def _recompute(target_id, policy, rows, excluded):
    blocked = frozenset() if excluded is None else frozenset((excluded,))
    evidence = evidence_selection.build(target_id, policy, rows, excluded=blocked)
    if evidence.state != "eligible":
        return Replicate(excluded, evidence.state, evidence.independent_testers, None, None, None)
    score, probability = bradley_terry.fit(evidence.edges, policy["anchor_version"], target_id)
    grade = grading_scale.proposed_grade(policy["anchor_grade"], score)
    return Replicate(excluded, evidence.state, evidence.independent_testers, grade, score, probability)


def _representative(replicates, grade):
    """The full-evidence run when it matches, else a held-out run with the grade."""
    if replicates[0].grade == grade:
        return replicates[0]
    for replicate in replicates:
        if replicate.grade == grade:
            return replicate
    return None


def _failure_summary(failures):
    details = "、".join(f"拿掉 {tester} 后{STATE_LABELS[state]}" for tester, state in failures)
    return details


def evaluate(target_id, policy, rows=None, conn=None):
    """Recompute the target under each held-out tester and reconcile grades.

    A run that has too few independent testers or loses the anchor to the
    baseline is a blank result: the plaque is not hung until more testing
    clears every re-run.  With every run valid, the grades decide the plaque.
    """
    if rows is None:
        rows = evidence_selection.zone_rows(conn, policy)
    baseline = _recompute(target_id, policy, rows, None)
    if baseline.state != "eligible":
        return Consensus("unavailable", None, None, None, STATE_REASONS[baseline.state], (baseline,))

    testers = evidence_selection.zone_testers(rows)
    replicates = (baseline,) + tuple(
        _recompute(target_id, policy, rows, tester) for tester in testers
    )
    runs = replicates[1:]
    failures = [(run.excluded_tester, run.state) for run in runs if run.state != "eligible"]
    if failures:
        reason = f"{_failure_summary(failures)}；留一复算不能全部达标，空牌待补测"
        return Consensus("blank", None, None, None, reason, replicates)

    votes = [run.grade for run in runs]
    counts = {grade: votes.count(grade) for grade in sorted(set(votes))}
    count_note = "、".join(f"V{grade}×{count}" for grade, count in counts.items())

    if len(counts) == 1:
        grade = next(iter(counts))
        chosen = _representative(replicates, grade)
        reason = f"留一复算 {count_note}，各次同档，挂该档"
        return Consensus("unanimous", grade, chosen.difficulty, chosen.probability, reason, replicates)

    tiers = sorted(counts)
    if len(tiers) > 2 or tiers[-1] - tiers[0] > 1:
        reason = f"留一复算档位为 {count_note}，档差超过相邻一档，等待补测后再评估"
        return Consensus("needs_retest", None, None, None, reason, replicates)

    low, high = tiers
    cost = {tier: sum(grading_scale.mislabel_penalty(tier, vote) for vote in votes) for tier in tiers}
    chosen_grade = min(tiers, key=lambda tier: (-counts[tier], cost[tier], tier))
    chosen = _representative(replicates, chosen_grade)
    reason = (
        f"留一复算档位为 {count_note}，只相邻一档；先按出现次数、次数相同再按误标代价"
        f"（低标×{grading_scale.UNDER_LABEL_PENALTY}、高标×{grading_scale.OVER_LABEL_PENALTY}）比较："
        f"V{low} 出现 {counts[low]} 次、代价 {cost[low]}，V{high} 出现 {counts[high]} 次、代价 {cost[high]}，"
        f"选 V{chosen_grade} 并挂该档"
    )
    return Consensus("adjacent", chosen_grade, chosen.difficulty, chosen.probability, reason, replicates)
