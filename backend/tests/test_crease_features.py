import math
import unittest

from domain.crease_features import euclidean, standardize


class FeatureTests(unittest.TestCase):
    def test_standardize_is_zscore(self):
        rows = [
            {'code': 'a', 'depth': 1.0, 'width': 2.0, 'lines': 3},
            {'code': 'b', 'depth': 3.0, 'width': 4.0, 'lines': 5},
            {'code': 'c', 'depth': 5.0, 'width': 6.0, 'lines': 7},
        ]
        vectors = standardize(rows)
        for axis in range(3):
            column = [vectors[r['code']][axis] for r in rows]
            self.assertAlmostEqual(sum(column) / len(column), 0.0)
            self.assertAlmostEqual(sum(x * x for x in column) / len(column), 1.0)
        self.assertEqual(vectors['a'], [-1.224744871391589, -1.224744871391589, -1.224744871391589])

    def test_zero_variance_column_is_zero(self):
        rows = [
            {'code': 'a', 'depth': 2.0, 'width': 1.0, 'lines': 4},
            {'code': 'b', 'depth': 2.0, 'width': 9.0, 'lines': 4},
        ]
        vectors = standardize(rows)
        self.assertEqual([vectors['a'][0], vectors['b'][0]], [0.0, 0.0])  # depth 零方差
        self.assertEqual([vectors['a'][2], vectors['b'][2]], [0.0, 0.0])  # lines 零方差
        self.assertAlmostEqual(vectors['a'][1], -vectors['b'][1])

    def test_euclidean_symmetry(self):
        self.assertAlmostEqual(euclidean([0, 0, 0], [1, 2, 2]), 3.0)
        self.assertEqual(euclidean([1, 2], [1, 2]), 0.0)
        self.assertTrue(math.isfinite(euclidean([0], [0])))


if __name__ == '__main__':
    unittest.main()
