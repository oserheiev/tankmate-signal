import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'python'))

from frontline_style import smooth_paths


class FrontlineStyleTests(unittest.TestCase):
    def test_fill_and_mixed_style_strokes_share_the_rounded_edge(self):
        a, b, c = [0, 0.3], [0.5, 0.5], [0.5, 1]
        lines, fills = smooth_paths(
            [['current', a, b], ['last-known', b, c]],
            [['ally', [0, 0], [1, 0], [1, 1], c, b, a],
             ['enemy', a, b, c, [0, 1]]])
        curve = lines[0][1:] + lines[1][2:]
        self.assertEqual([line[0] for line in lines], ['current', 'last-known'])
        self.assertEqual((curve[0], curve[-1]), (a, c))
        self.assertEqual(lines[0][-1], lines[1][1])
        self.assertGreater(len(curve), 3)
        self.assertNotIn(b, curve)
        for _, *polygon in fills:
            self.assertTrue(all(point in polygon for point in curve))

    def test_merge_removes_edges_between_adjacent_cells_on_the_same_team(self):
        a, b, c, join = [0, 0.3], [0.5, 0.5], [0.5, 1], [1, 0.2]
        _, fills = smooth_paths(
            [['current', a, b], ['current', b, c]],
            [['ally', a, [0, 0], [1, 0], join, b],
             ['ally', b, join, [1, 1], c],
             ['enemy', a, b, c, [0, 1]]])
        ally = [region for region in fills if region[0] == 'ally']
        self.assertEqual(len(ally), 1)
        self.assertEqual(ally[0].count(join), 1)
        self.assertNotIn(b, ally[0])

    def test_opening_stays_straight_and_fallback_corners_are_rounded_without_fill(self):
        a, b, c = [0, 0.3], [0.5, 0.5], [0.5, 1]
        opening = [['opening', a, c]]
        self.assertEqual(smooth_paths(opening, []), (opening, []))
        lines, fills = smooth_paths([['outline', a, b], ['outline', b, c]], [])
        self.assertNotIn(b, lines[0])
        self.assertEqual(lines[0][-1], lines[1][1])
        self.assertEqual(fills, [])
