"""Canonicalize closed, current comparisons and fingerprint the usable evidence."""

from dataclasses import dataclass
from hashlib import sha256
import json

from domain.calibration_graph import component

MODEL_VERSION = "bt-l2-0.25-v1"


@dataclass(frozen=True)
class Evidence:
    edges: tuple[tuple[int, int, str, int], ...]
    independent_testers: int
    state: str
    digest: str


def select(conn, target_id, policy):
    rows = conn.execute(
        "SELECT rr.target_version, c.reference_version, c.tester_code, c.verdict "
        "FROM route_comparisons c JOIN repeat_rounds rr ON rr.id = c.round_id "
        "JOIN route_versions target ON target.id = rr.target_version "
        "JOIN route_versions ref ON ref.id = c.reference_version "
        "JOIN climbing_routes r ON r.code = target.route_code "
        "WHERE r.zone_code = %s AND rr.status = 'closed' "
        "AND target.status <> 'retired' AND ref.status <> 'retired' "
        "ORDER BY rr.closed_at, c.id", (policy["code"],),
    ).fetchall()
    first_observations = {}
    for row in rows:
        target = row["target_version"]
        ref = row["reference_version"]
        harder = target if row["verdict"] == "harder" else ref
        left, right = sorted((target, ref))
        first_observations.setdefault((left, right, row["tester_code"]), int(harder == left))
    edges = tuple((*key, value) for key, value in sorted(first_observations.items()))
    visited = component(edges, target_id)
    edges = tuple(edge for edge in edges if edge[0] in visited)
    independent = len({tester for a, b, tester, _ in edges if target_id in (a, b)})
    anchor = policy["anchor_version"]
    if anchor is None:
        state = "no_anchor"
    elif anchor not in visited:
        state = "disconnected"
    elif independent < policy["minimum_testers"]:
        state = "too_few_testers"
    else:
        state = "eligible"
    canonical = [MODEL_VERSION, target_id, anchor, policy["anchor_grade"], policy["minimum_testers"], edges]
    return Evidence(edges, independent, state, sha256(json.dumps(canonical).encode()).hexdigest())
