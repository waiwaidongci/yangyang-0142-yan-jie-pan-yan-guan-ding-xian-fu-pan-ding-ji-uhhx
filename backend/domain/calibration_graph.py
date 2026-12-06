"""Find the comparison graph reachable from a particular route."""

from collections import defaultdict, deque


def component(edges, origin):
    neighbors = defaultdict(set)
    for a, b, _, _ in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    seen = {origin}
    queue = deque([origin])
    while queue:
        for candidate in neighbors[queue.popleft()]:
            if candidate not in seen:
                seen.add(candidate)
                queue.append(candidate)
    return seen
