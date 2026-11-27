import unittest
from itertools import permutations

from domain.matching import best_assignment


class MatchingTests(unittest.TestCase):
    def test_square_min_total_cost(self):
        clusters = ['c1', 'c2', 'c3']
        flags = ['f1', 'f2', 'f3']
        matrix = {
            ('f1', 'c1'): 1.0, ('f1', 'c2'): 9.0, ('f1', 'c3'): 4.0,
            ('f2', 'c1'): 8.0, ('f2', 'c2'): 2.0, ('f2', 'c3'): 5.0,
            ('f3', 'c1'): 6.0, ('f3', 'c2'): 7.0, ('f3', 'c3'): 3.0,
        }
        assignments, missing = best_assignment(clusters, flags, lambda f, c: matrix[(f, c)])
        self.assertEqual(missing, [])
        # 与全排列暴力枚举的最小完全匹配代价一致。
        brute = min(sum(matrix[(perm[i], clusters[i])] for i in range(3))
                    for perm in permutations(flags))
        self.assertAlmostEqual(sum(item[2] for item in assignments), brute)
        picked = {cluster: flag for cluster, flag, _ in assignments}
        self.assertEqual(len(set(picked.values())), 3)

    def test_shortage_matches_maximum_and_reports_missing(self):
        clusters = ['c1', 'c2', 'c3']
        flags = ['f1', 'f2']
        matrix = {
            ('f1', 'c1'): 1.0, ('f1', 'c2'): 10.0, ('f1', 'c3'): 2.0,
            ('f2', 'c1'): 9.0, ('f2', 'c2'): 3.0, ('f2', 'c3'): 8.0,
        }
        assignments, missing = best_assignment(clusters, flags, lambda f, c: matrix[(f, c)])
        self.assertEqual(len(assignments), 2)          # 旗只有两面，最多配两簇
        self.assertEqual(len(missing), 1)
        brute = min(sum(matrix[(perm[i], clusters[i])] for i in range(2))
                    for perm in permutations(flags))
        self.assertAlmostEqual(sum(item[2] for item in assignments), brute)
        used = [flag for _, flag, _ in assignments]
        self.assertEqual(len(set(used)), 2)            # 一面旗不重复配

    def test_more_flags_than_clusters_picks_nearest(self):
        clusters = ['c1']
        flags = ['near', 'mid', 'far']
        matrix = {('near', 'c1'): 0.5, ('mid', 'c1'): 2.0, ('far', 'c1'): 9.0}
        assignments, missing = best_assignment(clusters, flags, lambda f, c: matrix[(f, c)])
        self.assertEqual(missing, [])
        self.assertEqual(assignments[0][1], 'near')

    def test_empty_inputs(self):
        self.assertEqual(best_assignment([], ['f1'], lambda f, c: 0), ([], []))
        assignments, missing = best_assignment(['c1'], [], lambda f, c: 0)
        self.assertEqual(assignments, [])
        self.assertEqual(missing, ['c1'])

    def test_deterministic_tie_break(self):
        clusters = ['c1', 'c2']
        flags = ['f1', 'f2']
        matrix = {('f1', 'c1'): 1.0, ('f1', 'c2'): 1.0,
                  ('f2', 'c1'): 1.0, ('f2', 'c2'): 1.0}
        first, _ = best_assignment(clusters, flags, lambda f, c: matrix[(f, c)])
        second, _ = best_assignment(clusters, flags, lambda f, c: matrix[(f, c)])
        self.assertEqual(first, second)


if __name__ == '__main__':
    unittest.main()
