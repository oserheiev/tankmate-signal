"""Round the shared edges of the frontline and its territory fills."""

from collections import defaultdict
from math import hypot


def _vertex(point):
    return tuple(round(value, 9) for value in point)


def _team_contours(fills):
    edges = defaultdict(set)
    for region in fills:
        team, points = region[0], [_vertex(point) for point in region[1:]]
        for start, end in zip(points, points[1:] + points[:1]):
            if start == end:
                continue
            if (end, start) in edges[team]:
                edges[team].remove((end, start))
            else:
                edges[team].add((start, end))

    contours = []
    for team in sorted(edges):
        outgoing = dict(edges[team])
        if len(outgoing) != len(edges[team]) or set(outgoing) != set(outgoing.values()):
            return None
        while outgoing:
            start = min(outgoing)
            path = [start]
            cursor = outgoing.pop(start)
            while cursor != start:
                path.append(cursor)
                cursor = outgoing.pop(cursor)
            if len(path) >= 3:
                contours.append((team, path))
    return contours


def _corner(center, earlier, later):
    x, y = center
    if not (0 < x < 1 and 0 < y < 1):
        return None
    ax, ay = earlier[0] - x, earlier[1] - y
    bx, by = later[0] - x, later[1] - y
    if abs(ax * by - ay * bx) < 1e-10:
        return None
    before, after = hypot(ax, ay), hypot(bx, by)
    cut = min(0.03, before * 0.28, after * 0.28)
    sx, sy = ax * cut / before, ay * cut / before
    ex, ey = bx * cut / after, by * cut / after
    points = []
    for sample in range(9):
        t = sample / 8.0
        points.append([x + (1 - t) ** 2 * sx + t ** 2 * ex,
                       y + (1 - t) ** 2 * sy + t ** 2 * ey])
    return {earlier: points[:5], later: points[4:][::-1]}


def smooth_paths(lines, fills):
    """Round only two-edge junctions, using the same curve in stroke and fill."""
    edges = [(style, _vertex(start), _vertex(end)) for style, start, end in lines]
    neighbors = defaultdict(set)
    for _, start, end in edges:
        if start != end:
            neighbors[start].add(end)
            neighbors[end].add(start)
    corners = {}
    for center, adjacent in neighbors.items():
        if len(adjacent) == 2:
            curve = _corner(center, *sorted(adjacent))
            if curve:
                corners[center] = curve
    if not corners:
        return lines, fills

    contours = _team_contours(fills)
    if contours is None:
        return lines, fills
    rounded_fills = []
    rounded_teams = defaultdict(set)
    for team, contour in contours:
        points = []
        for index, center in enumerate(contour):
            curve = corners.get(center)
            earlier, later = contour[index - 1], contour[(index + 1) % len(contour)]
            if curve and earlier in curve and later in curve:
                points.extend(curve[earlier] + curve[later][-2::-1])
                rounded_teams[center].add(team)
            else:
                points.append(list(center))
        rounded_fills.append([team] + points)
    if fills and any(len(rounded_teams[center]) != 2 for center in corners):
        return lines, fills

    rounded_lines = []
    for style, start, end in edges:
        lead = corners.get(start, {}).get(end, [list(start)])
        tail = corners.get(end, {}).get(start, [list(end)])
        rounded_lines.append([style] + lead[::-1] + tail)
    return rounded_lines, rounded_fills
